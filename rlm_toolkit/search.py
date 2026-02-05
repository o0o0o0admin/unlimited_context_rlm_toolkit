"""RLM Search System

Vector search and temporal analysis for content discovery.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import pickle
from datetime import datetime


class SimpleEmbedding:
    """
    Lightweight embedding using TF-IDF weighted word vectors.
    No heavy ML dependencies - pure Python.
    """

    def __init__(self, vector_size: int = 100):
        self.vector_size = vector_size
        self.vocab: Dict[str, int] = {}
        self.idf: Dict[str, float] = {}

    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization."""
        return re.findall(r"\b[a-zA-Z]{2,}\b", text.lower())

    def _build_vocab(self, texts: List[str]):
        """Build vocabulary from texts."""
        word_docs: Dict[str, int] = {}

        for text in texts:
            words = set(self._tokenize(text))
            for word in words:
                word_docs[word] = word_docs.get(word, 0) + 1

        # Calculate IDF
        n_docs = len(texts)
        for word, doc_count in word_docs.items():
            if doc_count >= 2:  # Min document frequency
                self.idf[word] = n_docs / doc_count
                if word not in self.vocab:
                    self.vocab[word] = len(self.vocab)

    def embed(self, text: str) -> List[float]:
        """Create embedding vector for text."""
        words = self._tokenize(text)

        # TF-IDF weighted vector
        vector = [0.0] * min(len(self.vocab), self.vector_size)

        word_counts: Dict[str, int] = {}
        for word in words:
            word_counts[word] = word_counts.get(word, 0) + 1

        for word, count in word_counts.items():
            if word in self.vocab and word in self.idf:
                idx = self.vocab[word]
                if idx < self.vector_size:
                    tf = count / len(words)
                    vector[idx] = tf * self.idf[word]

        # Normalize
        magnitude = sum(x * x for x in vector) ** 0.5
        if magnitude > 0:
            vector = [x / magnitude for x in vector]

        return vector


