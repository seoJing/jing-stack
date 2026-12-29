# MIT (c) 2024 Next Level Builder. See LICENSE in this folder.
# Adapted from nextlevelbuilder/ui-ux-pro-max-skill@c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6
# src/ui-ux-pro-max/scripts/core.py:54-58,237-238,255-258,269,522,527,
# 543-566,570-631,660-661,685-688,746-748,761-767,901-926,1029-1030.
# Jing Stack keeps UX search on seven rows, retaining the original BM25 and
# only synonyms relevant to these rows. No domain routing, cache or suggestions.

import csv
import re
from pathlib import Path
from math import log
from collections import defaultdict

_DATA = Path(__file__).with_name("ux-guidelines.csv")
_SEARCH_COLS = ["Category", "Issue", "Description", "Platform"]
_STOPWORDS = {
    "to", "in", "on", "at", "is", "of", "by", "or", "an", "if", "no", "so",
    "do", "be", "we", "it", "as", "the", "and", "for", "are", "was",
}
_SYNONYMS = {
    "a11y": "accessibility",
    "acessibilidade": "accessibility",
}
_ARABIC_DIACRITICS_RE = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0640]")
_UX_REWRITES = {"ux": "accessibility", "usability": "accessibility", "wcag": "accessibility"}


def _normalize(text):
    normalized = _ARABIC_DIACRITICS_RE.sub("", str(text))
    for variant, canonical in _SYNONYMS.items():
        normalized = re.sub(r"(?<!\w)" + re.escape(variant) + r"(?!\w)", canonical, normalized)
    return normalized


class BM25:
    """BM25 ranking algorithm for text search"""

    def __init__(self, k1=1.5, b=0.75):
        self.k1 = k1
        self.b = b
        self.corpus = []
        self.doc_lengths = []
        self.avgdl = 0
        self.idf = {}
        self.doc_freqs = defaultdict(int)
        self.N = 0
        self._term_freqs = []  # precomputed per-doc term frequencies

    def tokenize(self, text):
        """Lowercase, normalize synonyms, split, remove punctuation, filter stopwords"""
        text = _normalize(str(text).lower())
        text = re.sub(r'[^\w\s]', ' ', text)
        return [w for w in text.split() if len(w) >= 2 and w not in _STOPWORDS]

    def fit(self, documents):
        """Build BM25 index from documents"""
        self.corpus = [self.tokenize(doc) for doc in documents]
        self.N = len(self.corpus)
        if self.N == 0:
            return
        self.doc_lengths = [len(doc) for doc in self.corpus]
        self.avgdl = sum(self.doc_lengths) / self.N or 1.0

        self._term_freqs = []
        for doc in self.corpus:
            tf = defaultdict(int)
            for word in doc:
                tf[word] += 1
            self._term_freqs.append(tf)
            for word in tf:
                self.doc_freqs[word] += 1

        for word, freq in self.doc_freqs.items():
            self.idf[word] = log((self.N - freq + 0.5) / (freq + 0.5) + 1)

    def score(self, query):
        """Score all documents against query"""
        query_tokens = self.tokenize(query)
        scores = []

        for idx in range(self.N):
            score = 0
            doc_len = self.doc_lengths[idx]
            term_freqs = self._term_freqs[idx]

            for token in query_tokens:
                if token in self.idf:
                    tf = term_freqs.get(token, 0)
                    idf = self.idf[token]
                    numerator = tf * (self.k1 + 1)
                    denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / self.avgdl)
                    score += idf * numerator / denominator

            scores.append((idx, score))

        return sorted(scores, key=lambda x: x[1], reverse=True)


def _contains_phrase(text, phrase):
    if re.search(r"\w", phrase):
        return bool(re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', text))
    return phrase in text


def _rewrite_query(query, index):
    normalized = _normalize(query.lower())
    vocabulary = set(index.idf)
    replacement_terms = []
    for keyword, replacement in _UX_REWRITES.items():
        if not _contains_phrase(normalized, keyword):
            continue
        if set(index.tokenize(keyword)) & vocabulary:
            continue
        replacement_terms.append(replacement)
    if not replacement_terms:
        return query
    return f"{query} {' '.join(sorted(set(replacement_terms)))}"


def _valid_max_results(value):
    return not isinstance(value, bool) and isinstance(value, int) and 1 <= value <= 20


def search(query, max_results=3):
    """Return positive UX matches in rank order, with original CSV row numbers."""
    if not _valid_max_results(max_results):
        raise ValueError("max_results must be an integer from 1 to 20")
    with _DATA.open(encoding="utf-8", newline="") as f:
        data = list(csv.DictReader(f))

    documents = [" ".join(str(row.get(column, "")) for column in _SEARCH_COLS)
                 for row in data]
    index = BM25()
    index.fit(documents)
    search_query = _rewrite_query(query, index)
    ranked = index.score(search_query)

    # The upstream UX score floor, minimum margin and minimum coverage are all 0.
    results = []
    for idx, score in ranked[:max_results]:
        if score <= 0:
            continue
        row = data[idx]
        results.append(row)
    return results
