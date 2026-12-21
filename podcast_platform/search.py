"""In-memory full-text search with TF-IDF style ranking."""
from __future__ import annotations

import math
import re
from collections import Counter

STOP_WORDS = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for",
              "with", "is", "are", "was", "were", "be", "it", "this", "that",
              "as", "at", "by", "from", "we", "you", "our", "your"}


def tokenize(text: str) -> list:
    return [token for token in re.findall(r"[a-z0-9']+", str(text).lower())
            if len(token) > 2 and token not in STOP_WORDS]


class SearchIndex:
    def __init__(self):
        self._documents: dict[str, dict] = {}
        self._term_counts: dict[str, Counter] = {}

    def add_document(self, document_id: str, title: str, body: str,
                     kind: str = "episode", tags=None) -> None:
        text = f"{title} {title} {body} {' '.join(tags or [])}"
        self._documents[document_id] = {"id": document_id, "title": title,
                                        "kind": kind, "tags": list(tags or [])}
        self._term_counts[document_id] = Counter(tokenize(text))

    def remove_document(self, document_id: str) -> bool:
        existed = document_id in self._documents
        self._documents.pop(document_id, None)
        self._term_counts.pop(document_id, None)
        return existed

    def clear(self) -> None:
        self._documents.clear()
        self._term_counts.clear()

    def document_count(self) -> int:
        return len(self._documents)

    def _idf(self, term: str) -> float:
        containing = sum(1 for counts in self._term_counts.values() if term in counts)
        return math.log((len(self._documents) + 1) / (containing + 1)) + 1

    def search(self, query: str, limit: int = 10, kind: str | None = None) -> list:
        terms = tokenize(query)
        if not terms or not self._documents:
            return []
        scores: dict[str, float] = {}
        for term in terms:
            idf = self._idf(term)
            for document_id, counts in self._term_counts.items():
                if counts.get(term):
                    tf = 1 + math.log(counts[term])
                    scores[document_id] = scores.get(document_id, 0.0) + tf * idf
        results = []
        for document_id, score in sorted(scores.items(), key=lambda kv: kv[1], reverse=True):
            document = self._documents[document_id]
            if kind and document["kind"] != kind:
                continue
            results.append({**document, "score": round(score, 4)})
            if len(results) >= limit:
                break
        return results

    def suggest(self, prefix: str, limit: int = 8) -> list:
        prefix = str(prefix).strip().lower()
        if not prefix:
            return []
        vocabulary = Counter()
        for counts in self._term_counts.values():
            for term, count in counts.items():
                if term.startswith(prefix):
                    vocabulary[term] += count
        return [term for term, _ in vocabulary.most_common(limit)]

    def related(self, document_id: str, limit: int = 5) -> list:
        if document_id not in self._term_counts:
            return []
        top_terms = [term for term, _ in self._term_counts[document_id].most_common(8)]
        results = [r for r in self.search(" ".join(top_terms), limit=limit + 1)
                   if r["id"] != document_id]
        return results[:limit]

    def index_episodes(self, episodes: list) -> int:
        for episode in episodes:
            data = episode.to_dict() if hasattr(episode, "to_dict") else episode
            body = f"{data.get('description', '')} {data.get('transcript', '')}"
            self.add_document(data["id"], data["title"], body, "episode", data.get("tags"))
        return len(episodes)

    def index_shows(self, shows: list) -> int:
        for show in shows:
            data = show.to_dict() if hasattr(show, "to_dict") else show
            self.add_document(data["id"], data["title"],
                              f"{data.get('description', '')} {data.get('host', '')}",
                              "show", data.get("tags"))
        return len(shows)