class VectorStore:
    """Simple vector database for semantic search."""

    def __init__(self, embedding_dim: int = 100):
        self.embedding_dim = embedding_dim
        self.embedder = SimpleEmbedding(vector_size=embedding_dim)
        self.vectors: List[List[float]] = []
        self.metadata: List[Dict[str, Any]] = []
        self.texts: List[str] = []
        self.built = False

    def add_documents(self, documents: List[Tuple[str, Dict[str, Any]]]):
        """
        Add documents with metadata.

        Args:
            documents: List of (text, metadata) tuples
        """
        texts = [doc[0] for doc in documents]

        # Build vocabulary
        if not self.built:
            self.embedder._build_vocab(texts)
            self.built = True

        # Embed and store
        for text, meta in documents:
            vector = self.embedder.embed(text)
            self.vectors.append(vector)
            self.metadata.append(meta)
            self.texts.append(text)

    def cosine_similarity(self, v1: List[float], v2: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot = sum(a * b for a, b in zip(v1, v2))
        mag1 = sum(a * a for a in v1) ** 0.5
        mag2 = sum(b * b for b in v2) ** 0.5
        if mag1 == 0 or mag2 == 0:
            return 0.0
        return dot / (mag1 * mag2)

    def search(
        self,
        query: str,
        top_k: int = 5,
        threshold: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents.

        Returns:
            List of results with similarity score, text, and metadata
        """
        query_vector = self.embedder.embed(query)

        # Calculate similarities
        results = []
        for i, doc_vector in enumerate(self.vectors):
            similarity = self.cosine_similarity(query_vector, doc_vector)
            if similarity >= threshold:
                results.append(
                    {
                        "score": similarity,
                        "text": self.texts[i],
                        "metadata": self.metadata[i],
                        "index": i,
                    }
                )

        # Sort by score
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def save(self, path: Path):
        """Save vector store to disk."""
        data = {
            "vectors": self.vectors,
            "metadata": self.metadata,
            "texts": self.texts,
            "embedding_dim": self.embedding_dim,
            "vocab": self.embedder.vocab,
            "idf": self.embedder.idf,
        }
        with open(path, "wb") as f:
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)

    def load(self, path: Path):
        """Load vector store from disk."""
        with open(path, "rb") as f:
            data = pickle.load(f)

        self.vectors = data["vectors"]
        self.metadata = data["metadata"]
        self.texts = data["texts"]
        self.embedding_dim = data["embedding_dim"]
        self.embedder.vocab = data["vocab"]
        self.embedder.idf = data["idf"]
        self.built = True


class VectorSearch:
    """High-level vector search interface."""

    def __init__(self, embedding_dim: int = 100):
        self.store = VectorStore(embedding_dim=embedding_dim)

    def index_chunks(self, chunks: List[Any]):
        """Index a list of chunks for search."""
        documents = []
        for chunk in chunks:
            if hasattr(chunk, "content"):
                text = chunk.content
                meta = getattr(chunk, "metadata", {})
            elif isinstance(chunk, dict):
                text = chunk.get("content", str(chunk))
                meta = chunk
            else:
                text = str(chunk)
                meta = {}

            documents.append((text, meta))

        self.store.add_documents(documents)

    def find_similar(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Find chunks similar to query."""
        return self.store.search(query, top_k=top_k)

    def find_related(self, chunk_index: int, top_k: int = 5) -> List[Dict[str, Any]]:
        """Find chunks related to a given chunk."""
        if chunk_index >= len(self.store.vectors):
            return []

        query_vector = self.store.vectors[chunk_index]

        # Calculate similarities
        results = []
        for i, doc_vector in enumerate(self.store.vectors):
            if i != chunk_index:  # Exclude self
                similarity = self.store.cosine_similarity(query_vector, doc_vector)
                results.append(
                    {
                        "score": similarity,
                        "text": self.store.texts[i],
                        "metadata": self.store.metadata[i],
                        "index": i,
                    }
                )

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]


class TemporalAnalyzer:
    """Analyze time-series patterns in content."""

    # Common timestamp patterns
    TIMESTAMP_PATTERNS = [
        r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)",  # ISO 8601
        r"(\d{2}/\d{2}/\d{4}\s+\d{1,2}:\d{2}:\d{2}(?:\s*[AP]M)?)",  # US format
        r"(\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2})",  # European format
        r"(\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})",  # Syslog format
        r"(\d{10,13})",  # Unix timestamp
    ]

    def __init__(self):
        self.patterns = [re.compile(p) for p in self.TIMESTAMP_PATTERNS]

    def extract_timestamps(self, content: str) -> List[Tuple[int, datetime]]:
        """Extract timestamps from content with positions."""
        timestamps: List[Tuple[int, datetime]] = []

        for pattern in self.patterns:
            for match in pattern.finditer(content):
                pos = match.start()
                timestamp_str = match.group(1)

                # Try to parse
                dt = self._parse_timestamp(timestamp_str)
                if dt:
                    timestamps.append((pos, dt))

        return sorted(timestamps, key=lambda x: x[0])

    def _parse_timestamp(self, ts_str: str) -> Optional[datetime]:
        """Parse various timestamp formats."""
        # Try Unix timestamp first
        if ts_str.isdigit():
            try:
                ts = int(ts_str)
                if len(ts_str) == 13:  # Milliseconds
                    ts = ts / 1000
                elif len(ts_str) == 10:  # Seconds
                    pass
                else:
                    return None
                return datetime.fromtimestamp(ts)
            except (ValueError, OSError):
                return None

        # Try ISO format
        formats = [
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
            "%m/%d/%Y %H:%M:%S",
            "%d-%m-%Y %H:%M:%S",
            "%b %d %H:%M:%S",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(ts_str, fmt)
            except ValueError:
                continue

        return None

    def analyze_patterns(
        self,
        content: str,
        window_minutes: int = 60,
    ) -> Dict[str, Any]:
        """
        Analyze temporal patterns in content.

        Returns:
            Dict with temporal analysis results
        """
        timestamps = self.extract_timestamps(content)

        if not timestamps:
            return {
                "has_timestamps": False,
                "count": 0,
            }

        # Convert to just datetimes
        datetimes = [ts for _, ts in timestamps]

        # Time range
        time_range = {
            "start": min(datetimes),
            "end": max(datetimes),
            "duration_hours": (max(datetimes) - min(datetimes)).total_seconds() / 3600,
        }

        # Frequency analysis
        time_buckets: Dict[str, int] = {}
        for dt in datetimes:
            bucket = dt.strftime("%Y-%m-%d %H:00")
            time_buckets[bucket] = time_buckets.get(bucket, 0) + 1

        # Find spikes
        avg_freq = len(datetimes) / max(len(time_buckets), 1)
        spikes = {
            bucket: count
            for bucket, count in time_buckets.items()
            if count > avg_freq * 2
        }

        # Gap detection
        gaps: List[Dict[str, Any]] = []
        sorted_dts = sorted(datetimes)
        for i in range(1, len(sorted_dts)):
            gap = (sorted_dts[i] - sorted_dts[i - 1]).total_seconds() / 60
            if gap > window_minutes:
                gaps.append(
                    {
                        "start": sorted_dts[i - 1],
                        "end": sorted_dts[i],
                        "gap_minutes": gap,
                    }
                )

        return {
            "has_timestamps": True,
            "count": len(timestamps),
            "time_range": time_range,
            "hourly_distribution": time_buckets,
            "spikes": spikes,
            "gaps": gaps,
            "avg_events_per_hour": len(datetimes)
            / max(time_range["duration_hours"], 1),
        }

    def extract_time_window(
        self,
        content: str,
        start: datetime,
        end: datetime,
    ) -> str:
        """Extract content within a time window."""
        timestamps = self.extract_timestamps(content)

        start_pos = None
        end_pos = None

        for pos, ts in timestamps:
            if start_pos is None and ts >= start:
                start_pos = pos
            if ts > end:
                end_pos = pos
                break

        if start_pos is None:
            return ""

        if end_pos is None:
            end_pos = len(content)

        return content[start_pos:end_pos]


# Convenience functions
def vector_search(
    chunks: List[Any],
    query: str,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """Perform vector search on chunks.

    Args:
        chunks: List of chunks to search
        query: Search query
        top_k: Number of results

    Returns:
        List of search results
    """
    searcher = VectorSearch()
    searcher.index_chunks(chunks)
    return searcher.find_similar(query, top_k)


def analyze_temporal(content: str) -> Dict[str, Any]:
    """Analyze temporal patterns in content.

    Args:
        content: Text content with timestamps

    Returns:
        Temporal analysis results
    """
    analyzer = TemporalAnalyzer()
    return analyzer.analyze_patterns(content)


def find_similar_chunks(
    chunks: List[Any],
    target_chunk: Any,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """Find chunks similar to a target chunk.

    Args:
        chunks: List of all chunks
        target_chunk: Target chunk to find similar to
        top_k: Number of results

    Returns:
        List of similar chunks
    """
    searcher = VectorSearch()
    searcher.index_chunks(chunks)

    # Find target index
    target_idx = None
    for i, chunk in enumerate(chunks):
        if chunk is target_chunk or (
            hasattr(chunk, "index")
            and hasattr(target_chunk, "index")
            and chunk.index == target_chunk.index
        ):
            target_idx = i
            break

    if target_idx is None:
        return []

    return searcher.find_related(target_idx, top_k)
