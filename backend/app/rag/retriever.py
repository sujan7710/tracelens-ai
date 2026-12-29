from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import List, Sequence

from app.models.entities import KnowledgeDocument

_TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "into", "when", "where",
    "which", "their", "there", "then", "than", "also", "been", "being", "about",
    "after", "before", "over", "under", "your", "our", "all", "any", "use", "using",
    "event", "events", "detected", "service", "error", "errors", "warning", "logs",
}


@dataclass
class DocumentChunk:
    document: KnowledgeDocument
    chunk_index: int
    text: str


@dataclass
class RetrievalResult:
    document: KnowledgeDocument
    score: float  # Cosine similarity of TF-IDF vectors (lexical relevance, NOT a probability)
    snippet: str
    chunk_index: int = 0
    matched_terms: List[str] | None = None


def preprocess_query(text: str) -> List[str]:
    """Normalize and tokenize query text, removing noise punctuation and stop words."""
    if not text:
        return []
    lowered = text.lower()
    # Expand common snake/kebab/code tokens slightly for recall
    expanded = re.sub(r"[-/]", " ", lowered)
    tokens = _TOKEN_RE.findall(expanded)
    return [t for t in tokens if t not in _STOP_WORDS and not t.isdigit()]


def tokenize(text: str) -> List[str]:
    return preprocess_query(text)


def chunk_document_text(content: str, max_chars: int = 420, overlap_chars: int = 60) -> List[str]:
    """Split markdown/text knowledge docs into coherent section/paragraph chunks."""
    if not content or not content.strip():
        return []

    raw_sections = re.split(r"\n(?=#{1,3}\s)|\n\s*\n", content.strip())
    chunks: List[str] = []
    buffer = ""

    for section in raw_sections:
        sec = section.strip()
        if not sec:
            continue
        if len(buffer) + len(sec) + 2 <= max_chars:
            buffer = f"{buffer}\n\n{sec}".strip() if buffer else sec
        else:
            if buffer:
                chunks.append(buffer)
            if len(sec) <= max_chars:
                buffer = sec
            else:
                # Sliding window split for oversized sections
                start = 0
                while start < len(sec):
                    end = min(start + max_chars, len(sec))
                    chunks.append(sec[start:end].strip())
                    if end >= len(sec):
                        break
                    start = max(end - overlap_chars, start + 1)
                buffer = ""

    if buffer:
        chunks.append(buffer)

    return chunks or [content.strip()[:max_chars]]


def _build_snippet(chunk_text: str, query_tokens: Sequence[str], max_len: int = 240) -> str:
    clean = " ".join(chunk_text.split())
    if len(clean) <= max_len:
        return clean

    lower = clean.lower()
    best_pos = 0
    for tok in query_tokens:
        idx = lower.find(tok)
        if idx != -1:
            best_pos = max(0, idx - 50)
            break

    snippet = clean[best_pos : best_pos + max_len].strip()
    if best_pos > 0:
        snippet = "..." + snippet
    if best_pos + max_len < len(clean):
        snippet = snippet + "..."
    return snippet


def rank_documents_tfidf(
    query: str,
    documents: Sequence[KnowledgeDocument],
    top_k: int = 5,
    min_score: float = 0.02,
) -> List[RetrievalResult]:
    """
    Rank knowledge documents using chunked TF-IDF + cosine similarity.

    Returns the highest-scoring chunk per source document so callers receive
    focused excerpts with verifiable document IDs and lexical relevance scores
    (NOT calibrated probabilities).
    """
    if not query or not query.strip() or not documents:
        return []

    query_tokens = preprocess_query(query)
    if not query_tokens:
        return []

    chunks: List[DocumentChunk] = []
    chunk_tokens_list: List[List[str]] = []
    df: Counter[str] = Counter()

    for doc in documents:
        doc_chunks = chunk_document_text(doc.content)
        header_boost = f"{doc.title} {doc.tags} {doc.category}"
        for idx, text in enumerate(doc_chunks):
            weighted = f"{header_boost} {text}"
            toks = preprocess_query(weighted)
            if not toks:
                continue
            chunks.append(DocumentChunk(document=doc, chunk_index=idx, text=text))
            chunk_tokens_list.append(toks)
            for term in set(toks):
                df[term] += 1

    if not chunks:
        return []

    n_chunks = len(chunks)

    def idf(term: str) -> float:
        return math.log((n_chunks + 1) / (df.get(term, 0) + 1)) + 1.0

    q_tf = Counter(query_tokens)
    q_vec = {term: (1.0 + math.log(count)) * idf(term) for term, count in q_tf.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    best_per_doc: dict[int, RetrievalResult] = {}
    for chunk, toks in zip(chunks, chunk_tokens_list):
        d_tf = Counter(toks)
        d_vec = {term: (1.0 + math.log(count)) * idf(term) for term, count in d_tf.items()}
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0

        dot = sum(q_val * d_vec.get(term, 0.0) for term, q_val in q_vec.items())
        score = dot / (q_norm * d_norm)
        if score < min_score:
            continue

        matched_terms = sorted({t for t in q_vec.keys() if t in d_vec})
        candidate = RetrievalResult(
            document=chunk.document,
            score=round(score, 4),
            snippet=_build_snippet(chunk.text, query_tokens),
            chunk_index=chunk.chunk_index,
            matched_terms=matched_terms[:8],
        )

        prev = best_per_doc.get(chunk.document.id)
        if prev is None or candidate.score > prev.score:
            best_per_doc[chunk.document.id] = candidate

    results = sorted(best_per_doc.values(), key=lambda r: r.score, reverse=True)
    return results[:top_k]
