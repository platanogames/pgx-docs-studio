"""SearchIndex: SQLite FTS5 full-text search with incremental indexing."""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path

from app.models.doc import DocRecord

log = logging.getLogger("pgxdocs.search")

# Strip markdown formatting for plain-text indexing
_MD_STRIP_RE = re.compile(
    r"```[\s\S]*?```"  # fenced code blocks
    r"|`[^`]+`"  # inline code
    r"|\[\[[^\]]+\]\]"  # crossrefs
    r"|!\[[^\]]*\]\([^)]*\)"  # images
    r"|\[[^\]]*\]\([^)]*\)"  # links
    r"|^#{1,6}\s+"  # heading markers
    r"|[*_~`>|]"  # formatting chars
    r"|\|[-:]+\|",  # table separators
    re.MULTILINE,
)


class SearchIndex:
    """SQLite FTS5-backed full-text search with incremental updates."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def open(self) -> None:
        """Open the database and create tables if needed."""
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._create_tables()
        log.info("Search index opened: %s", self._db_path)

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------

    def index_doc(self, doc: DocRecord, raw_markdown: str) -> bool:
        """Index a single document. Returns True if actually indexed (not skipped)."""
        assert self._conn is not None

        # Check if already indexed with same hash (incremental)
        row = self._conn.execute(
            "SELECT content_hash FROM docs_meta WHERE doc_id = ?",
            (doc.doc_id,),
        ).fetchone()

        if row and row["content_hash"] == doc.content_hash:
            return False  # Already up-to-date

        # Prepare text fields
        headings_text = " ".join(h.text for h in doc.headings)
        body_text = _strip_markdown(raw_markdown)

        if row:
            # Update existing
            self._conn.execute(
                (
                    "UPDATE docs_meta "
                    "SET title=?, module_id=?, content_hash=?, modified_time=? "
                    "WHERE doc_id=?"
                ),
                (doc.title, doc.module_id, doc.content_hash, doc.modified_time, doc.doc_id),
            )
            # Delete old FTS entry and insert new
            self._conn.execute(
                "DELETE FROM docs_fts WHERE doc_id = ?",
                (doc.doc_id,),
            )
        else:
            # Insert new metadata
            self._conn.execute(
                (
                    "INSERT INTO docs_meta "
                    "(doc_id, title, module_id, content_hash, modified_time) "
                    "VALUES (?, ?, ?, ?, ?)"
                ),
                (doc.doc_id, doc.title, doc.module_id, doc.content_hash, doc.modified_time),
            )

        # Insert FTS entry
        self._conn.execute(
            "INSERT INTO docs_fts (doc_id, title, headings, body) VALUES (?, ?, ?, ?)",
            (doc.doc_id, doc.title, headings_text, body_text),
        )

        self._conn.commit()
        return True

    def reindex_all(self, docs: list[tuple[DocRecord, str]]) -> int:
        """Index multiple documents. Returns count of actually indexed docs."""
        indexed = 0
        for doc, raw_md in docs:
            if self.index_doc(doc, raw_md):
                indexed += 1
        log.info("Indexed %d / %d documents", indexed, len(docs))
        return indexed

    def remove_doc(self, doc_id: str) -> None:
        """Remove a document from the index."""
        assert self._conn is not None
        self._conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
        self._conn.execute("DELETE FROM docs_meta WHERE doc_id = ?", (doc_id,))
        self._conn.commit()

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        query: str,
        module: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        """
        Search documents using FTS5.
        Ranking: title (10x) > headings (5x) > body (1x).
        Returns list of {doc_id, title, module_id, snippet, score}.
        """
        assert self._conn is not None

        if not query or not query.strip():
            return []

        # Sanitize query for FTS5
        fts_query = _sanitize_fts_query(query.strip())
        if not fts_query:
            return []

        if module:
            sql = """
                SELECT
                    f.doc_id,
                    f.title,
                    m.module_id,
                    snippet(docs_fts, 3, '<mark>', '</mark>', '…', 40) AS snippet,
                    bm25(docs_fts, 0.0, 10.0, 5.0, 1.0) AS score
                FROM docs_fts f
                JOIN docs_meta m ON f.doc_id = m.doc_id
                WHERE docs_fts MATCH ?
                  AND m.module_id = ?
                ORDER BY score
                LIMIT ?
            """
            rows = self._conn.execute(sql, (fts_query, module, limit)).fetchall()
        else:
            sql = """
                SELECT
                    f.doc_id,
                    f.title,
                    m.module_id,
                    snippet(docs_fts, 3, '<mark>', '</mark>', '…', 40) AS snippet,
                    bm25(docs_fts, 0.0, 10.0, 5.0, 1.0) AS score
                FROM docs_fts f
                JOIN docs_meta m ON f.doc_id = m.doc_id
                WHERE docs_fts MATCH ?
                ORDER BY score
                LIMIT ?
            """
            rows = self._conn.execute(sql, (fts_query, limit)).fetchall()

        return [
            {
                "doc_id": r["doc_id"],
                "title": r["title"],
                "module_id": r["module_id"],
                "snippet": r["snippet"],
                "score": r["score"],
            }
            for r in rows
        ]

    def doc_count(self) -> int:
        """Return total number of indexed documents."""
        assert self._conn is not None
        row = self._conn.execute("SELECT COUNT(*) AS n FROM docs_meta").fetchone()
        return row["n"] if row else 0

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _create_tables(self) -> None:
        assert self._conn is not None
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS docs_meta (
                doc_id      TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                module_id   TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                modified_time REAL NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
                doc_id UNINDEXED,
                title,
                headings,
                body,
                tokenize='unicode61'
            );
        """)
        self._conn.commit()


def _strip_markdown(text: str) -> str:
    """Strip markdown formatting to get plain text for indexing."""
    return _MD_STRIP_RE.sub(" ", text).strip()


def _sanitize_fts_query(query: str) -> str:
    """
    Convert user query to a safe FTS5 query.
    Wraps each term in quotes to prevent FTS5 syntax errors.
    """
    # Remove FTS5 operators that could cause errors
    terms = []
    for word in query.split():
        # Strip special FTS chars
        clean = re.sub(r'["\'\(\)\*\+\-\^:]', "", word)
        if clean:
            terms.append(f'"{clean}"')
    return " ".join(terms)
