"""FastAPI application entry point."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from complics_api import __version__

app = FastAPI(title="CompliCS API", version=__version__)


class Health(BaseModel):
    status: Literal["ok"]
    version: str


@app.get("/health")
def health() -> Health:
    """Liveness check. Does not touch the index or any provider."""
    return Health(status="ok", version=__version__)
