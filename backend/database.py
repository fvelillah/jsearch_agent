import logging
import os
from typing import Any, Dict, List, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from backend.config import settings
from backend.models import Base

logger = logging.getLogger(__name__)

# SQLAlchemy Async Engine
engine = create_async_engine(settings.DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

# Synchronous Engine for non-async tools if needed
sync_engine = create_engine(settings.SYNC_DATABASE_URL, echo=False)
SyncSessionLocal = sessionmaker(bind=sync_engine)

# Qdrant Client (Hybrid: Remote Server vs. Embedded Local on-disk)
_qdrant_client: Optional[QdrantClient] = None
COLLECTION_NAME = "job_postings"
VECTOR_DIM = 384  # FastEmbed BAAI/bge-small-en-v1.5 dimension


def get_qdrant_client() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        try:
            if settings.QDRANT_URL:
                logger.info(f"Connecting to remote Qdrant at {settings.QDRANT_URL}")
                _qdrant_client = QdrantClient(url=settings.QDRANT_URL)
            else:
                os.makedirs(settings.QDRANT_STORAGE_PATH, exist_ok=True)
                logger.info(f"Using local embedded Qdrant at {settings.QDRANT_STORAGE_PATH}")
                _qdrant_client = QdrantClient(path=str(settings.QDRANT_STORAGE_PATH))

            # Ensure collection exists
            collections = _qdrant_client.get_collections().collections
            exists = any(c.name == COLLECTION_NAME for c in collections)
            if not exists:
                _qdrant_client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=qmodels.VectorParams(
                        size=VECTOR_DIM,
                        distance=qmodels.Distance.COSINE
                    )
                )
                logger.info(f"Created Qdrant collection '{COLLECTION_NAME}'")
        except Exception as e:
            logger.error(f"Error initializing Qdrant client: {e}")
            # Fallback to memory if disk lock occurred
            _qdrant_client = QdrantClient(":memory:")
            _qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=qmodels.VectorParams(
                    size=VECTOR_DIM,
                    distance=qmodels.Distance.COSINE
                )
            )
    return _qdrant_client


_embedding_model = None


def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        try:
            from fastembed import TextEmbedding
            _embedding_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
        except Exception as e:
            logger.error(f"Failed to load fastembed model: {e}")
    return _embedding_model


def embed_text(text: str) -> List[float]:
    model = get_embedding_model()
    if model:
        try:
            embeddings = list(model.embed([text[:1500]]))
            return embeddings[0].tolist()
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
    return [0.0] * VECTOR_DIM


def index_job_in_qdrant(job_id: int, title: str, company: str, description: str, domain: str, score: int):
    client = get_qdrant_client()
    text = f"Title: {title}\nCompany: {company}\nDomain: {domain}\nDescription: {description[:500]}"
    vector = embed_text(text)
    try:
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                qmodels.PointStruct(
                    id=job_id,
                    vector=vector,
                    payload={
                        "job_id": job_id,
                        "title": title,
                        "company": company,
                        "domain": domain,
                        "score": score,
                    }
                )
            ]
        )
    except Exception as e:
        logger.error(f"Error indexing job {job_id} in Qdrant: {e}")


def search_similar_jobs(query_text: str, limit: int = 5) -> List[Dict[str, Any]]:
    client = get_qdrant_client()
    vector = embed_text(query_text)
    try:
        results = client.query_points(
            collection_name=COLLECTION_NAME,
            query=vector,
            limit=limit,
        )
        return [
            {
                "job_id": p.payload.get("job_id"),
                "title": p.payload.get("title"),
                "company": p.payload.get("company"),
                "domain": p.payload.get("domain"),
                "score": p.payload.get("score"),
                "similarity": p.score,
            }
            for p in results.points
        ]
    except Exception as e:
        logger.error(f"Error searching similar jobs in Qdrant: {e}")
        return []


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("SQLite database tables created/verified.")
    get_qdrant_client()

