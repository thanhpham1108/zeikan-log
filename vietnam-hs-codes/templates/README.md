# Vietnam HS Codes · internal reference 1.0.0

**Local research copy. Do not upload this directory.** The separate [catalogue candidate](huggingface_release/README.md) contains metadata only. Nothing has been published or approved for release.

## Purpose and limits

Vietnamese and English reference data for hierarchical browsing, exact and prefix lookup, multilingual retrieval, version comparison and future evidence linking. A short terminal label such as “Other” needs a parent. This build retains the terminal and the complete route to it. It supports research on administrative declarations, not model training labels, tariff rates, legal classification, automatic document requirements or official advice. No government endorsement. Same HS6 does not establish equivalence of national subdivisions.

## Edition and authority

[Ministry of Finance Circular 31/2022/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm), issued 8 June 2022, Annex I, HS 2022 and AHTN 2022. Application starts 30 December 2022 after the [suspension](https://mof.gov.vn/phap-luat-tai-chinh/van-ban-moi/mofucm260556). Open end means no verified end at the 20 December 2026 research cutoff. Recheck current law on the transaction date. See [edition evidence](research/nomenclature_reference.md), [inventory](research/source_inventory.xlsx) and [file hashes](metadata/source_manifest.json).

## Configurations and construction

One reference split per configuration. No arbitrary ML splits. Parquet is canonical. CSV and JSONL are UTF-8 equivalents.

| Configuration | Rows | Unit of observation |
|---|---:|---|
| hs_codes | 11,414 | VN + nomenclature version + eight digits |
| hierarchy | 16,877 | One published structural or commodity row, including leaves |
| notes | 140 | Block locator or interpretation rule, no note text |
| sources | 39 | Original file, including two controls |

Read 18 Gazette DOC main stories as ordered bilingual cells. The raw segments remain in data/interim. Join four broken cell boundaries, merge continued headings, normalize NFC and whitespace and move structural dashes into their own depth. Reconstruct by section, chapter, subchapter, indentation and source order. A group without a code gets a parent-scoped ordinal. Preserve all source qualifiers. Context strings and search text are deterministic derivatives. English comes from the parallel column of the same legal annex, marked OFFICIAL for provenance. No machine translation, no independent certification of each term.

21 sections, 97 chapter positions (77 reserved), 33 subchapters, 2,273 uncoded groups, 1,228 distinct headings and 5,612 HS6 prefixes. Printed 4/6-digit rows number 1,059 and 1,980 respectively. PRINTED refers to a standalone row. TERMINAL_SCOPE, HEADING_SCOPE and UNCODED_SCOPE point to an existing leaf, heading or uncoded group with the same descendant set. No invented labels. For 480429 read both child rows.

Example VN:VN-TT31-2022:01012100 retains 0101.21.00, “Loại thuần chủng để nhân giống” and “Pure-bred breeding animals”. The five-node route includes horses. Source GAZ-41004 segment 36, GAZ-41003 PDF page 4. Never treat a bare terminal as the whole definition.

## Quality, gaps and bias

The main code set equals the 11,414 national codes independently indexed from Gazette PDF and both 2026 controls. All leaves have both official descriptions, derived paths and DOC/PDF locators. All 16,856 non-root links resolve. See [quality](reports/quality_report.md), [coverage](reports/coverage_report.xlsx), [retrieval](reports/retrieval_readiness.md). The administrative subtotal 4,084 remains unexplained. One Vietnamese unit is absent for 53012100, with English kg retained separately. Notes have no independently verified completeness denominator. Government terminology and repeated ancestors can bias lexical search toward generic matches. No external product relevance labels or semantic model. Hòn Gai checks share lineage. They cannot independently certify the source.

## Local search experiment 1.1

[Retrieval diagnostics](reports/retrieval_readiness.md) compare whole-path BM25 with scoring within the hierarchy. Four pairs of Vietnamese probes retain their original spelling, phrasing, missing details and null relevance labels. Use the result list to inspect source pages. Neither the original names nor the stored paths are edited. Short names or contradictory attributes can cause mismatches. Self-retrieval measures how often the source row is recovered, not classification of new products.

Use `python scripts/retrieval.py --language en 0101.21.00` for a bilingual lookup or `python scripts/retrieval.py --prefix 0101 "other"` for a scoped search. Add `--baseline` to an unscoped text search to repeat the original ranking. Running without a query rebuilds the internal diagnostics. No client records or external model services are used.

## Rights, attribution and version policy

Only local research use is planned. Zero commodity rows cleared for republication. Do not redistribute third-party files, text, translations or derivative paths without clearance. There is no software or dataset licence grant. See [rights assessment](research/redistribution_assessment.md). Cite “Vietnam HS Codes, local reference 1.0.0, VN-TT31-2022” with Circular 31 and the exact Gazette volume and page. Include Circular 72 for the effective date. The [changelog](CHANGELOG.md) and [versions](metadata/version_manifest.json) distinguish code, source, language and release versions. Check legislation separately at each update. Rebuild in a new directory and keep prior snapshots immutable. No scheduled tasks.
