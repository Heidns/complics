"""Regex query analyser: no LLM. Finds citations, forms, schedules and the Act named."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ROMAN = r"[IVXL]+"
SECTION_RE = re.compile(
    r"\b(?:section|sec\.?|s\.)\s*(?P<num>\d{1,3}[A-Z]{0,3}(?:-[A-Z])?)(?P<tail>(?:\s*\(\w{1,5}\))*)",
    re.IGNORECASE,
)
RULE_RE = re.compile(
    r"\b(?:rule|r\.)\s*(?P<num>\d{1,2}[A-Z]?)(?P<tail>(?:\s*\(\w{1,5}\))*)", re.IGNORECASE
)
FORM_RE = re.compile(
    r"\b(?:form\s+(?:no\.?\s*)?)?(?P<form>(?:DIR|MGT|AOC|INC|PAS|SH|CHG|ADT|MR|CSR|DPT|BEN)"
    r"[-\s.]?\d{1,2}[A-Z]?(?:[-\s]KYC|-[A-Z]+)?)\b|\bLLP\s+Form\s+(?:No\.?\s*)?(?P<llp>\d{1,2})\b",
    re.IGNORECASE,
)
SCHEDULE_RE = re.compile(rf"\bSchedule\s+(?P<num>{ROMAN})\b|\b(?P<num2>{ROMAN})\s+Schedule\b")
LLP_RE = re.compile(r"\bLLP\b|limited liability partnership", re.IGNORECASE)
COMPANIES_ACT_RE = re.compile(r"Companies Act", re.IGNORECASE)


@dataclass
class Analysis:
    """What the question names. `doc_filter` is set only when one document is named."""

    citations: list[str] = field(default_factory=list[str])
    forms: list[str] = field(default_factory=list[str])
    doc_filter: str | None = None


def _tail(tail: str | None) -> str:
    return "".join(f"({p})" for p in re.findall(r"\((\w{1,5})\)", tail or ""))


def normalise_form(raw: str) -> str:
    form = re.sub(r"[\s.]+", "-", raw.strip().upper())
    form = re.sub(r"^([A-Z]+)(\d)", r"\1-\2", form)
    return form.replace("--", "-")


def analyse(question: str) -> Analysis:
    a = Analysis()
    names_llp = bool(LLP_RE.search(question))
    names_ca = bool(COMPANIES_ACT_RE.search(question))
    if names_llp and not names_ca:
        a.doc_filter = "LLP2008"
    elif names_ca and not names_llp:
        a.doc_filter = "CA2013"
    act = "LLP2008" if a.doc_filter == "LLP2008" else "CA2013"

    for m in SECTION_RE.finditer(question):
        a.citations.append(f"{act}:s{m.group('num').upper()}{_tail(m.group('tail'))}")
    for m in RULE_RE.finditer(question):
        # The Directors' Rules are the only Rules in the corpus.
        a.citations.append(f"DIR-R2014:r{m.group('num').upper()}{_tail(m.group('tail'))}")
    for m in SCHEDULE_RE.finditer(question):
        num = m.group("num") or m.group("num2")
        a.citations.append(f"CA2013:sch{num}")
    for m in FORM_RE.finditer(question):
        if m.group("llp"):
            a.forms.append(f"LLP-{int(m.group('llp'))}")
        elif m.group("form"):
            a.forms.append(normalise_form(m.group("form")))
    a.citations = list(dict.fromkeys(a.citations))
    a.forms = list(dict.fromkeys(a.forms))
    return a
