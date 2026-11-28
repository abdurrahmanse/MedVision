import asyncio
import json
import time

from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.core.logging import logger
from app.core.redis import get_redis_client, mark_redis_unavailable
from app.models.prediction import Prediction
from app.repositories.prediction_repository import PredictionRepository
from app.schemas.prediction import PredictionResponse
from app.services.image_service import ImageService

CACHE_KEY_ALL = "predictions:all"
LIST_CACHE_TTL_SECONDS = 300
ITEM_CACHE_TTL_SECONDS = 3600
# Bump when the shape of the analysis response changes
ANALYSIS_CACHE_PREFIX = "analysis:v1"


def _serialize(record: Prediction) -> dict:
    return PredictionResponse.model_validate(record).model_dump(mode="json")


# Cache helpers never raise: if Redis fails, requests fall through to the database
async def _cache_get(key: str):
    client = await get_redis_client()
    if not client:
        return None
    try:
        cached = await client.get(key)
        return json.loads(cached) if cached else None
    except Exception as e:
        logger.warning(f"Cache read failed: {type(e).__name__}")
        mark_redis_unavailable()
        return None


async def _cache_set(key: str, value, ttl: int) -> None:
    client = await get_redis_client()
    if not client:
        return
    try:
        await client.set(key, json.dumps(value), ex=ttl)
    except Exception as e:
        logger.warning(f"Cache write failed: {type(e).__name__}")
        mark_redis_unavailable()


async def _cache_delete(key: str) -> None:
    client = await get_redis_client()
    if not client:
        return
    try:
        await client.delete(key)
    except Exception as e:
        logger.warning(f"Cache invalidation failed: {type(e).__name__}")
        mark_redis_unavailable()


class PredictionService:
    """
    Business Logic Layer.
    Strictly handles orchestrating ML inference, mapping data, and Redis caching.
    """

    @staticmethod
    async def run_inference_and_save(
        db: AsyncSession,
        predictor,
        pil_image: Image.Image,
        prediction_id: str,
        image_url: str,
        request_id: str = "unknown"
    ) -> Prediction:
        if not predictor:
            raise APIError(code="MODEL_UNAVAILABLE", message="The inference model is currently unavailable.", status_code=503)

        logger.info("prediction started", extra={
            "request_id": request_id,
            "prediction_id": prediction_id
        })
        start_time = time.perf_counter()

        # 1. Execute Machine Learning Inference (in a worker thread so other requests are not blocked)
        try:
            ml_result = await asyncio.to_thread(predictor.predict, pil_image)
        except Exception as e:
            logger.error("prediction failed", extra={
                "request_id": request_id,
                "prediction_id": prediction_id,
                "error": str(e),
                "latency_ms": round((time.perf_counter() - start_time) * 1000, 2)
            })
            raise APIError(code="PREDICTION_FAILED", message="ML inference failed.", status_code=500)

        logger.info("prediction completed", extra={
            "request_id": request_id,
            "prediction_id": prediction_id,
            "model_version": ml_result['model_version'],
            "latency_ms": round((time.perf_counter() - start_time) * 1000, 2)
        })

        # 2. Construct Domain Model
        db_pred = Prediction(
            id=prediction_id,
            image_url=image_url,
            predicted_class=ml_result["predicted_class"],
            confidence=ml_result["confidence"],
            model_version=ml_result["model_version"]
        )

        # 3. Delegate to Repository for Persistence
        try:
            record = await PredictionRepository.create(db, db_pred)
        except Exception as e:
            await db.rollback()
            logger.error("database operation failed", extra={
                "request_id": request_id,
                "prediction_id": prediction_id,
                "error": str(e)
            })
            raise APIError(code="DATABASE_ERROR", message="Failed to save prediction record.", status_code=500)

        # 4. Invalidate Cache
        await _cache_delete(CACHE_KEY_ALL)
        return record

    @staticmethod
    async def get_all_predictions(db: AsyncSession, request_id: str = "unknown"):
        # 1. Check Redis Cache
        cached = await _cache_get(CACHE_KEY_ALL)
        if cached is not None:
            logger.info("cache hit", extra={"request_id": request_id, "key": CACHE_KEY_ALL})
            return cached

        # 2. Fetch from PostgreSQL
        try:
            records = await PredictionRepository.get_recent(db)
        except Exception as e:
            logger.error("database operation failed", extra={"request_id": request_id, "error": str(e)})
            raise APIError(code="DATABASE_ERROR", message="Failed to fetch history.", status_code=500)

        # 3. Store in Redis Cache
        payload = [_serialize(record) for record in records]
        await _cache_set(CACHE_KEY_ALL, payload, LIST_CACHE_TTL_SECONDS)
        return payload

    @staticmethod
    async def get_prediction_by_id(db: AsyncSession, prediction_id: str, request_id: str = "unknown"):
        cache_key = f"prediction:{prediction_id}"
        cached = await _cache_get(cache_key)
        if cached is not None:
            logger.info("cache hit", extra={"request_id": request_id, "key": cache_key})
            return cached

        try:
            pred = await PredictionRepository.get_by_id(db, prediction_id)
        except Exception as e:
            logger.error("database operation failed", extra={
                "request_id": request_id,
                "prediction_id": prediction_id,
                "error": str(e)
            })
            raise APIError(code="DATABASE_ERROR", message="Database query failed.", status_code=500)

        if not pred:
            raise APIError(code="NOT_FOUND", message="Prediction not found", status_code=404)

        payload = _serialize(pred)
        await _cache_set(cache_key, payload, ITEM_CACHE_TTL_SECONDS)
        return payload

    @staticmethod
    async def get_analysis(db: AsyncSession, predictor, prediction_id: str, request_id: str = "unknown"):
        """Recompute the stored image through the loaded model and explain the result."""
        if not predictor:
            raise APIError(code="MODEL_UNAVAILABLE", message="The inference model is currently unavailable.", status_code=503)

        record = await PredictionService.get_prediction_by_id(db, prediction_id, request_id)
        cache_key = f"{ANALYSIS_CACHE_PREFIX}:{predictor.model_config['version']}:{prediction_id}"
        cached = await _cache_get(cache_key)
        if cached is not None:
            return cached

        image = await ImageService.load_stored_image(record["image_url"])
        try:
            analysis = await asyncio.to_thread(predictor.analyze, image)
        except Exception as e:
            logger.error("analysis failed", extra={"request_id": request_id, "prediction_id": prediction_id, "error": str(e)})
            raise APIError(code="ANALYSIS_FAILED", message="The image could not be analyzed.", status_code=500)

        # Lets the user verify that the system reproduces what it saved
        confidence = max(analysis["pneumonia_probability"], analysis["normal_probability"])
        analysis["matches_saved_result"] = (
            analysis["predicted_class"] == record["predicted_class"]
            and analysis["model_version"] == record["model_version"]
            and abs(confidence - record["confidence"]) < 0.001
        )
        await _cache_set(cache_key, analysis, ITEM_CACHE_TTL_SECONDS)
        return analysis
