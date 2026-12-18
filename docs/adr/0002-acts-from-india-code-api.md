# ADR 0002: Acts come from the India Code API, not from PDFs

- Status: accepted
- Date: 2026-12-18

## Context

The plan was to check whether India Code's section-wise HTML is clean enough to skip
PDF parsing for the Acts. India Code has moved to indiacode.gov.in (DSpace 7). Its REST
API returns every section of an Act as one record with:

- the section number and heading,
- the body as HTML, one paragraph per `<br/>`, with indentation spans that mirror the
  nesting (sub-section, clause, sub-clause),
- the amendment footnotes ("Ins. by Act 1 of 2018, s. 51 (w.e.f. 9-2-2018)").

The same item carries the text of the official PDF, which starts with
"[As on the 1st September, 2026]" and holds the Arrangement of Sections (chapters) and
the Schedules.

## Decision

- Section text comes from the API (`dc.identifier.section_page_note`), parsed by the
  generic tree builder.
- Chapters, the "as on" date and the Schedules come from the official text file.
- Both are fetched by `python -m complics_api.ingest fetch`, hashed into
  `data/manifest.yaml`, and re-checked monthly by `.github/workflows/source-check.yml`.

## Consequences

- No PDF parsing for the Acts, and amendments are already applied in the source.
- Schedules have no section-style numbering in the text file. They are chunked by
  heading and flagged as fallback chunks in the parse report.
- India Code is now a dependency of `ingest fetch`. If the API changes, the monthly job
  fails loudly instead of quietly serving stale text.
- Rules are not available in consolidated form on India Code (only the original
  notification and each amendment), so Rules need a separate decision.
