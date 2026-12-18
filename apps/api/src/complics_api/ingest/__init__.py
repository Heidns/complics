"""Offline ingestion: fetch sources, parse into a citation tree, chunk, build the index.

Nothing here runs in the deployed API. Heavy dependencies (PyMuPDF) live in the
`ingest` dependency group and are imported lazily.
"""
