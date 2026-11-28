from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List, Optional
from app.core.database import use_autocommit
from app.models.prediction import Prediction

# Upper bound for the history list so the response cannot grow without limit
HISTORY_LIMIT = 500

async def _read(db: AsyncSession, statement):
    """Run a read in autocommit, retrying once if the pooled connection had been dropped."""
    try:
        await use_autocommit(db)
        return await db.execute(statement)
    except DBAPIError as e:
        if not e.connection_invalidated:
            raise
        await db.rollback()
        await use_autocommit(db)
        return await db.execute(statement)


class PredictionRepository:
    """
    Data Access Layer (Repository Pattern) for Predictions.
    Strictly handles database I/O (SQLAlchemy).
    """
    
    @staticmethod
    async def create(db: AsyncSession, prediction: Prediction) -> Prediction:
        db.add(prediction)
        # Every column is filled client-side and expire_on_commit is off, so no refresh query is needed
        await db.commit()
        return prediction

    @staticmethod
    async def get_recent(db: AsyncSession, limit: int = HISTORY_LIMIT) -> List[Prediction]:
        result = await _read(db, select(Prediction).order_by(Prediction.created_at.desc()).limit(limit))
        return result.scalars().all()

    @staticmethod
    async def get_by_id(db: AsyncSession, prediction_id: str) -> Optional[Prediction]:
        result = await _read(db, select(Prediction).where(Prediction.id == prediction_id))
        return result.scalar_one_or_none()
