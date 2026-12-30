import uuid
import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock
from app.services.retrieval_service import RetrievalService
from app.services.ingestion_service import IngestionService
from app.evaluation.runner import run_evaluation

def test_reciprocal_rank_fusion_combines_and_boosts_intersecting_items():
    id1 = uuid.uuid4()
    id2 = uuid.uuid4()
    id3 = uuid.uuid4()

    vector_list = [
        {"id": id1, "title": "Inception", "score": 0.95},
        {"id": id2, "title": "Interstellar", "score": 0.88},
    ]
    fts_list = [
        {"id": id2, "title": "Interstellar", "score": 0.90},
        {"id": id3, "title": "Tenet", "score": 0.70},
    ]

    fused = RetrievalService.reciprocal_rank_fusion(
        vector_rankings=vector_list,
        fts_rankings=fts_list,
        k=60,
        vector_weight=0.7,
        fts_weight=0.3
    )

    assert len(fused) == 3
    # id2 appears in both lists, so its RRF score receives contributions from both ranks
    top_item = fused[0]
    assert top_item["id"] == id2
    assert top_item["vector_rank"] == 2
    assert top_item["fts_rank"] == 1

def test_semantic_search_endpoint_returns_valid_structure(client):
    response = client.post(
        "/api/v1/search/semantic",
        json={"query": "time travel thrillers", "limit": 5, "hybrid": True}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "time travel thrillers"
    assert "total_found" in data
    assert "results" in data
    assert "execution_time_ms" in data
    assert isinstance(data["results"], list)

def test_require_real_embeddings_raises_during_search_and_evaluation(monkeypatch):
    monkeypatch.setenv("USE_MOCK_EMBEDDINGS", "true")
    with pytest.raises(RuntimeError, match="Real embeddings required"):
        RetrievalService.search_hybrid(
            db=MagicMock(),
            query="wormhole space sci-fi",
            require_real_embeddings=True,
        )
    with pytest.raises(RuntimeError, match="Real embeddings required"):
        run_evaluation(mode="offline", require_real_embeddings=True)

def test_ingestion_service_is_idempotent_by_source_hash():
    movie = SimpleNamespace(
        id=uuid.uuid4(),
        title="Interstellar",
        genre="Sci-Fi, Adventure",
        description="A voyage through a wormhole near Saturn.",
        language="English",
        rating=8.7,
        is_active=True,
    )
    stored_hash = None
    existing_obj = SimpleNamespace(
        source_text_hash=None,
        embedding=None,
        model_version="v1.5",
        updated_at=None,
    )

    mock_db = MagicMock()
    # First run: no existing embedding -> inserts new row
    first_filter = MagicMock()
    first_filter.first.return_value = None
    mock_db.query.return_value.filter.side_effect = [
        MagicMock(all=MagicMock(return_value=[movie])),
        first_filter,
        MagicMock(all=MagicMock(return_value=[movie])),
        MagicMock(first=MagicMock(return_value=existing_obj)),
    ]

    first_stats = IngestionService.index_all_movies(mock_db, require_real_embeddings=False)
    assert first_stats["indexed"] == 1
    assert first_stats["skipped"] == 0
    added_record = mock_db.add.call_args[0][0]
    existing_obj.source_text_hash = added_record.source_text_hash

    # Second run: matching hash -> skipped cleanly
    second_stats = IngestionService.index_all_movies(mock_db, require_real_embeddings=False)
    assert second_stats["indexed"] == 0
    assert second_stats["skipped"] == 1
