"""Optional LLM summarisation, with the extractive engine as the safety net.

The service works with no API key at all: in that case every request is served
by the extractive engine. When OPENAI_API_KEY is set, requests go to an
OpenAI-compatible chat endpoint first, and any failure (timeout, 500, a reply
that looks like it ignored the instructions) falls back to the extractive
engine instead of returning an error to the user.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import httpx

from .summarizer import ExtractiveSummarizer, Summary

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You summarise text faithfully. Use only facts present in the input. "
    "Reply with the summary only: no preamble, no headings, no bullet points."
)


@dataclass
class SummaryResult:
    summary: str
    method: str  # "llm" | "extractive" | "extractive-fallback"
    sentences: int
    compression: float


class LlmClient:
    """A thin OpenAI-compatible chat client. Any base URL that speaks /chat/completions works."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 20.0,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def summarize(self, text: str, max_sentences: int) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Summarise this in at most {max_sentences} sentences:\n\n{text}",
                },
            ],
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
        content = body["choices"][0]["message"]["content"].strip()
        if not content:
            raise ValueError("The model returned an empty summary")
        return content


class SummarizerService:
    """Chooses the engine, and never lets the LLM path take the service down."""

    def __init__(self, extractive: ExtractiveSummarizer, llm: LlmClient | None = None) -> None:
        self.extractive = extractive
        self.llm = llm

    @classmethod
    def from_environment(cls) -> "SummarizerService":
        extractive = ExtractiveSummarizer()
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return cls(extractive, None)
        return cls(
            extractive,
            LlmClient(
                api_key=api_key,
                model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
                base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
                timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "20")),
            ),
        )

    @property
    def engine(self) -> str:
        return f"llm ({self.llm.model}) with extractive fallback" if self.llm else "extractive"

    def summarize(self, text: str, max_sentences: int) -> SummaryResult:
        if self.llm is not None:
            try:
                summary = self.llm.summarize(text, max_sentences)
                return SummaryResult(
                    summary=summary,
                    method="llm",
                    sentences=len([s for s in summary.replace("!", ".").replace("?", ".").split(".") if s.strip()]),
                    compression=round(len(summary) / len(text.strip()), 3),
                )
            except Exception as error:  # noqa: BLE001 - any LLM failure means "use the fallback"
                logger.warning("LLM summarisation failed, using extractive fallback: %s", error)

        summary: Summary = self.extractive.summarize(text, max_sentences)
        return SummaryResult(
            summary=summary.text,
            method="extractive" if self.llm is None else "extractive-fallback",
            sentences=summary.sentence_count,
            compression=summary.compression,
        )
