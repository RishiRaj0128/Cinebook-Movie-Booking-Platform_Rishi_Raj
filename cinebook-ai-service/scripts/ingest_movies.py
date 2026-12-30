"""Idempotent CLI script to index CineBook active movies into pgvector (`movie_embeddings`).

Usage:
    python scripts/ingest_movies.py
    python scripts/ingest_movies.py --force --verify-query "time travel space exploration"
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Ensure cinebook-ai-service root is importable
SERVICE_ROOT = Path(__file__).resolve().parent.parent
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from app.config import settings
from app.services.embedding_service import EmbeddingService
from app.services.ingestion_service import IngestionService
from app.services.retrieval_service import RetrievalService


def run_ingestion(
    force: bool = False,
    verify_query: str = "",
    limit: int = 5,
    database_url: str | None = None,
) -> Dict[str, Any]:
    """Verify pgvector readiness, load real BGE embeddings, and run idempotent ingestion."""
    # 1. Fail loudly if mock embeddings or testing env are active
    EmbeddingService.assert_real_embeddings()

    db_url = database_url or settings.DATABASE_URL
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

    engine = create_engine(db_url, pool_pre_ping=True)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with Session() as db:
        ext_row = db.execute(
            text("SELECT extname, extversion FROM pg_extension WHERE extname = 'vector'")
        ).first()
        if ext_row is None:
            raise RuntimeError(
                "PostgreSQL 'vector' (pgvector) extension is not installed in target database."
            )

        idx_row = db.execute(
            text(
                "SELECT indexname FROM pg_indexes "
                "WHERE tablename = 'movie_embeddings' AND indexname = 'idx_movie_embeddings_vector_hnsw'"
            )
        ).first()
        if idx_row is None:
            raise RuntimeError(
                "Expected HNSW index 'idx_movie_embeddings_vector_hnsw' is missing on 'movie_embeddings'."
            )

        stats = IngestionService.index_all_movies(
            db, force=force, require_real_embeddings=True
        )
        embeddings_count = db.execute(text("SELECT count(*) FROM movie_embeddings")).scalar() or 0

        if stats["failed"] > 0:
            raise RuntimeError(f"Ingestion encountered {stats['failed']} failures.")
        if stats["total"] > 0 and embeddings_count == 0:
            raise RuntimeError("Ingestion finished with 0 rows in movie_embeddings.")

        summary: Dict[str, Any] = {
            "database_host": engine.url.host,
            "database_name": engine.url.database,
            "pgvector_version": str(ext_row.extversion),
            "hnsw_index": str(idx_row.indexname),
            **stats,
            "embeddings_in_db": int(embeddings_count),
        }

        if verify_query.strip():
            hits = RetrievalService.search_hybrid(
                db=db,
                query=verify_query.strip(),
                limit=limit,
                hybrid=True,
                require_real_embeddings=True,
            )
            summary["verify_query"] = verify_query.strip()
            summary["verify_results"] = [
                {
                    "title": h.title,
                    "similarity_score": h.similarity_score,
                    "retrieval_method": h.retrieval_method,
                }
                for h in hits
            ]

        return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Idempotent CLI ingestion of active CineBook movies into pgvector."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Recompute embeddings even when source_text_hash matches.",
    )
    parser.add_argument(
        "--verify-query",
        type=str,
        default="",
        help="Optional query to run through real hybrid pgvector search after ingestion.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Max results to display for --verify-query.",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="Optional PostgreSQL connection URL override.",
    )
    args = parser.parse_args()

    try:
        summary = run_ingestion(
            force=args.force,
            verify_query=args.verify_query,
            limit=args.limit,
            database_url=args.database_url,
        )
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as exc:
        print(f"INGESTION FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
