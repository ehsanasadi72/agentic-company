"""Bounded lexical search over currently visible knowledge revisions."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
from itertools import combinations
import re

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from agentic_company.db import KnowledgeChunkRow, KnowledgeRevisionRow, KnowledgeSourceRow
from agentic_company.knowledge_chunk_v1 import PARSER_VERSION, normalize_with_offsets

MAX_CANDIDATE_CHUNKS = 1000
MAX_QUERY_CHARS = 120
MAX_HITS = 20
MAX_FALLBACK_TERM_SPAN = 600
MAX_FALLBACK_QUOTE_CHARS = 700
SNIPPET_CONTEXT_CHARS = 80
_STOPWORDS = {"the", "and", "for", "with", "from", "into", "about", "this", "that",
              "how", "what", "which", "where", "when", "does", "can", "is", "are"}

# Match a bounded English vocabulary against the original visible text.
_QUERY_FORMS = {
    "approval": ("approval", "signoff"),
    "budget": ("budget", "spending limit"),
    "catalog": ("catalog", "catalogue"),
    "goal": ("goal", "objective"),
    "project": ("project", "initiative"),
    "task": ("task", "work item"),
    "team": ("team", "group"),
    "workspace": ("workspace", "work space"),
}
_CONCEPTS = {word: concept for concept, forms in _QUERY_FORMS.items() for word in forms}
_WORD_PATTERN = re.compile(r"\w+")
_PHRASE_PATTERN = re.compile("(?<!\\w)(?:" + "|".join(
    " +".join(re.escape(word) for word in form.split())
    for form in sorted(_CONCEPTS, key=lambda value: (-len(value), value)) if " " in form
) + r")(?!\w)|\w+")


def _stem(word: str) -> str:
    if word.isascii() and len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if word.isascii() and len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _concept_form(word: str) -> str:
    word = " ".join(word.split())
    return word if word in _CONCEPTS else _stem(word)


def _words(normalized: str, *, conceptual: bool = False) -> list[tuple[str, int, int]]:
    pattern = _PHRASE_PATTERN if conceptual else _WORD_PATTERN
    normalize = _concept_form if conceptual else _stem
    return [(normalize(match.group()),
             match.start(), match.end()) for match in pattern.finditer(normalized)]


def find_exact_phrase(content: str, query: str) -> int:
    """Find a normalized phrase while preserving identifier boundaries."""
    identifiers = [(match.start(), match.end()) for match in
                   re.finditer(r"[^\W_]+(?:[-_][^\W_]+)+", query)]
    start = content.find(query)
    while start >= 0:
        if not identifiers or all(_identifier_boundary(content, start + first, start + last)
                                  for first, last in identifiers):
            return start
        start = content.find(query, start + 1)
    return -1


def _identifier_boundary(content: str, start: int, end: int) -> bool:
    before = content[start - 1] if start else ""
    after = content[end] if end < len(content) else ""
    leading = bool(before) and (before.isalnum() or before == "_" or
                                (before == "." and start > 1 and content[start - 2].isalnum()))
    trailing = bool(after) and (after.isalnum() or after in "_-" or
                                 (after == "." and end + 1 < len(content) and content[end + 1].isalnum()))
    return not leading and not trailing


def _protected_positions(content: str, identifier: str) -> list[int]:
    return [match.start() for match in re.finditer(re.escape(identifier), content)
            if _identifier_boundary(content, match.start(), match.end())]


def _protected_span(positions: list[tuple[str, int, int]], identifier: str,
                    identifier_starts: list[int], required_terms: int) -> tuple[int, int, int] | None:
    events = sorted([(start, end, word) for word, start, end in positions] +
                    [(start, start + len(identifier), None) for start in identifier_starts],
                    key=lambda item: (item[0], item[1]))
    term_counts: dict[str, int] = {}
    identifier_count = 0
    left = 0
    best = None
    for _, end, word in events:
        if word is None:
            identifier_count += 1
        else:
            term_counts[word] = term_counts.get(word, 0) + 1
        while identifier_count and len(term_counts) >= required_terms:
            width = end - events[left][0]
            candidate = (width, events[left][0], end)
            if width <= MAX_FALLBACK_TERM_SPAN and (best is None or candidate < best):
                best = candidate
            old_word = events[left][2]
            if old_word is None:
                identifier_count -= 1
            else:
                term_counts[old_word] -= 1
                if not term_counts[old_word]:
                    del term_counts[old_word]
            left += 1
    return best


def _fallback_hits(session: Session, scope: tuple, normalized_query: str,
                   limit: int, *, conceptual: bool = False) -> list[KnowledgeHit]:
    tokens = re.findall(r"\w+(?:-\w+)*", normalized_query)
    numeric_identifiers = [token for token in tokens if any(char.isdigit() for char in token)]
    protected = tuple(dict.fromkeys(numeric_identifiers or
                                    [token for token in tokens if "-" in token]))
    # Multiple identifiers need a separate bounded query contract; never guess
    # which one a partial quote supports.
    if len(protected) > 1:
        return []
    identifier = protected[0] if protected else None
    if conceptual and identifier:
        return []
    identifier_parts = {word for word, _, _ in _words(identifier)} if identifier else set()
    raw_terms = tuple(dict.fromkeys(word for word, _, _ in _words(normalized_query, conceptual=conceptual)
                                if len(word) >= 3 and word not in _STOPWORDS and
                                word not in identifier_parts))[:8]
    concepts = _CONCEPTS if conceptual else {}
    terms = tuple(dict.fromkeys(concepts.get(word, word) for word in raw_terms))
    if len(terms) < (1 if identifier else 2):
        return []
    if conceptual and sum(term in _QUERY_FORMS for term in terms) < 2:
        return []
    candidate_scope = list(scope)
    if identifier:
        candidate_scope.append(KnowledgeChunkRow.normalized_content.contains(identifier, autoescape=True))
    forms = [or_(*(and_(*(KnowledgeChunkRow.normalized_content.contains(part, autoescape=True)
                         for part in alias.split()))
                  for alias in (_QUERY_FORMS.get(term, (term,)) if conceptual else (term,))))
             for term in terms]
    candidate_scope.append(or_(*(and_(left, right) for left, right in combinations(forms, 2)))
                           if conceptual else or_(*forms))
    rows = session.execute(select(KnowledgeSourceRow, KnowledgeRevisionRow, KnowledgeChunkRow)
        .join(KnowledgeRevisionRow,
              (KnowledgeRevisionRow.source_id == KnowledgeSourceRow.id) &
              (KnowledgeRevisionRow.workspace_id == KnowledgeSourceRow.workspace_id) &
              (KnowledgeRevisionRow.revision == KnowledgeSourceRow.current_revision))
        .join(KnowledgeChunkRow,
              (KnowledgeChunkRow.workspace_id == KnowledgeSourceRow.workspace_id) &
              (KnowledgeChunkRow.source_id == KnowledgeSourceRow.id) &
              (KnowledgeChunkRow.revision == KnowledgeSourceRow.current_revision))
        .where(*candidate_scope)
        .order_by(KnowledgeSourceRow.id, KnowledgeChunkRow.ordinal)
        .limit(MAX_CANDIDATE_CHUNKS + 1)).all()
    if len(rows) > MAX_CANDIDATE_CHUNKS:
        raise KnowledgeSearchError("SEARCH_INDEX_REQUIRED")
    ranked: dict[str, tuple[int, KnowledgeHit]] = {}
    for source, revision, chunk in rows:
        content = revision.content
        try:
            encoded = content.encode("utf-8")
        except (AttributeError, UnicodeError):
            raise KnowledgeSearchError("SEARCH_CORPUS_INVALID") from None
        if (not isinstance(content, str) or
                hashlib.sha256(encoded).hexdigest() != revision.content_sha256 or
                chunk.content_sha256 != revision.content_sha256 or
                chunk.parser_version != PARSER_VERSION or
                not 0 <= chunk.start_char < chunk.end_char <= len(content)):
            raise KnowledgeSearchError("SEARCH_CORPUS_INVALID")
        normalized, offsets = normalize_with_offsets(content[chunk.start_char:chunk.end_char])
        if normalized != chunk.normalized_content:
            raise KnowledgeSearchError("SEARCH_CORPUS_INVALID")
        identifier_starts = _protected_positions(normalized, identifier) if identifier else []
        if identifier and not identifier_starts:
            continue
        term_set = set(terms)
        word_positions = [(concepts.get(word, word), start, end)
                          for word, start, end in _words(normalized, conceptual=conceptual)]
        matched = term_set & {word for word, _, _ in word_positions}
        title, _ = normalize_with_offsets(source.title)
        title_words = {concepts.get(word, word) for word, _, _ in _words(title, conceptual=conceptual)}
        title_terms = term_set & title_words
        coverage = len(matched | title_terms)
        minimum = 1 if identifier else 2
        if (conceptual and len(matched) < max(2, (3 * len(terms) + 3) // 4)) or coverage < minimum or (not title_terms and
                                  coverage < max(minimum, (3 * len(terms) + 3) // 4)):
            continue
        positions = [(word, start, end) for word, start, end in word_positions if word in matched]
        span = _protected_span(positions, identifier, identifier_starts,
                               min(2, len(terms))) if identifier else None
        if not identifier:
            for index, (first_word, first_start, _) in enumerate(positions):
                for second_word, _, second_end in positions[index + 1:]:
                    if second_end - first_start > MAX_FALLBACK_TERM_SPAN:
                        break
                    if second_word != first_word:
                        candidate = (second_end - first_start, first_start, second_end)
                        if span is None or candidate < span:
                            span = candidate
                        break
        if span is None:
            continue
        _, first, last = span
        start = chunk.start_char + max(0, offsets[first] - 40)
        end = chunk.start_char + min(len(content[chunk.start_char:chunk.end_char]), offsets[last - 1] + 41)
        end = min(end, start + MAX_FALLBACK_QUOTE_CHARS)
        quote = content[start:end]
        quote_words = {word for word, _, _ in _words(normalize_with_offsets(quote)[0], conceptual=conceptual)}
        quote_terms = {concepts.get(word, word) for word in quote_words}
        if conceptual and not any(word in concepts and concepts[word] in term_set
                                 for word in quote_words - set(raw_terms)):
            continue
        overlap = len(matched & quote_terms)
        if overlap < (1 if identifier else 2) or (identifier and
            not _protected_positions(normalize_with_offsets(quote)[0], identifier)):
            continue
        # A document named by the query should outrank another document that
        # merely contains a few generic workflow terms in its body.
        score = len(matched) * 10 + len(title_terms) * 20 + overlap * 3
        hit = KnowledgeHit(source.id, source.title, revision.revision,
            revision.content_sha256, start, end, quote,
            content[max(0, start - SNIPPET_CONTEXT_CHARS):end + SNIPPET_CONTEXT_CHARS])
        prior = ranked.get(source.id)
        if prior is None or score > prior[0]:
            ranked[source.id] = (score, hit)
    if not ranked:
        return []
    best = max(score for score, _ in ranked.values())
    return [hit for score, hit in sorted(ranked.values(),
        key=lambda item: (-item[0], item[1].source_id))
        if score >= best - 3][:limit]


class KnowledgeSearchError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class KnowledgeHit:
    source_id: str
    source_title: str
    revision: int
    content_sha256: str
    start: int
    end: int
    quote: str
    snippet: str

    def view(self) -> dict:
        return self.__dict__.copy()

    def claim(self, *, adjacent_text: bool = False) -> dict:
        start = max(0, self.start - SNIPPET_CONTEXT_CHARS) if adjacent_text else self.start
        quote = self.snippet if adjacent_text else self.quote
        return {"source_id": self.source_id, "revision": self.revision,
                "content_sha256": self.content_sha256, "start": start,
                "end": start + len(quote), "quote": quote}


def shared_source_ids(session: Session, workspace_id: str, source_ids: set[str]) -> set[str]:
    return set(session.scalars(select(KnowledgeSourceRow.id).where(
        KnowledgeSourceRow.workspace_id == workspace_id, KnowledgeSourceRow.status == "active",
        KnowledgeSourceRow.visibility == "workspace", KnowledgeSourceRow.id.in_(source_ids))))


def search_visible_knowledge(session: Session, workspace_id: str, principal_id: str,
                             query: str, *, limit: int = MAX_HITS,
                             workspace_only: bool = False,
                             source_ids: tuple[str, ...] | None = None) -> list[KnowledgeHit]:
    """Return the existing bounded top-hit search for independent callers."""
    if type(limit) is not int or not 1 <= limit <= MAX_HITS:
        raise KnowledgeSearchError("SEARCH_QUERY_INVALID")
    return _search_visible_knowledge(session, workspace_id, principal_id, query,
        limit=limit, workspace_only=workspace_only, source_ids=source_ids)


def search_visible_knowledge_candidates(session: Session, workspace_id: str,
                                        principal_id: str, query: str) -> list[KnowledgeHit]:
    """Internal Work search ranking, bounded by the existing corpus ceiling.

    Preserve exact-first, lexical and conceptual relevance semantics. The
    federated reader paginates this current ranked set after reauthorization;
    this is not an unlimited index scan or a model-context expansion.
    """
    return _search_visible_knowledge(session, workspace_id, principal_id, query,
        limit=MAX_CANDIDATE_CHUNKS)


def _search_visible_knowledge(session: Session, workspace_id: str, principal_id: str,
                              query: str, *, limit: int,
                              workspace_only: bool = False,
                              source_ids: tuple[str, ...] | None = None) -> list[KnowledgeHit]:
    """Search only active, visible current revisions; never return a stale citation.

    PostgreSQL uses the trigram index for candidate chunks; exact offsets are
    checked against the immutable original revision before a hit is returned.
    The HTTP caller must enforce current Workspace membership before invoking it.
    """
    if (type(query) is not str or not 1 <= len(query) <= MAX_QUERY_CHARS or
            not query.strip() or "\x00" in query or
            type(limit) is not int or not 1 <= limit <= MAX_CANDIDATE_CHUNKS):
        raise KnowledgeSearchError("SEARCH_QUERY_INVALID")
    try:
        query.encode("utf-8")
        normalized_query, _ = normalize_with_offsets(query.strip())
    except UnicodeError:
        raise KnowledgeSearchError("SEARCH_QUERY_INVALID") from None
    if not normalized_query.strip():
        raise KnowledgeSearchError("SEARCH_QUERY_INVALID")
    visibility = (KnowledgeSourceRow.visibility == "workspace" if workspace_only else
                  or_(KnowledgeSourceRow.owner_principal_id == principal_id,
                      KnowledgeSourceRow.visibility == "workspace"))
    scope = (KnowledgeSourceRow.workspace_id == workspace_id,
             KnowledgeSourceRow.status == "active", visibility)
    if source_ids is not None:
        scope += (KnowledgeSourceRow.id.in_(source_ids),)
    stale = session.scalar(select(KnowledgeSourceRow.id).where(*scope,
        or_(KnowledgeSourceRow.indexed_revision.is_(None),
            KnowledgeSourceRow.indexed_revision != KnowledgeSourceRow.current_revision)).limit(1))
    if stale:
        raise KnowledgeSearchError("SEARCH_INDEX_REQUIRED")
    rows = session.execute(select(KnowledgeSourceRow, KnowledgeRevisionRow, KnowledgeChunkRow)
        .join(KnowledgeRevisionRow,
              (KnowledgeRevisionRow.source_id == KnowledgeSourceRow.id) &
              (KnowledgeRevisionRow.workspace_id == KnowledgeSourceRow.workspace_id) &
              (KnowledgeRevisionRow.revision == KnowledgeSourceRow.current_revision))
        .join(KnowledgeChunkRow,
              (KnowledgeChunkRow.workspace_id == KnowledgeSourceRow.workspace_id) &
              (KnowledgeChunkRow.source_id == KnowledgeSourceRow.id) &
              (KnowledgeChunkRow.revision == KnowledgeSourceRow.current_revision))
        .where(*scope, KnowledgeChunkRow.normalized_content.contains(normalized_query, autoescape=True))
        .order_by(KnowledgeSourceRow.id, KnowledgeChunkRow.ordinal)
        .limit(MAX_CANDIDATE_CHUNKS + 1)).all()
    if len(rows) > MAX_CANDIDATE_CHUNKS:
        raise KnowledgeSearchError("SEARCH_INDEX_REQUIRED")
    hits: list[KnowledgeHit] = []
    seen: set[str] = set()
    for source, revision, chunk in rows:
        if source.id in seen:
            continue
        try:
            encoded = revision.content.encode("utf-8")
        except (AttributeError, UnicodeError):
            raise KnowledgeSearchError("SEARCH_CORPUS_INVALID") from None
        if (hashlib.sha256(encoded).hexdigest() != revision.content_sha256 or
                chunk.content_sha256 != revision.content_sha256 or
                chunk.parser_version != PARSER_VERSION or
                not 0 <= chunk.start_char < chunk.end_char <= len(revision.content)):
            raise KnowledgeSearchError("SEARCH_CORPUS_INVALID")
        normalized, offsets = normalize_with_offsets(revision.content[chunk.start_char:chunk.end_char])
        if normalized != chunk.normalized_content:
            raise KnowledgeSearchError("SEARCH_CORPUS_INVALID")
        match = find_exact_phrase(normalized, normalized_query)
        if match < 0:
            continue
        start = chunk.start_char + offsets[match]
        end = chunk.start_char + offsets[match + len(normalized_query) - 1] + 1
        hits.append(KnowledgeHit(source.id, source.title, revision.revision,
            revision.content_sha256, start, end, revision.content[start:end],
            revision.content[max(0, start - SNIPPET_CONTEXT_CHARS):end + SNIPPET_CONTEXT_CHARS]))
        seen.add(source.id)
        if len(hits) >= limit:
            break
    if hits:
        return hits
    lexical = _fallback_hits(session, scope, normalized_query, limit)
    return lexical or _fallback_hits(session, scope, normalized_query, limit, conceptual=True)
