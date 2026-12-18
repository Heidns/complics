from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from complics_api.ingest.acts import ActParse, parse_act
from complics_api.ingest.manifest import SourceDoc
from complics_api.ingest.models import Node
from complics_api.ingest.profiles import Profile

FIXTURES = Path(__file__).parent / "fixtures"


def _doc(doc_id: str, short: str) -> SourceDoc:
    return SourceDoc(
        doc_id=doc_id,
        title=short,
        short_title=short,
        kind="act",
        source="indiacode",
        url="https://indiacode.gov.in/",
    )


@pytest.fixture(scope="session")
def sample() -> dict[str, Any]:
    return json.loads((FIXTURES / "indiacode_sample.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def ca_parse(sample: dict[str, Any]) -> ActParse:
    text = (FIXTURES / "ca2013_act_excerpt.txt").read_text(encoding="utf-8")
    profile = Profile(doc_id="CA2013", format="indiacode_html")
    return parse_act(_doc("CA2013", "Companies Act, 2013"), profile, sample["CA2013"], text)


@pytest.fixture(scope="session")
def llp_parse(sample: dict[str, Any]) -> ActParse:
    profile = Profile(doc_id="LLP2008", format="indiacode_html")
    return parse_act(_doc("LLP2008", "LLP Act, 2008"), profile, sample["LLP2008"], "")


@pytest.fixture(scope="session")
def ca_nodes(ca_parse: ActParse) -> dict[str, Node]:
    return {n.id: n for n in ca_parse.nodes}
