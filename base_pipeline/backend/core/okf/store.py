"""
SQLite + FTS5 Typed Knowledge Graph Store for Pradeep's OKF.
Designed for low-memory environments (1 GB RAM OCI VM): <15 MB RSS, <2 ms queries,
strict public/private/draft visibility isolation, and multi-hop graph traversal.
"""

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VALID_VISIBILITIES = ("public", "private", "draft")
VALID_NODE_TYPES = (
    "Person",
    "Project",
    "Skill",
    "Concept",
    "Experience",
    "Certification",
    "OpenSourcePR",
    "GitHubRepo",
    "LogEntry",
    "MemoryFact",
)


class OKFStore:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def initialize(self):
        with self._lock:
            if self._initialized:
                return
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS nodes (
                        id TEXT PRIMARY KEY,
                        node_type TEXT NOT NULL,
                        title TEXT NOT NULL,
                        summary TEXT NOT NULL DEFAULT '',
                        aliases_json TEXT NOT NULL DEFAULT '[]',
                        attributes_json TEXT NOT NULL DEFAULT '{}',
                        visibility TEXT NOT NULL DEFAULT 'public' CHECK (visibility IN ('public', 'private', 'draft')),
                        maturity TEXT NOT NULL DEFAULT '',
                        source TEXT NOT NULL DEFAULT 'seed',
                        confidence REAL NOT NULL DEFAULT 1.0,
                        updated_at REAL NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(node_type);
                    CREATE INDEX IF NOT EXISTS idx_nodes_visibility ON nodes(visibility);

                    CREATE TABLE IF NOT EXISTS edges (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        src_id TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
                        rel_type TEXT NOT NULL,
                        dst_id TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
                        weight REAL NOT NULL DEFAULT 1.0,
                        metadata_json TEXT NOT NULL DEFAULT '{}',
                        updated_at REAL NOT NULL,
                        UNIQUE(src_id, rel_type, dst_id)
                    );

                    CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src_id);
                    CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst_id);

                    CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts USING fts5(
                        node_id UNINDEXED,
                        title,
                        summary,
                        aliases,
                        attributes_text
                    );

                    CREATE TABLE IF NOT EXISTS sync_state (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL,
                        updated_at REAL NOT NULL
                    );
                    """
                )
                conn.commit()
                self._initialized = True
            finally:
                conn.close()

    def _allowed_visibilities(self, scope: str) -> Tuple[str, ...]:
        if scope == "all":
            return ("public", "private", "draft")
        if scope == "owner":
            return ("public", "private")
        return ("public",)

    @staticmethod
    def _flatten_attributes_text(attrs: Dict[str, Any]) -> str:
        parts: List[str] = []

        def _walk(val: Any):
            if isinstance(val, dict):
                for k, v in val.items():
                    parts.append(str(k))
                    _walk(v)
            elif isinstance(val, list):
                for item in val:
                    _walk(item)
            elif val is not None and val is not False:
                parts.append(str(val))

        _walk(attrs)
        return " ".join(parts)

    @staticmethod
    def _row_to_node(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "node_type": row["node_type"],
            "title": row["title"],
            "summary": row["summary"],
            "aliases": json.loads(row["aliases_json"] or "[]"),
            "attributes": json.loads(row["attributes_json"] or "{}"),
            "visibility": row["visibility"],
            "maturity": row["maturity"],
            "source": row["source"],
            "confidence": row["confidence"],
            "updated_at": row["updated_at"],
        }

    def count_nodes(self, visibility: Optional[str] = None) -> int:
        self.initialize()
        with self._lock:
            conn = self._connect()
            try:
                if visibility:
                    cur = conn.execute("SELECT COUNT(*) FROM nodes WHERE visibility = ?", (visibility,))
                else:
                    cur = conn.execute("SELECT COUNT(*) FROM nodes")
                return int(cur.fetchone()[0])
            finally:
                conn.close()

    def upsert_node(
        self,
        node_id: str,
        node_type: str,
        title: str,
        summary: str = "",
        aliases: Optional[List[str]] = None,
        attributes: Optional[Dict[str, Any]] = None,
        visibility: str = "public",
        maturity: str = "",
        source: str = "manual",
        confidence: float = 1.0,
    ) -> Dict[str, Any]:
        self.initialize()
        if visibility not in VALID_VISIBILITIES:
            raise ValueError(f"Invalid visibility: {visibility}")
        if node_type not in VALID_NODE_TYPES:
            raise ValueError(f"Invalid node_type: {node_type}")

        now = time.time()
        aliases_list = [str(a).strip() for a in (aliases or []) if str(a).strip()]
        attrs_dict = attributes or {}
        aliases_json = json.dumps(aliases_list, ensure_ascii=False)
        attrs_json = json.dumps(attrs_dict, ensure_ascii=False)
        attrs_text = self._flatten_attributes_text(attrs_dict)

        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO nodes (id, node_type, title, summary, aliases_json, attributes_json, visibility, maturity, source, confidence, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        node_type = excluded.node_type,
                        title = excluded.title,
                        summary = excluded.summary,
                        aliases_json = excluded.aliases_json,
                        attributes_json = excluded.attributes_json,
                        visibility = excluded.visibility,
                        maturity = excluded.maturity,
                        source = excluded.source,
                        confidence = excluded.confidence,
                        updated_at = excluded.updated_at
                    """,
                    (
                        node_id,
                        node_type,
                        title.strip(),
                        summary.strip(),
                        aliases_json,
                        attrs_json,
                        visibility,
                        maturity.strip(),
                        source.strip(),
                        float(confidence),
                        now,
                    ),
                )
                conn.execute("DELETE FROM nodes_fts WHERE node_id = ?", (node_id,))
                conn.execute(
                    "INSERT INTO nodes_fts (node_id, title, summary, aliases, attributes_text) VALUES (?, ?, ?, ?, ?)",
                    (node_id, title.strip(), summary.strip(), " ".join(aliases_list), attrs_text),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM nodes WHERE id = ?", (node_id,)).fetchone()
                return self._row_to_node(row)
            finally:
                conn.close()

    def add_edge(
        self,
        src_id: str,
        rel_type: str,
        dst_id: str,
        weight: float = 1.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        self.initialize()
        now = time.time()
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        with self._lock:
            conn = self._connect()
            try:
                # Ensure both endpoints exist before inserting
                exists = conn.execute(
                    "SELECT COUNT(*) FROM nodes WHERE id IN (?, ?)",
                    (src_id, dst_id),
                ).fetchone()[0]
                if exists < 2 and src_id != dst_id:
                    return False
                conn.execute(
                    """
                    INSERT INTO edges (src_id, rel_type, dst_id, weight, metadata_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(src_id, rel_type, dst_id) DO UPDATE SET
                        weight = excluded.weight,
                        metadata_json = excluded.metadata_json,
                        updated_at = excluded.updated_at
                    """,
                    (src_id, rel_type.upper().strip(), dst_id, float(weight), meta_json, now),
                )
                conn.commit()
                return True
            finally:
                conn.close()

    def get_node(self, node_id: str, scope: str = "public") -> Optional[Dict[str, Any]]:
        self.initialize()
        allowed = self._allowed_visibilities(scope)
        placeholders = ",".join("?" for _ in allowed)
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    f"SELECT * FROM nodes WHERE id = ? AND visibility IN ({placeholders})",
                    (node_id, *allowed),
                ).fetchone()
                return self._row_to_node(row) if row else None
            finally:
                conn.close()

    def list_nodes(
        self,
        node_type: Optional[str] = None,
        scope: str = "public",
        visibility_exact: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        self.initialize()
        allowed = self._allowed_visibilities(scope)
        if visibility_exact:
            if visibility_exact not in allowed:
                return []
            vis_filter: Sequence[str] = (visibility_exact,)
        else:
            vis_filter = allowed
        placeholders = ",".join("?" for _ in vis_filter)
        params: List[Any] = list(vis_filter)
        sql = f"SELECT * FROM nodes WHERE visibility IN ({placeholders})"
        if node_type:
            sql += " AND node_type = ?"
            params.append(node_type)
        sql += " ORDER BY updated_at DESC LIMIT ?"
        params.append(int(limit))

        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(sql, params).fetchall()
                return [self._row_to_node(r) for r in rows]
            finally:
                conn.close()

    def promote_node(self, node_id: str, new_visibility: str) -> Optional[Dict[str, Any]]:
        self.initialize()
        if new_visibility not in VALID_VISIBILITIES:
            raise ValueError(f"Invalid visibility: {new_visibility}")
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "UPDATE nodes SET visibility = ?, updated_at = ? WHERE id = ?",
                    (new_visibility, now, node_id),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM nodes WHERE id = ?", (node_id,)).fetchone()
                return self._row_to_node(row) if row else None
            finally:
                conn.close()

    def get_neighbors(self, node_ids: Sequence[str], scope: str = "public", limit: int = 20) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Return visible neighbor nodes and visible edges connected to node_ids."""
        self.initialize()
        if not node_ids:
            return [], []
        allowed = self._allowed_visibilities(scope)
        vis_ph = ",".join("?" for _ in allowed)
        id_ph = ",".join("?" for _ in node_ids)
        with self._lock:
            conn = self._connect()
            try:
                edge_rows = conn.execute(
                    f"""
                    SELECT e.* FROM edges e
                    JOIN nodes ns ON ns.id = e.src_id
                    JOIN nodes nd ON nd.id = e.dst_id
                    WHERE (e.src_id IN ({id_ph}) OR e.dst_id IN ({id_ph}))
                      AND ns.visibility IN ({vis_ph})
                      AND nd.visibility IN ({vis_ph})
                    ORDER BY e.weight DESC
                    LIMIT ?
                    """,
                    (*node_ids, *node_ids, *allowed, *allowed, int(limit)),
                ).fetchall()

                neighbor_ids = set()
                edges = []
                for er in edge_rows:
                    edges.append({
                        "src_id": er["src_id"],
                        "rel_type": er["rel_type"],
                        "dst_id": er["dst_id"],
                        "weight": er["weight"],
                    })
                    if er["src_id"] not in node_ids:
                        neighbor_ids.add(er["src_id"])
                    if er["dst_id"] not in node_ids:
                        neighbor_ids.add(er["dst_id"])

                neighbors: List[Dict[str, Any]] = []
                if neighbor_ids:
                    n_ph = ",".join("?" for _ in neighbor_ids)
                    n_rows = conn.execute(
                        f"SELECT * FROM nodes WHERE id IN ({n_ph}) AND visibility IN ({vis_ph})",
                        (*neighbor_ids, *allowed),
                    ).fetchall()
                    neighbors = [self._row_to_node(r) for r in n_rows]
                return neighbors, edges
            finally:
                conn.close()

    def search_nodes(
        self,
        query: str,
        scope: str = "public",
        node_types: Optional[List[str]] = None,
        limit: int = 6,
    ) -> List[Dict[str, Any]]:
        self.initialize()
        clean = (query or "").strip()
        if not clean:
            return self.list_nodes(
                node_type=node_types[0] if node_types and len(node_types) == 1 else None,
                scope=scope,
                limit=limit,
            )

        allowed = self._allowed_visibilities(scope)
        vis_ph = ",".join("?" for _ in allowed)

        # Build safe FTS5 OR query from alphanumeric tokens
        tokens = [
            "".join(ch for ch in tok if ch.isalnum() or ch in ("_", "-"))
            for tok in clean.split()
        ]
        tokens = [t for t in tokens if len(t) >= 2]

        with self._lock:
            conn = self._connect()
            try:
                rows: List[sqlite3.Row] = []
                if tokens:
                    fts_expr = " OR ".join(f'"{t}"*' for t in tokens[:8])
                    params: List[Any] = [fts_expr, *allowed]
                    type_clause = ""
                    if node_types:
                        t_ph = ",".join("?" for _ in node_types)
                        type_clause = f" AND n.node_type IN ({t_ph})"
                        params.extend(node_types)
                    params.append(int(limit))
                    rows = conn.execute(
                        f"""
                        SELECT n.*, bm25(nodes_fts) AS rank
                        FROM nodes_fts f
                        JOIN nodes n ON n.id = f.node_id
                        WHERE nodes_fts MATCH ?
                          AND n.visibility IN ({vis_ph})
                          {type_clause}
                        ORDER BY rank ASC
                        LIMIT ?
                        """,
                        params,
                    ).fetchall()

                # Fallback LIKE search if FTS returned nothing
                if not rows:
                    like_term = f"%{clean.lower()}%"
                    params2: List[Any] = [*allowed, like_term, like_term, like_term]
                    type_clause = ""
                    if node_types:
                        t_ph = ",".join("?" for _ in node_types)
                        type_clause = f" AND node_type IN ({t_ph})"
                        params2.extend(node_types)
                    params2.append(int(limit))
                    rows = conn.execute(
                        f"""
                        SELECT * FROM nodes
                        WHERE visibility IN ({vis_ph})
                          AND (LOWER(title) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(aliases_json) LIKE ?)
                          {type_clause}
                        ORDER BY updated_at DESC
                        LIMIT ?
                        """,
                        params2,
                    ).fetchall()

                return [self._row_to_node(r) for r in rows]
            finally:
                conn.close()

    def query_knowledge(
        self,
        query: str,
        scope: str = "public",
        hops: int = 1,
        limit: int = 5,
    ) -> Dict[str, Any]:
        """
        Graph-aware knowledge retrieval returning compact grounded entities,
        typed edges, and provenance IDs for Trace Inspector & LLM tools.
        """
        primary = self.search_nodes(query, scope=scope, limit=limit)
        primary_ids = [n["id"] for n in primary]
        neighbors: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []

        if primary_ids and hops >= 1:
            neighbors, edges = self.get_neighbors(primary_ids, scope=scope, limit=16)
            if hops >= 2 and neighbors:
                hop2_ids = [n["id"] for n in neighbors[:4]]
                n2, e2 = self.get_neighbors(hop2_ids, scope=scope, limit=10)
                seen_n = set(primary_ids) | {n["id"] for n in neighbors}
                for item in n2:
                    if item["id"] not in seen_n:
                        neighbors.append(item)
                        seen_n.add(item["id"])
                seen_e = {(e["src_id"], e["rel_type"], e["dst_id"]) for e in edges}
                for ed in e2:
                    key = (ed["src_id"], ed["rel_type"], ed["dst_id"])
                    if key not in seen_e:
                        edges.append(ed)
                        seen_e.add(key)

        def _compact(n: Dict[str, Any]) -> Dict[str, Any]:
            attrs = n.get("attributes") or {}
            compact_attrs = {}
            for k in ("github_url", "live_url", "url", "role", "company", "status", "pr_state", "stars", "code", "verify_url", "degree", "cgpa", "graduation_year", "highlights", "challenges", "solutions"):
                if k in attrs and attrs[k] is not None:
                    compact_attrs[k] = attrs[k]
            return {
                "id": n["id"],
                "type": n["node_type"],
                "title": n["title"],
                "summary": n["summary"],
                "maturity": n["maturity"] or None,
                "source": n["source"],
                "attributes": compact_attrs,
            }

        return {
            "query": query,
            "scope": scope,
            "matched_nodes": [_compact(n) for n in primary],
            "related_nodes": [_compact(n) for n in neighbors[:8]],
            "edges": edges[:16],
            "retrieved_ids": [n["id"] for n in primary] + [n["id"] for n in neighbors[:4]],
        }

    def set_sync_state(self, key: str, value: str):
        self.initialize()
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO sync_state (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, value, now),
                )
                conn.commit()
            finally:
                conn.close()

    def get_sync_state(self, key: str) -> Optional[str]:
        self.initialize()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT value FROM sync_state WHERE key = ?", (key,)).fetchone()
                return row["value"] if row else None
            finally:
                conn.close()

    def stats(self) -> Dict[str, Any]:
        self.initialize()
        with self._lock:
            conn = self._connect()
            try:
                by_vis = dict(conn.execute("SELECT visibility, COUNT(*) FROM nodes GROUP BY visibility").fetchall())
                by_type = dict(conn.execute("SELECT node_type, COUNT(*) FROM nodes GROUP BY node_type").fetchall())
                edge_count = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
                return {
                    "db_path": str(self.db_path),
                    "total_nodes": sum(by_vis.values()),
                    "by_visibility": by_vis,
                    "by_type": by_type,
                    "total_edges": edge_count,
                }
            finally:
                conn.close()


from config import OKF_DB_PATH

okf_store = OKFStore(OKF_DB_PATH)
