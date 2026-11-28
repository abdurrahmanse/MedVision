import asyncio
import os
import uuid
from functools import lru_cache
from io import BytesIO

from fastapi import UploadFile
from PIL import Image, ImageStat

from app.core.config import get_settings
from app.core.errors import APIError
from app.core.logging import logger
from app.core.paths import resolve_path

settings = get_settings()

MAX_FILE_SIZE = settings.max_upload_size
# A small compressed file can decode into a huge bitmap, so cap the pixel count to protect memory
MAX_IMAGE_PIXELS = 25_000_000
# The X-ray heuristic only needs a sample of the pixels
HEURISTIC_MAX_SIDE = 512
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png"}

# Use config storage path safely resolved
STORAGE_DIR = resolve_path(settings.storage_path)


@lru_cache
def _get_r2_client():
    """Build the R2 client once: creating a boto3 client per upload is slow."""
    # Imported lazily to keep API startup fast
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.cloudflare_r2_endpoint_url,
        aws_access_key_id=settings.cloudflare_r2_access_key_id,
        aws_secret_access_key=settings.cloudflare_r2_secret_access_key,
        region_name="auto",
        config=Config(connect_timeout=5, read_timeout=15, retries={"max_attempts": 3}),
    )


def _decode_and_validate(contents: bytes) -> Image.Image:
    invalid_image = APIError(code="INVALID_IMAGE", message="Invalid or corrupted image file.", status_code=400)
    try:
        pil_image = Image.open(BytesIO(contents))
        width, height = pil_image.size
    except Exception:
        raise invalid_image

    if width < 28 or height < 28:
        raise APIError(code="INVALID_IMAGE", message="Image dimensions too small (minimum 28x28).", status_code=400)
    if width * height > MAX_IMAGE_PIXELS:
        raise APIError(code="INVALID_IMAGE", message="Image dimensions too large (maximum 25 megapixels).", status_code=400)

    try:
        pil_image.load()  # Full decode, so truncated files are rejected here
        rgb_img = pil_image.convert("RGB")
    except Exception:
        raise invalid_image

    # ─── Out-Of-Distribution (OOD) X-Ray Heuristic Check ───
    # Check if the image is actually a grayscale X-ray, reject color photos and selfies
    scale = min(1.0, HEURISTIC_MAX_SIDE / max(width, height))
    if scale < 1.0:
        # NEAREST keeps the original pixel distribution (no smoothing of the contrast)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        rgb_img = rgb_img.resize(size, Image.Resampling.NEAREST)
    stat = ImageStat.Stat(rgb_img)

    r_mean, g_mean, b_mean = stat.mean
    color_variance = abs(r_mean - g_mean) + abs(g_mean - b_mean) + abs(b_mean - r_mean)
    if color_variance > 15:
        raise APIError(code="NOT_AN_XRAY", message="This image contains too much color. Please upload a valid grayscale chest X-ray.", status_code=422)

    if sum(stat.stddev) / 3 < 15:
        raise APIError(code="NOT_AN_XRAY", message="This image lacks the contrast of an X-ray. Please upload a valid chest X-ray.", status_code=422)
    # ───────────────────────────────────────────────────────

    return pil_image


def _decode_stored_image(contents: bytes) -> Image.Image:
    # Validated at upload time, so it only needs decoding
    image = Image.open(BytesIO(contents))
    image.load()
    return image


def _store_image(contents: bytes, filename: str, content_type: str) -> str:
    """Save to Cloudflare R2 when configured, otherwise to local storage. Returns the image URL."""
    if (
        settings.cloudflare_r2_bucket_name
        and settings.cloudflare_r2_endpoint_url
        and settings.cloudflare_r2_public_url
    ):
        _get_r2_client().put_object(
            Bucket=settings.cloudflare_r2_bucket_name,
            Key=f"uploads/{filename}",
            Body=contents,
            ContentType=content_type,
            CacheControl="public, max-age=31536000, immutable",
        )
        return f"{settings.cloudflare_r2_public_url.rstrip('/')}/uploads/{filename}"

    os.makedirs(STORAGE_DIR, exist_ok=True)
    with open(os.path.join(STORAGE_DIR, filename), "wb") as f:
        f.write(contents)
    return f"/storage/uploads/{filename}"


def _read_stored_image(image_url: str) -> bytes:
    """Load an uploaded image from our own storage. Arbitrary URLs are never fetched."""
    filename = os.path.basename(image_url)
    if image_url.startswith("/storage/uploads/"):
        with open(os.path.join(STORAGE_DIR, filename), "rb") as f:
            return f.read()

    public_url = settings.cloudflare_r2_public_url.rstrip("/")
    if not (settings.cloudflare_r2_bucket_name and public_url and image_url == f"{public_url}/uploads/{filename}"):
        raise FileNotFoundError("The image is not in the configured storage")
    stored = _get_r2_client().get_object(Bucket=settings.cloudflare_r2_bucket_name, Key=f"uploads/{filename}")
    return stored["Body"].read()


class ImageService:
    @staticmethod
    async def load_stored_image(image_url: str) -> Image.Image:
        try:
            contents = await asyncio.to_thread(_read_stored_image, image_url)
        except Exception as e:
            logger.warning(f"Stored image could not be read: {type(e).__name__}")
            raise APIError(code="IMAGE_UNAVAILABLE", message="The original image is no longer available, so it cannot be analyzed.", status_code=404)
        return await asyncio.to_thread(_decode_stored_image, contents)

    @staticmethod
    async def process_upload(image: UploadFile) -> tuple[Image.Image, str, str]:
        """
        Validates the uploaded file, saves it to storage, and returns the PIL image and URL.
        """
        if not image:
            raise APIError(code="INVALID_FILE", message="No image provided", status_code=400)

        if image.content_type not in ALLOWED_MIME_TYPES:
            raise APIError(code="INVALID_IMAGE", message="Invalid file type. Only JPEG and PNG are supported.", status_code=400)

        # Read at most one byte past the limit instead of loading an arbitrarily large file
        contents = await image.read(MAX_FILE_SIZE + 1)
        if len(contents) > MAX_FILE_SIZE:
            raise APIError(code="FILE_TOO_LARGE", message="File too large. Maximum size is 5MB.", status_code=413)

        # Decoding and uploading are blocking work, so keep them off the event loop
        pil_image = await asyncio.to_thread(_decode_and_validate, contents)

        prediction_id = str(uuid.uuid4())
        ext = ".png" if image.content_type == "image/png" else ".jpg"
        try:
            image_url = await asyncio.to_thread(_store_image, contents, f"{prediction_id}{ext}", image.content_type)
        except Exception as e:
            logger.error("image storage failed", extra={"prediction_id": prediction_id, "error": str(e)})
            raise APIError(code="STORAGE_ERROR", message="Failed to store the image. Please try again.", status_code=502)

        return pil_image, image_url, prediction_id
