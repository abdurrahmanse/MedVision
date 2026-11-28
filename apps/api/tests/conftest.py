import pytest
import pytest_asyncio
import asyncio
import tempfile
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
import os
import io
from PIL import Image

# Set before the app is imported. These override any .env file, so tests never
# upload to the real R2 bucket or need a running database.
os.environ["CLOUDFLARE_R2_BUCKET_NAME"] = ""
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"
os.environ["STORAGE_PATH"] = tempfile.mkdtemp(prefix="medvision-test-")

from app.main import app
from app.core.database import Base, get_db

# Setup an in-memory SQLite database for testing
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestingSessionLocal = async_sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

async def override_get_db():
    async with TestingSessionLocal() as session:
        yield session

app.dependency_overrides[get_db] = override_get_db

@pytest_asyncio.fixture(autouse=True)
async def prepare_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

class MockPredictor:
    model_config = {"version": "v1-mock", "input_size": [1, 28, 28]}

    def predict(self, image: Image.Image) -> dict:
        return {
            "predicted_class": "Pneumonia",
            "confidence": 0.95,
            "model_version": "v1-mock"
        }

@pytest_asyncio.fixture(autouse=True)
def mock_app_state_predictor():
    app.state.limiter.enabled = False
    app.state.predictor = MockPredictor()

@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

@pytest.fixture
def valid_image_bytes():
    # Grayscale with strong contrast, so it passes the X-ray heuristic
    img = Image.linear_gradient('L').resize((100, 100)).convert('RGB')
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='JPEG')
    return img_byte_arr.getvalue()

@pytest.fixture
def undersized_image_bytes():
    img = Image.new('RGB', (20, 20), color = 'white')
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='JPEG')
    return img_byte_arr.getvalue()





from unittest.mock import AsyncMock, patch

@pytest.fixture(autouse=True)
def mock_redis():
    with patch("app.services.prediction_service.get_redis_client", new_callable=AsyncMock, return_value=None):
        yield
