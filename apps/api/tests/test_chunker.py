from complics_api.ingest.acts import ActParse
from complics_api.ingest.chunker import chunk_nodes, schedule_paragraphs

MAX = 1200


def test_every_node_is_in_a_chunk(ca_parse: ActParse) -> None:
    chunks = chunk_nodes(ca_parse.nodes, MAX)
    covered = {nid for c in chunks for nid in c.node_ids}
    for node in ca_parse.nodes:
        if node.kind in {"chapter"} or node.omitted:
            continue
        assert node.id in covered, node.id


def test_parts_repeat_the_lead_in(ca_parse: ActParse) -> None:
    chunks = [c for c in chunk_nodes(ca_parse.nodes, MAX) if c.section_id == "CA2013:s164"]
    assert len(chunks) > 1
    with_clause_i = next(c for c in chunks if "CA2013:s164(1)(i)" in c.node_ids)
    assert with_clause_i.text.startswith("(1) A person shall not be eligible")
    assert all(
        c.heading.endswith("Section 164: Disqualifications for appointment of director.")
        for c in chunks
    )


def test_chunks_stay_near_the_limit(ca_parse: ActParse) -> None:
    # Lead-ins are repeated, so a part can pass the limit, but not by much; a longer
    # chunk must be a single paragraph that cannot be split.
    for chunk in chunk_nodes(ca_parse.nodes, MAX):
        if len(chunk.text) > 2 * MAX:
            assert len(chunk.node_ids) <= 2, (chunk.id, len(chunk.text))


def test_schedule_lines_are_unwrapped() -> None:
    text = "(1) uphold ethical standards of integrity\nand probity;\n(2) act objectively;"
    assert schedule_paragraphs(text) == [
        "(1) uphold ethical standards of integrity and probity;",
        "(2) act objectively;",
    ]
