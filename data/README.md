# data/

| Path | What | In git |
| --- | --- | --- |
| `manifest.yaml` | Source of each document: URL, India Code IDs, retrieval date, SHA-256, "as on" date | yes |
| `profiles/<doc>.yaml` | Parser profile: format, chunk size, numbering gaps checked by a person (with reasons) | yes |
| `forms.yaml` | Hand-written forms registry; every field cites a source | yes |
| `parsed/<doc>.nodes.jsonl` | The citation tree: one node per section, sub-section, clause, proviso, Explanation, schedule | yes |
| `parsed/<doc>.chunks.jsonl` | Retrieval chunks with breadcrumb headings | yes |
| `parsed/<doc>.refs.jsonl` | Cross-references ("sub-section (3) of section 152", "Form DIR-12") | yes |
| `parsed/<doc>.terms.jsonl` | Defined terms from section 2 | yes |
| `parse_baseline.json` | Parse report: counts, gaps, warnings, fallback share, exit checks | yes |
| `raw/` | Downloaded sources | no (`make ingest` re-creates) |
| `build/index.sqlite` | Search index built from `parsed/` | no (`make index` re-creates) |

Citation IDs look like `CA2013:s164(2)(a)`, `CA2013:s149(1):proviso1`,
`CA2013:s2(6):expl1`, `LLP2008:s35(1)`, `CA2013:schVII`.

Rules use `r` for rule: `DIR-R2014:r14(2)`, `DIR-R2014:r2(1)(d):proviso1`.

## Directors' Rules 2014 (`DIR-R2014`)

There is no official consolidated text of these Rules online. This one is parsed from the
owner's v1 PDF, an OCR scan of the original bilingual Gazette notification (G.S.R. 259(E),
31 March 2014). Only the English pages (32-40) are parsed; the Hindi pages and the forms
are skipped. Every node's breadcrumb says "as notified 31 Mar 2014; later amendments not
applied", and `manifest.yaml` lists the amendment notifications that are not applied
(`amendments_not_applied`). OCR corrections are in `profiles/DIR-R2014.yaml`, each with
its reason.

The PDF lives outside the repo (`local_path` in the manifest). Where it is missing, as in
CI, `ingest parse` keeps the committed output for this document unchanged.
