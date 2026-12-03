# Dataset Source & Clinical Triage Mapping Documentation

## 1. Overview & Active Dataset

* **Primary Active Dataset**: [`data/symptoms.csv`](symptoms.csv) (48 samples, 16 clinical symptoms)
* **Quarantined Dataset**: [`data/quarantine/symptoms_v2_INVALID_LEAKAGE.csv`](quarantine/symptoms_v2_INVALID_LEAKAGE.csv) (Target leakage detected during scientific audit; quarantined and excluded from training)
* **Future Clinician Labelling Template**: [`data/LABELLING_TEMPLATE.csv`](LABELLING_TEMPLATE.csv)
* **Dataset Type**: Educational & Academic Prototype Dataset (Project PRJ_281)
* **Target Label**: `triage_priority` (4 categories: `Low Priority`, `Moderate Priority`, `High Priority`, `Urgent Attention`)

---

## 2. Scientific Audit: Target Leakage Finding & Quarantine

In a candidate multi-feature revision (`symptoms_v2.csv`), features representing patient demographic age group, duration, and self-reported severity were backfilled deterministically from `triage_priority`. 

### Audit Finding
- Specifically, `severity` mapped 1:1 to the priority tiers (`severe` $\rightarrow$ Urgent Attention, `moderate` $\rightarrow$ Moderate Priority, `mild` $\rightarrow$ Low Priority).
- A simple classifier trained on those 3 columns alone achieved **98.8% CV accuracy** without ever inspecting patient symptoms.
- This constitutes classic target / label leakage and is scientifically invalid.

### Corrective Measures Implemented
1. `symptoms_v2.csv` has been permanently quarantined in [`data/quarantine/`](quarantine/).
2. Production model training is strictly bound to [`data/symptoms.csv`](symptoms.csv), consisting exclusively of the 16 primary clinical symptoms.
3. An automated **Target Leakage Audit** is enforced in `ml/train_model.py`: execution fails immediately if any single feature or non-symptom subset predicts the label with CV accuracy $> 90\%$.
4. The patient kiosk UI retains touch-screen inputs for Age Group, Duration, and Severity **strictly as optional clinical context for doctor/EHR consultation notes**; they are excluded from the model feature vector.
5. Future multi-feature expansion must come exclusively from independent licensed clinician evaluations via [`data/LABELLING_TEMPLATE.csv`](LABELLING_TEMPLATE.csv).

---

## 3. Core Clinical Symptom Features (16 Binary Indicators)

Each symptom is encoded as a binary variable (0 = Absent, 1 = Present) extracted via multilingual NLP keyword matching:

| # | Feature Name | Description | Clinical Context |
|---|---|---|---|
| 1 | `fever` | Mild to moderate pyrexia (<102°F) | General infection, viral response |
| 2 | `high_fever` | Acute pyrexia (>=102°F / 38.9°C) | Severe systemic infection |
| 3 | `cough` | Productive or non-productive cough | Respiratory tract irritation |
| 4 | `cold` | Coryza, nasal congestion, sneezing | Upper respiratory tract viral infection |
| 5 | `headache` | Cephalea or migraine episodes | Tension, vascular, or systemic symptom |
| 6 | `body_pain` | Generalized myalgia / arthralgia | Febrile illness, physical exhaustion |
| 7 | `fatigue` | Malaise, lethargy, muscle weakness | Chronic disease or acute infection response |
| 8 | `sore_throat` | Pharyngeal irritation / dysphagia | Pharyngitis, tonsillitis |
| 9 | `vomiting` | Emesis or acute nausea | Gastroenteritis, food poisoning |
| 10 | `diarrhea` | Frequent loose/watery stools | Gastrointestinal infection, dehydration risk |
| 11 | `abdominal_pain`| Epigastric / lower abdominal cramps | Gastric upset, acute abdomen risk |
| 12 | `dizziness` | Lightheadedness, vertigo | Hypotension, dehydration, inner ear |
| 13 | `chest_pain` | Retrosternal pain / angina (*Red Flag*) | Suspected acute coronary syndrome / cardiac |
| 14 | `breathing_difficulty` | Dyspnea, tachypnea (*Red Flag*) | Respiratory failure, asthma, pneumonia |
| 15 | `loss_of_consciousness` | Syncope, blackout (*Red Flag*) | Neurological crisis, traumatic shock |
| 16 | `severe_bleeding` | Hemorrhage (*Red Flag*) | Trauma, internal/external vascular rupture |

---

## 4. Triage Priority Tiers

1. **`Low Priority`**:
   - Mild cold, mild cough, slight headache, localized mild body aches.
   - Non-urgent outpatient consultations; standard queue.
2. **`Moderate Priority`**:
   - Mild fever with cough/headache, moderate gastroenteritis (vomiting, diarrhea).
   - Same-shift primary care assessment to avoid complication.
3. **`High Priority`**:
   - High fever combined with multi-system involvement, severe abdominal distress.
   - Expedited queue position for priority medical review.
4. **`Urgent Attention`**:
   - Critical emergency indicators (chest pain, breathing difficulty, loss of consciousness, severe hemorrhage).
   - Immediate physician notification and expedited emergency triage.

---

## 5. Clinical Safety Override Architecture & Deterministic Verification

In parallel with machine learning models (Logistic Regression, Random Forest, Gradient Boosting), the triage engine (`ml/predict.py`) enforces a deterministic **Clinical Safety Override**:
- If `chest_pain`, `breathing_difficulty`, `loss_of_consciousness`, or `severe_bleeding` are present:
  - System triage output is forced to **`Urgent Attention`** with `confidence >= 0.92` and `is_emergency = True`.
  - Machine learning probabilities are logged for telemetry but overridden for patient safety.
- **Independent Rule Verification**:
  - Evaluated separately on all 15 non-empty combinations of the 4 red-flag symptoms $\times$ 4 mock baseline model outputs = **60 test scenarios**.
  - **100.0% safety trigger rate** (60/60 scenarios triggered Urgent Attention).
  - Reported strictly as a deterministic rule test, separate from ML model accuracy.

---

## 6. Academic Prototype Limitations

* **Sample Size**: 48 prototype records.
* **Clinical Boundary**: Designed as an educational proof-of-concept for telemedicine kiosks in rural India.
* **Not Clinically Validated**: This system does NOT make formal diagnoses or autonomously prescribe medication. It serves strictly as a decision-support and queue-prioritization aid for attending physicians.
