"""HTTP layer for the summariser: one endpoint, one page, no state."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .llm import SummarizerService
from .schemas import SummarizeRequest, SummarizeResponse

logging.basicConfig(level=logging.INFO)

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="Lede — text summariser",
    description="Summarise a block of text. Runs extractively by default, with an optional LLM engine.",
    version="1.0.0",
)

service = SummarizerService.from_environment()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": service.engine}


@app.post("/api/summarize", response_model=SummarizeResponse)
def summarize(request: SummarizeRequest) -> SummarizeResponse:
    result = service.summarize(request.text, request.max_sentences)
    return SummarizeResponse(
        summary=result.summary,
        method=result.method,
        sentences=result.sentences,
        compression=result.compression,
        characters_in=len(request.text),
        characters_out=len(result.summary),
    )


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
