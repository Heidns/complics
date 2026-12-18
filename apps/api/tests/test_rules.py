"""Rules parser: line cleaning, paragraph joining and rule headings on OCR text."""

from complics_api.ingest.rules import RULE_HEAD_RE, is_noise, next_rule_ok, to_paragraphs


def test_noise_filter_keeps_text_and_markers() -> None:
    assert is_noise("THE GAZETTE OF INDIA: EXTRAORDINARY")
    assert is_noise("^ t ^ ^ y K T f ^ T d TJ^SWI^l")
    assert is_noise("33")
    assert not is_noise("(b)")
    assert not is_noise("(e) date of birth:")


def test_paragraphs_join_wrapped_lines() -> None:
    lines = [
        "14 Disqualification of directors under sub-section (2) of section 164.-",
        "(1) Every director shall inform to the company concerned about his",
        "disqualification in Form DIR-8 before he is appointed or re-appointed.",
        "Provided that this is an example proviso.",
    ]
    paras = to_paragraphs(lines)
    assert len(paras) == 3
    assert paras[1].endswith("re-appointed.")


def test_rule_heading_with_and_without_dot() -> None:
    m = RULE_HEAD_RE.match("10. Allotment of DIN.- (1) On the submission of the Form DIR-3")
    assert m and m.group("num") == "10" and m.group("title") == "Allotment of DIN"
    m = RULE_HEAD_RE.match(
        "14 Disqualification of directors under sub-section (2) of section 164.-"
    )
    assert m and m.group("num") == "14"


def test_rule_numbers_only_go_up() -> None:
    assert next_rule_ok("10", "11")
    assert next_rule_ok("10", "12")
    assert not next_rule_ok("17", "3")
