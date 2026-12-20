# DiaPrevent Research & Academic Documentation (`docs/research/`)

This directory houses the consolidated academic manuscript, publication figures, and reproducibility instructions for **DiaPrevent**, grounded strictly in the completed Phase 1–3 research pipeline and Phase 4–5 safeguarded system boundaries.

---

## Contents

| Document / Path | Purpose | Status |
|---|---|---|
| [diaprevent_research_paper.md](diaprevent_research_paper.md) | Complete academic research paper (*Abstract, Related Work, Dataset, Dual-Control Methodology, Setup, Confirmatory Statistics, Calibration, SHAP Explainability, Limitations, Ethics & References*) | Final |
| [diaprevent_research_paper.pdf](diaprevent_research_paper.pdf) | 27-page typeset PDF manuscript export (Pandoc HTML5 + MathML -> Playwright Chromium) | Final |
| [diaprevent_research_paper.docx](diaprevent_research_paper.docx) | Editable Word DOCX manuscript export (`12` embedded figures + OMML equations via Pandoc) | Final |
| [reproducibility_and_methodology_guide.md](reproducibility_and_methodology_guide.md) | Step-by-step reproduction commands, software environment (`Python 3.11.15`), locked SHA-256 checksums, and research-to-application boundary summary | Final |
| [figures/](figures/) | `12` high-DPI (`300 dpi`) publication figures (workflow schematic, dataset prevalence overview, Phase 3 statistical, calibration, and SHAP plots) | Tracked |

---

## Supporting Audit & Experimental Reports (`reports/`)

| Report | Coverage |
|---|---|
| [phase5_12_research_evidence_ledger.md](../../reports/phase5_12_research_evidence_ledger.md) | Claim-by-claim numeric traceability ledger anchoring every figure, table, and p-value in the manuscript |
| [phase5_12_reference_verification.md](../../reports/phase5_12_reference_verification.md) | Verification log of all `16` external bibliographic citations, DOIs, and official URLs |
| [phase5_12_figure_table_inventory.md](../../reports/phase5_12_figure_table_inventory.md) | SHA-256 & source audit of all `12` manuscript figures and `11` tables |
| [phase3_final_experimental_report.md](../../reports/phase3_final_experimental_report.md) | Detailed technical Phase 3 synthesis across `57` training runs, statistical comparisons, calibration & SHAP |
| [phase3_modeling_protocol.md](../../reports/phase3_modeling_protocol.md) | Locked pre-registered modeling protocol, threshold rules, and multiplicity families |
| [phase2_research_protocol.md](../../reports/phase2_research_protocol.md) | Locked Dual-Control group-aware splitting protocol and feature-group schema |
| [dataset_profile.md](../../reports/dataset_profile.md) | Verified UCI ID `891` metadata, 21-feature dictionary, and Phase 1 EDA profile |

---

## Mandatory Scope & Ethical Notice

- **Dataset & Population:** UCI CDC Diabetes Health Indicators (ID `891`, DOI `10.24432/C53919`, CDC BRFSS 2014 U.S. adults `18+`).
- **Target Semantics:** `Diabetes_binary = 1` combines **prediabetes and diabetes**; it does **not** separate Type 1, Type 2, or gestational diabetes.
- **Non-Diagnostic & Cross-Sectional Scope:** Models classify concurrent self-reported status only. They do **not** predict future diabetes onset, establish biological causation, replace laboratory testing (`HbA1c` / fasting plasma glucose), or apply to pediatric/adolescent populations (`< 18`).
