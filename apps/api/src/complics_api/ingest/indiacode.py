"""Client for the India Code (indiacode.gov.in) DSpace 7 REST API.

India Code publishes every section of a central Act as its own item, with the
section body as HTML in `dc.identifier.section_page_note` and amendment footnotes
in `dc.identifier.section_footnote`.
"""

from __future__ import annotations

import json
import time
from typing import Any, cast
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://indiacode.gov.in/server/api"
USER_AGENT = "complics-ingest/0.1 (+https://github.com/Heidns/complics)"
PAGE_SIZE = 100


def _get_json(url: str, retries: int = 4) -> dict[str, Any]:
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})  # noqa: S310
            with urlopen(req, timeout=60) as resp:  # noqa: S310 (fixed https host)
                return cast(dict[str, Any], json.load(resp))
        except OSError:
            if attempt == retries:
                raise
            time.sleep(delay)
            delay *= 2
    raise AssertionError("unreachable")


def fetch_collection(act_id: str, collection: str) -> list[dict[str, Any]]:
    """Return every item of one collection (SECTION, SCHEDULE, ...) for an Act, in order."""
    items: list[dict[str, Any]] = []
    page = 0
    while True:
        query = urlencode(
            {
                "sort": "dc.identifier.order_number,ASC",
                "page": page,
                "size": PAGE_SIZE,
                "f.identifier_collection": f"{collection},equals",
                "f.act_id": f"{act_id},equals",
            }
        )
        data = _get_json(f"{API}/discover/search/objects?{query}")
        result = data["_embedded"]["searchResult"]
        for obj in result["_embedded"]["objects"]:
            item = obj["_embedded"]["indexableObject"]
            items.append({"uuid": item["uuid"], "metadata": flatten(item["metadata"])})
        page += 1
        if page >= result["page"]["totalPages"]:
            return items


def search_rules(act_id: str, query: str) -> list[dict[str, str]]:
    """Rule notifications under an Act whose metadata matches `query`, oldest first."""
    params = urlencode(
        {
            "query": query,
            "f.identifier_collection": "RULE,equals",
            "f.act_id": f"{act_id},equals",
            "size": 100,
        }
    )
    data = _get_json(f"{API}/discover/search/objects?{params}")
    out: list[dict[str, str]] = []
    for obj in data["_embedded"]["searchResult"]["_embedded"]["objects"]:
        item = obj["_embedded"]["indexableObject"]
        meta = flatten(item["metadata"])
        out.append(
            {
                "uuid": item["uuid"],
                "title": " ".join(meta.get("dc.title", "").split()),
                "date": meta.get("dc.date.issued", ""),
            }
        )
    return sorted(out, key=lambda r: (r["date"], r["title"]))


def fetch_item(uuid: str) -> dict[str, Any]:
    item = _get_json(f"{API}/core/items/{uuid}")
    return {"uuid": item["uuid"], "metadata": flatten(item["metadata"])}


def fetch_act_text(item_uuid: str) -> tuple[str, str]:
    """Return (file name, text) of the English full-text bitstream for an Act.

    India Code keeps the English PDF as `A<year>-<no>.pdf` and its extracted text as
    `A<year>-<no>.pdf.txt` (Hindi files start with `H`, and a lower-case `a...` copy is older).
    """
    data = _get_json(f"{API}/core/items/{item_uuid}/bundles?size=50&embed=bitstreams")
    by_name: dict[str, str] = {}
    for bundle in data["_embedded"]["bundles"]:
        for stream in bundle["_embedded"]["bitstreams"]["_embedded"]["bitstreams"]:
            by_name[stream["name"]] = stream["uuid"]
    pdfs = sorted(n for n in by_name if n.startswith("A") and n.endswith(".pdf"))
    if len(pdfs) != 1:
        msg = f"{item_uuid}: expected one English PDF, found {pdfs}"
        raise ValueError(msg)
    name = pdfs[0] + ".txt"
    req = Request(  # noqa: S310
        f"{API}/core/bitstreams/{by_name[name]}/content", headers={"User-Agent": USER_AGENT}
    )
    with urlopen(req, timeout=120) as resp:  # noqa: S310 (fixed https host)
        return name, cast(bytes, resp.read()).decode("utf-8")


def flatten(metadata: dict[str, list[dict[str, Any]]]) -> dict[str, str]:
    """DSpace metadata maps a key to a list of values; every key we use has one value."""
    return {key: str(values[0]["value"]) for key, values in metadata.items() if values}
