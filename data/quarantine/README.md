# Quarantined Datasets

## `symptoms_v2_INVALID_LEAKAGE.csv`

**Status**: **INVALID - QUARANTINED (DO NOT USE)**  
**Reason**: **Target / Label Leakage**

### Audit Finding
In the candidate v2 schema, `severity` (mild/moderate/severe), `symptom_duration`, and `age_group` were backfilled from the target column `triage_priority`. Specifically:
- `severity` mapped directly to triage priority categories (e.g. `severity_severe` predicting `Urgent Attention`, `severity_moderate` predicting `Moderate Priority`).
- A classifier using ONLY those three non-symptom columns achieved 98.8% cross-validation accuracy without inspecting patient symptoms at all.

### Rectification
1. This file has been removed from the active data pipeline and permanently quarantined.
2. The production model training strictly uses [`data/symptoms.csv`](../symptoms.csv) containing only the 16 primary clinical symptoms.
3. Training includes an automated **Leakage Check** that asserts that no single feature or small proxy subset predicts the label above 90% CV accuracy.
4. Future multi-feature expansion must come exclusively from genuine independent clinician annotations using [`data/LABELLING_TEMPLATE.csv`](../LABELLING_TEMPLATE.csv).
