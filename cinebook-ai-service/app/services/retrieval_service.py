import uuid
from typing import List, Optional, Dict, Any
from sqlalchemy import or_, text
from sqlalchemy.orm import Session
from app.config import settings
from app.core.logging import logger
from app.database.models import Movie, MovieEmbedding
from app.schemas.search import MovieSearchResult
from app.services.embedding_service import EmbeddingService

class RetrievalService:
    @staticmethod
    def reciprocal_rank_fusion(
        vector_rankings: List[Dict[str, Any]],
        fts_rankings: List[Dict[str, Any]],
        k: int = 60,
        vector_weight: float = 0.7,
        fts_weight: float = 0.3
    ) -> List[Dict[str, Any]]:
        """
        Combines disparate ranking lists via Reciprocal Rank Fusion (RRF).
        RRF Score(d) = sum( weight / (k + rank) )
        """
        rrf_scores: Dict[uuid.UUID, Dict[str, Any]] = {}

        # 1. Process Vector Candidates
        for rank, item in enumerate(vector_rankings, start=1):
            mid = item["id"]
            if mid not in rrf_scores:
                rrf_scores[mid] = {**item, "rrf_score": 0.0, "vector_rank": rank, "fts_rank": None}
            score_contrib = vector_weight / (k + rank)
            rrf_scores[mid]["rrf_score"] += score_contrib
            rrf_scores[mid]["vector_score"] = item.get("score", 0.0)

        # 2. Process Full-Text Search Candidates
        for rank, item in enumerate(fts_rankings, start=1):
            mid = item["id"]
            if mid not in rrf_scores:
                rrf_scores[mid] = {**item, "rrf_score": 0.0, "vector_rank": None, "fts_rank": rank}
            else:
                rrf_scores[mid]["fts_rank"] = rank
            score_contrib = fts_weight / (k + rank)
            rrf_scores[mid]["rrf_score"] += score_contrib
            rrf_scores[mid]["fts_score"] = item.get("score", 0.0)

        # Sort descending by RRF score
        sorted_results = sorted(rrf_scores.values(), key=lambda x: x["rrf_score"], reverse=True)
        return sorted_results

    @classmethod
    def _run_lexical_search(
        cls,
        db: Session,
        query_text: str,
        genre: Optional[str] = None,
        language: Optional[str] = None,
        min_rating: Optional[float] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Executes PostgreSQL FTS with tokenized ORM ILIKE fallback."""
        fts_candidates: List[Dict[str, Any]] = []
        try:
            fts_sql = """
                SELECT m.id, m.title, m.description, m.genre, m.language,
                       m.rating, m.poster_url, m.release_date,
                       ts_rank_cd(to_tsvector('english', m.title || ' ' || COALESCE(m.description, '') || ' ' || COALESCE(m.genre, '')), plainto_tsquery('english', :fts_query)) AS rank
                FROM movies m
                WHERE m.is_active = true
                  AND to_tsvector('english', m.title || ' ' || COALESCE(m.description, '') || ' ' || COALESCE(m.genre, '')) @@ plainto_tsquery('english', :fts_query)
            """
            fts_params: Dict[str, Any] = {"fts_query": query_text, "fetch_limit": limit * 2}

            if genre:
                fts_sql += " AND m.genre ILIKE :genre"
                fts_params["genre"] = f"%{genre}%"
            if language:
                fts_sql += " AND LOWER(m.language) = LOWER(:language)"
                fts_params["language"] = language
            if min_rating is not None:
                fts_sql += " AND m.rating >= :min_rating"
                fts_params["min_rating"] = min_rating

            fts_sql += " ORDER BY rank DESC LIMIT :fetch_limit"

            fts_rows = db.execute(text(fts_sql), fts_params).fetchall()
            if fts_rows:
                for r in fts_rows:
                    fts_candidates.append({
                        "id": r.id,
                        "title": r.title,
                        "description": r.description,
                        "genre": r.genre,
                        "language": r.language,
                        "rating": float(r.rating) if r.rating else None,
                        "poster_url": r.poster_url,
                        "release_date": str(r.release_date),
                        "score": float(r.rank),
                        "retrieval_method": "fts",
                    })
            else:
                stop_words = {"find", "show", "movie", "movies", "film", "films", "me", "the", "best", "good", "top", "with", "for", "and"}
                tokens = [
                    tok for tok in query_text.lower().replace("-", " ").split()
                    if len(tok) >= 3 and tok not in stop_words
                ]
                expanded = ["science" if tok in ("sci", "scifi") else tok for tok in tokens]
                if expanded:
                    orm_filters = [
                        or_(
                            Movie.title.ilike(f"%{tok}%"),
                            Movie.genre.ilike(f"%{tok}%"),
                            Movie.description.ilike(f"%{tok}%"),
                        )
                        for tok in expanded[:4]
                    ]
                    orm_query = db.query(Movie).filter(Movie.is_active.is_(True), or_(*orm_filters))
                    if genre:
                        orm_query = orm_query.filter(Movie.genre.ilike(f"%{genre}%"))
                    if language:
                        orm_query = orm_query.filter(Movie.language.ilike(language))
                    if min_rating is not None:
                        orm_query = orm_query.filter(Movie.rating >= min_rating)
                    orm_rows = (
                        orm_query.order_by(Movie.rating.desc().nullslast(), Movie.release_date.desc().nullslast())
                        .limit(limit * 2)
                        .all()
                    )
                    for r in orm_rows:
                        fts_candidates.append({
                            "id": r.id,
                            "title": r.title,
                            "description": r.description,
                            "genre": r.genre,
                            "language": r.language,
                            "rating": float(r.rating) if r.rating else None,
                            "poster_url": r.poster_url,
                            "release_date": str(r.release_date),
                            "score": 0.5,
                            "retrieval_method": "fts",
                        })
        except Exception as e:
            logger.warning(f"Full-text search execution failed: {str(e)}")
            try:
                db.rollback()
            except Exception:
                pass
        return fts_candidates

    @classmethod
    def search_keyword_only(
        cls,
        db: Session,
        query: str,
        genre: Optional[str] = None,
        language: Optional[str] = None,
        min_rating: Optional[float] = None,
        limit: int = 10,
    ) -> List[MovieSearchResult]:
        """Executes keyword/lexical search only (used for retrieval baseline comparison)."""
        query_text = query.strip()
        if not query_text:
            return []
        candidates = cls._run_lexical_search(
            db=db, query_text=query_text, genre=genre, language=language, min_rating=min_rating, limit=limit
        )
        return [
            MovieSearchResult(
                id=c["id"],
                title=c["title"],
                description=c["description"],
                genre=c["genre"],
                language=c["language"],
                rating=c["rating"],
                poster_url=c["poster_url"],
                release_date=c["release_date"],
                similarity_score=round(c["score"], 4),
                retrieval_method="fts",
            )
            for c in candidates[:limit]
        ]

    @classmethod
    def search_hybrid(
        cls,
        db: Session,
        query: str,
        genre: Optional[str] = None,
        language: Optional[str] = None,
        min_rating: Optional[float] = None,
        limit: int = 10,
        hybrid: bool = True,
        require_real_embeddings: bool = False,
    ) -> List[MovieSearchResult]:
        """
        Executes hybrid semantic search combining pgvector ANN with PostgreSQL full-text search.
        When require_real_embeddings=True, fails loudly if mock embeddings are active or
        movie_embeddings has no indexed vectors.
        """
        query_text = query.strip()
        if not query_text:
            return []

        if require_real_embeddings:
            EmbeddingService.assert_real_embeddings()

        # 1. Vector Search Candidates (only query embeddings if table has indexed rows)
        vector_candidates = []
        try:
            has_embeddings = db.execute(text("SELECT 1 FROM movie_embeddings LIMIT 1")).first() is not None
            if require_real_embeddings and not has_embeddings:
                raise RuntimeError(
                    "Real RAG search required, but 'movie_embeddings' is empty. Run scripts/ingest_movies.py first."
                )
            if has_embeddings:
                query_vector = EmbeddingService.embed_text(query_text, require_real=require_real_embeddings)
                vector_str = "[" + ",".join(str(x) for x in query_vector) + "]"

                # Cosine distance query with pgvector (<=>)
                vector_sql = """
                    SELECT m.id, m.title, m.description, m.genre, m.language,
                           m.rating, m.poster_url, m.release_date,
                           1 - (me.embedding <=> CAST(:vector_str AS vector)) AS similarity
                    FROM movies m
                    JOIN movie_embeddings me ON m.id = me.movie_id
                    WHERE m.is_active = true
                """
                params: Dict[str, Any] = {"vector_str": vector_str, "fetch_limit": limit * 2}

                if genre:
                    vector_sql += " AND m.genre ILIKE :genre"
                    params["genre"] = f"%{genre}%"
                if language:
                    vector_sql += " AND LOWER(m.language) = LOWER(:language)"
                    params["language"] = language
                if min_rating is not None:
                    vector_sql += " AND m.rating >= :min_rating"
                    params["min_rating"] = min_rating

                vector_sql += " ORDER BY me.embedding <=> CAST(:vector_str AS vector) LIMIT :fetch_limit"

                rows = db.execute(text(vector_sql), params).fetchall()
                for r in rows:
                    vector_candidates.append({
                        "id": r.id,
                        "title": r.title,
                        "description": r.description,
                        "genre": r.genre,
                        "language": r.language,
                        "rating": float(r.rating) if r.rating else None,
                        "poster_url": r.poster_url,
                        "release_date": str(r.release_date),
                        "score": float(r.similarity),
                        "retrieval_method": "vector"
                    })
        except Exception as e:
            if require_real_embeddings:
                raise
            logger.warning(f"Vector search execution failed (falling back to lexical): {str(e)}")
            try:
                db.rollback()
            except Exception:
                pass

        # If not hybrid, return vector results directly
        if not hybrid:
            return [
                MovieSearchResult(
                    id=c["id"],
                    title=c["title"],
                    description=c["description"],
                    genre=c["genre"],
                    language=c["language"],
                    rating=c["rating"],
                    poster_url=c["poster_url"],
                    release_date=c["release_date"],
                    similarity_score=round(c["score"], 4),
                    retrieval_method="vector"
                )
                for c in vector_candidates[:limit]
            ]

        # 2. Full-Text Search Candidates
        fts_candidates = cls._run_lexical_search(
            db=db,
            query_text=query_text,
            genre=genre,
            language=language,
            min_rating=min_rating,
            limit=limit,
        )

        # 3. Reciprocal Rank Fusion
        fused = cls.reciprocal_rank_fusion(vector_candidates, fts_candidates)

        results = []
        for item in fused[:limit]:
            # Return exact RRF score bounded by (vector_weight + fts_weight) / (k + 1) <= 0.016393
            rrf_score = round(item.get("rrf_score", 0.0), 6)
            results.append(MovieSearchResult(
                id=item["id"],
                title=item["title"],
                description=item["description"],
                genre=item["genre"],
                language=item["language"],
                rating=item["rating"],
                poster_url=item["poster_url"],
                release_date=item["release_date"],
                similarity_score=rrf_score,
                retrieval_method="hybrid" if item.get("vector_rank") and item.get("fts_rank") else ("vector" if item.get("vector_rank") else "fts")
            ))

        return results
