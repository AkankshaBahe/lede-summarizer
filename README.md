# Lede

Paste a block of text, get the few sentences that carry it.

**Live demo:** https://lede-ymgq.onrender.com

**First load:** free hosting sleeps after a quiet spell, so the first visit can take up to a minute. After that it is quick.

**API docs:** https://lede-ymgq.onrender.com/docs

![The app after summarising](docs/images/lede.png)

## What it does

One endpoint, `POST /api/summarize`, takes text and a sentence budget and returns a shorter
version of the same text, plus how much it compressed. The page in front of it is a textarea and a
button, because the point is the summariser, not the UI.

It runs in two modes:

- **Extractive** (default, no API key needed): scores the input's own sentences and keeps the best
  ones. It cannot invent a fact, because every sentence in the output came from the input.
- **LLM** (when `OPENAI_API_KEY` is set): sends the text to an OpenAI-compatible chat endpoint.
  Any failure there (timeout, 500, an empty reply) falls back to the extractive engine instead of
  returning an error, and the response says which engine actually produced the summary.

## How the extractive engine works

1. **Split** the text into sentences, protecting abbreviations (`Dr.`, `e.g.`) so they do not end a
   sentence.
2. **Tokenise** each sentence: lowercase words, stopwords and one-letter words removed.
3. **Score** each sentence with TF-IDF over the document's own sentences: a word that appears in
   most sentences says little, a word that appears in one says a lot. The score is the summed weight
   of the sentence's distinct words, divided by the square root of its length so long sentences do
   not win by being long.
4. **Adjust** for position (a small bonus for early sentences, since writers lead with the point) and
   for redundancy (subtract the word overlap with sentences already chosen, so the summary does not
   repeat itself).
5. **Reorder** the chosen sentences back into their original order, so the summary reads in the order
   the author wrote it.

No model, no downloads, no network: about 150 lines of Python.

## API

```bash
curl -s localhost:7860/api/summarize \
  -H 'content-type: application/json' \
  -d '{"text": "…at least 80 characters…", "max_sentences": 3}'
```

```json
{
  "summary": "The city council approved the new bus network on Tuesday…",
  "method": "extractive",
  "sentences": 3,
  "compression": 0.601,
  "characters_in": 613,
  "characters_out": 369
}
```

`method` is `llm`, `extractive`, or `extractive-fallback`. Request validation is Pydantic's:
text must be 80 to 20,000 characters, `max_sentences` between 1 and 8, and anything outside that
comes back as a 422 with the reason.

## Design decisions worth knowing

**The LLM is optional by construction.** `SummarizerService.from_environment()` decides at startup
whether an LLM client exists at all. The endpoint does not branch on it, and a failed LLM call is a
logged warning, not a 500. That is what keeps the free demo alive with no key and no spend.

**Extractive before generative, for the fallback.** A generative fallback would need a second model;
the extractive engine is deterministic, offline, and cannot hallucinate, which is the right shape for
"something went wrong upstream".

**The summary keeps the author's sentence order.** Ranking picks *which* sentences, not the order
they appear in: a summary that jumps around reads like a list of quotes, not a paragraph.

**No state, no database, no logging of input.** The service is a pure function behind HTTP, so it
scales by adding instances, and pasted text is not retained anywhere.

## Running it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 7860     # http://localhost:7860
pytest -q                                      # 15 tests
```

Environment: `OPENAI_API_KEY` (optional), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TIMEOUT_SECONDS`, `PORT`.

## Tests

15 tests, no network:

- sentence splitting, including abbreviations;
- the sentence budget is respected, output stays in the original order, output is deterministic;
- short text comes back whole; compression is a real fraction;
- the API returns 200 with stats, 422 on text that is too short or a sentence budget out of range;
- the LLM path is used when it works, and falls back to `extractive-fallback` when the client raises.

## Deployment

`Dockerfile` runs `uvicorn` on `$PORT`, so the same image works on any container host. The live demo
runs on a free instance, which sleeps when idle: the first request can take up to a minute to wake, then it is quick.

## What I would add next

- Cache identical requests briefly, since demo traffic repeats the same sample text.
- A per-IP rate limit on `/api/summarize` before it is exposed to real traffic.
- Sentence-level highlighting in the UI showing which input sentences were kept.
- A second extractive strategy (TextRank over sentence similarity) to compare against TF-IDF.
