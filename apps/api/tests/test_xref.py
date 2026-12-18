from complics_api.ingest.acts import ActParse
from complics_api.ingest.models import Node
from complics_api.ingest.xref import extract_refs, extract_terms, normalise_form


def _node(text: str, node_id: str = "CA2013:s1(1)") -> Node:
    return Node(
        id=node_id,
        doc_id="CA2013",
        kind="subsection",
        label="x",
        text=text,
        section_id="CA2013:s1",
        order=0,
    )


def test_resolves_to_the_finest_existing_node(ca_parse: ActParse) -> None:
    refs = extract_refs(ca_parse.nodes, set())
    by_from = {(r.from_id, r.to_id) for r in refs}
    assert ("CA2013:s164(1)(h)", "CA2013:s152(3)") not in by_from  # s152 is not in the fixture
    assert any(r.from_id == "CA2013:s164(1)(h)" and r.to_id == "CA2013:s152" for r in refs)


def test_skips_references_to_other_acts() -> None:
    node = _node("as defined in clause (c) of section 5 of the Banking Regulation Act, 1949")
    assert extract_refs([node], set()) == []


def test_form_references() -> None:
    refs = extract_refs([_node("file it in Form DIR 12 with the Registrar")], {"DIR-12"})
    assert [(r.to_id, r.resolved) for r in refs] == [("FORM:DIR-12", True)]
    assert normalise_form("MGT-7") == "MGT-7"


def test_defined_terms(ca_parse: ActParse) -> None:
    terms = {t.term: t.node_id for t in extract_terms(ca_parse.nodes)}
    assert terms["company"] == "CA2013:s2(20)"
    assert terms["independent director"] == "CA2013:s2(47)"
