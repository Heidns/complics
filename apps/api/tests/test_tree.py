from complics_api.ingest.acts import ActParse, html_to_paras
from complics_api.ingest.models import Node
from complics_api.ingest.tree import Para, build


def test_section_164_structure(ca_nodes: dict[str, Node]) -> None:
    # (i) after (h) is the ninth clause, not a sub-clause.
    assert ca_nodes["CA2013:s164(1)(i)"].kind == "clause"
    assert ca_nodes["CA2013:s164(2)(a)"].kind == "clause"
    assert ca_nodes["CA2013:s164(1):proviso1"].kind == "proviso"
    assert ca_nodes["CA2013:s164(2)(a)"].label == "Companies Act, 2013, Section 164(2)(a)"


def test_list_continues_after_proviso(ca_nodes: dict[str, Node]) -> None:
    # s.141(3)(d): (i), then a proviso, then (ii) and (iii) of the same list.
    for sub in ("i", "ii", "iii"):
        assert ca_nodes[f"CA2013:s141(3)(d)({sub})"].kind == "subclause"
    assert ca_nodes["CA2013:s141(3)(e)"].kind == "clause"


def test_double_marker_paragraph(ca_nodes: dict[str, Node]) -> None:
    # "(4) (i) A company registered under this section ..." in s.8.
    assert ca_nodes["CA2013:s8(4)(i)"].text.startswith("A company")
    assert "CA2013:s8(4)(ii)" in ca_nodes


def test_uppercase_roman_items(ca_nodes: dict[str, Node]) -> None:
    assert ca_nodes["CA2013:s132(4)(c)(A)(I)"].kind == "item"
    assert "CA2013:s132(4)(c)(B)" in ca_nodes


def test_definitions_numbered_and_chaptered(ca_nodes: dict[str, Node]) -> None:
    assert ca_nodes["CA2013:s2(20)"].text.startswith('(20) "company"')
    assert ca_nodes["CA2013:s164"].chapter == "XI"
    assert (
        "Chapter XI: Appointment and Qualifications of Directors"
        in ca_nodes["CA2013:s164"].breadcrumb
    )


def test_known_source_quirks_are_reported(ca_parse: ActParse) -> None:
    assert ca_parse.gaps["CA2013:s236"] == ["s: (5) -> (7)"]
    assert "CA2013:s236(5)#2" in {n.id for n in ca_parse.nodes}


def test_unindented_continuation_closes_the_list(llp_parse: ActParse) -> None:
    nodes = {n.id: n for n in llp_parse.nodes}
    assert nodes["LLP2008:s2(1)(d)"].text.endswith("but does not include--")
    assert nodes["LLP2008:s2(1)(e)"].kind == "clause"


def test_wrapped_reference_is_not_a_subsection() -> None:
    indent = '<span style="margin-left: 15px;"></span>'
    body = (
        f"{indent}(3) If any default is made in complying with sub-section (1) or sub-section<br/>"
        f"{indent}(2), the company shall be liable to a penalty.<br/>"
        f"{indent}(4) The provisions of this section shall not apply."
    )
    paras = html_to_paras(body)
    assert len(paras) == 2
    result = build(paras)
    assert [c.cite for c in result.root.children] == ["(3)", "(4)"]


def test_build_flags_a_numbering_gap() -> None:
    result = build([Para("(1) One.", 1), Para("(3) Three.", 1)])
    assert result.gaps == ["s: (1) -> (3)"]
