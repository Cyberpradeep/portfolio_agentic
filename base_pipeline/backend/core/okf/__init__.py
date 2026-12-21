"""
Ontology-grounded Knowledge Framework (OKF) package.
Provides a lightweight SQLite + FTS5 typed knowledge graph with strict visibility scopes.
"""

from core.okf.store import OKFStore, okf_store

__all__ = ["OKFStore", "okf_store"]
