"""Extractive summarisation, written in plain Python.

The idea behind it: a sentence that uses many words that are rare in the rest of
the document is carrying information the document is about. Sentences made of
common words ("the report says that it is important to...") score low.

So each sentence is scored with TF-IDF over the document's own sentences, given
a small bonus for appearing early (writers usually lead with the point), and
near-duplicates are pushed down so the summary does not repeat itself. Nothing
is generated: every sentence in the output is a sentence from the input, which
is why this can never invent a fact.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

WORD_RE = re.compile(r"[A-Za-z0-9']+")

# Splitting on ". " is wrong for abbreviations, so these are protected first.
_ABBREVIATIONS = ("mr.", "mrs.", "ms.", "dr.", "prof.", "e.g.", "i.e.", "etc.", "vs.", "no.", "fig.")

STOPWORDS = frozenset(
    """
    a an the and or but if while of to in on at by for with without from as is are was were be
    been being it its this that these those there here we you they he she i not no do does did
    have has had can could should would may might will just than then so such own same too very
    also into over under about more most other some any each which who whom whose what when where
    why how all both few many much only own s t don now up out off again further once
    """.split()
)


@dataclass(frozen=True)
class Summary:
    """The result of a summarisation run."""

    text: str
    sentences: list[str]
    compression: float

    @property
    def sentence_count(self) -> int:
        return len(self.sentences)


def split_sentences(text: str) -> list[str]:
    """Split prose into sentences without pulling in an NLP library.

    Protects common abbreviations, then splits on ., ! or ? followed by
    whitespace, and drops fragments that have no letters in them.
    """
    protected = text.strip()
    for index, abbreviation in enumerate(_ABBREVIATIONS):
        protected = protected.replace(abbreviation, abbreviation.replace(".", f"<AB{index}>"))
        protected = protected.replace(abbreviation.capitalize(), abbreviation.capitalize().replace(".", f"<AB{index}>"))

    parts = re.split(r"(?<=[.!?])\s+", protected)
    sentences: list[str] = []
    for part in parts:
        restored = re.sub(r"<AB\d+>", ".", part).strip()
        if re.search(r"[A-Za-z]", restored):
            sentences.append(restored)
    return sentences


def tokenize(sentence: str) -> list[str]:
    """Lowercase word tokens with stopwords and single characters removed."""
    return [
        word
        for word in (match.lower() for match in WORD_RE.findall(sentence))
        if len(word) > 1 and word not in STOPWORDS
    ]


class ExtractiveSummarizer:
    """TF-IDF sentence ranking with a position bonus and redundancy penalty."""

    def __init__(self, position_weight: float = 0.35, redundancy_weight: float = 0.5) -> None:
        self.position_weight = position_weight
        self.redundancy_weight = redundancy_weight

    def summarize(self, text: str, max_sentences: int = 3) -> Summary:
        sentences = split_sentences(text)
        if not sentences:
            return Summary(text="", sentences=[], compression=0.0)
        if len(sentences) <= max_sentences:
            return Summary(text=" ".join(sentences), sentences=sentences, compression=1.0)

        tokenised = [tokenize(sentence) for sentence in sentences]
        idf = self._inverse_document_frequencies(tokenised)
        raw_scores = [self._score(tokens, idf) for tokens in tokenised]
        chosen = self._select(sentences, tokenised, raw_scores, max_sentences)

        picked = [sentences[index] for index in sorted(chosen)]
        summary_text = " ".join(picked)
        return Summary(
            text=summary_text,
            sentences=picked,
            compression=round(len(summary_text) / len(text.strip()), 3) if text.strip() else 0.0,
        )

    # --- internals -------------------------------------------------------

    @staticmethod
    def _inverse_document_frequencies(tokenised: list[list[str]]) -> dict[str, float]:
        document_count = len(tokenised)
        appearances: dict[str, int] = {}
        for tokens in tokenised:
            for word in set(tokens):
                appearances[word] = appearances.get(word, 0) + 1
        # +1 keeps a word that appears in every sentence from scoring zero.
        return {word: math.log((document_count + 1) / (count + 1)) + 1.0 for word, count in appearances.items()}

    @staticmethod
    def _score(tokens: list[str], idf: dict[str, float]) -> float:
        if not tokens:
            return 0.0
        weight = sum(idf.get(word, 0.0) for word in set(tokens))
        # Divide by length so a long sentence does not win by being long.
        return weight / math.sqrt(len(tokens))

    def _select(
        self,
        sentences: list[str],
        tokenised: list[list[str]],
        raw_scores: list[float],
        max_sentences: int,
    ) -> list[int]:
        total = len(sentences)
        chosen: list[int] = []
        candidates = list(range(total))

        while candidates and len(chosen) < max_sentences:
            best_index = max(candidates, key=lambda i: self._adjusted(i, raw_scores, tokenised, chosen, total))
            chosen.append(best_index)
            candidates.remove(best_index)
        return chosen

    def _adjusted(
        self,
        index: int,
        raw_scores: list[float],
        tokenised: list[list[str]],
        chosen: list[int],
        total: int,
    ) -> float:
        position_bonus = self.position_weight * (1.0 - index / total)
        similarity = max(
            (self._jaccard(tokenised[index], tokenised[other]) for other in chosen),
            default=0.0,
        )
        return raw_scores[index] + position_bonus - self.redundancy_weight * similarity

    @staticmethod
    def _jaccard(left: list[str], right: list[str]) -> float:
        a, b = set(left), set(right)
        if not a or not b:
            return 0.0
        return len(a & b) / len(a | b)
