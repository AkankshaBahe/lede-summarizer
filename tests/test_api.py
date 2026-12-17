import pytest
from fastapi.testclient import TestClient

from app.llm import SummarizerService
from app.main import app, service
from app.summarizer import ExtractiveSummarizer

client = TestClient(app)

ARTICLE = (
    "The city council approved the new bus network on Tuesday after two years of consultation. "
    "The plan cuts eleven routes that carry fewer than forty passengers a day and adds four express "
    "services between the northern suburbs and the hospital district. Councillors said the changes "
    "would save about 2.4 million euros a year. Critics argued the cut routes are the only service "
    "for older residents who cannot drive. The new timetable takes effect in September."
)


def test_health_reports_the_engine():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "extractive" in response.json()["engine"]


def test_short_text_is_rejected_with_422():
    response = client.post("/api/summarize", json={"text": "too short"})
    assert response.status_code == 422


def test_summarise_returns_a_summary_and_stats():
    response = client.post("/api/summarize", json={"text": ARTICLE, "max_sentences": 2})
    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "extractive"
    assert body["sentences"] == 2
    assert body["characters_in"] == len(ARTICLE)
    assert body["characters_out"] < body["characters_in"]
    assert 0 < body["compression"] < 1


def test_sentence_budget_out_of_range_is_rejected():
    response = client.post("/api/summarize", json={"text": ARTICLE, "max_sentences": 99})
    assert response.status_code == 422


def test_page_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "Lede" in response.text


class ExplodingLlm:
    model = "stub-model"

    def summarize(self, text, max_sentences):
        raise TimeoutError("upstream took too long")


def test_llm_failure_falls_back_to_extractive(monkeypatch):
    failing = SummarizerService(ExtractiveSummarizer(), ExplodingLlm())
    monkeypatch.setattr("app.main.service", failing)
    response = client.post("/api/summarize", json={"text": ARTICLE, "max_sentences": 2})
    assert response.status_code == 200
    assert response.json()["method"] == "extractive-fallback"
    assert response.json()["summary"]


def test_llm_reply_is_used_when_it_works(monkeypatch):
    class WorkingLlm:
        model = "stub-model"

        def summarize(self, text, max_sentences):
            return "The council approved a smaller bus network that saves money."

    working = SummarizerService(ExtractiveSummarizer(), WorkingLlm())
    monkeypatch.setattr("app.main.service", working)
    response = client.post("/api/summarize", json={"text": ARTICLE, "max_sentences": 2})
    assert response.status_code == 200
    assert response.json()["method"] == "llm"
    assert response.json()["summary"].startswith("The council approved")
