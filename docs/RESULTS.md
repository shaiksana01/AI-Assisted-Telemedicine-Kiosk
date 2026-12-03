# Machine Learning Triage Comparative Evaluation & System-Level Results

**Project**: AI-Assisted Telemedicine Kiosk (Project PRJ_281)  
**Dataset**: [`data/symptoms.csv`](../data/symptoms.csv) (48 samples, 16 core clinical symptoms)  
**Evaluation Standard**: Unbiased Nested Repeated Stratified 5-Fold Cross-Validation (50 outer folds, 3-fold inner GridSearchCV)  
**Evaluated Algorithms**: Logistic Regression, Random Forest Classifier, Gradient Boosting Classifier  
**Artifact Source**: `models/model_metrics.json`  
**Generated Date**: October 2026  

---

> [!CAUTION]
> ### Critical Clinical Disclaimer & Prototype Limitations
> The triage models evaluated here use an **academic prototype dataset of 48 symptom instances** across 16 binary clinical features.
> - **Educational Decision-Support**: This system is designed as an assistive queue-prioritization decision aid for rural telemedicine kiosks. It does **not** make autonomous diagnostic or prescription decisions.
> - **Must Not Be Generalised**: Because of the small prototype cohort ($N=48$), performance numbers **must not be generalised** to real-world healthcare settings without formal multicenter clinical trials and Institutional Review Board (IRB) clearance.
> - **Safety Safeguard**: The kiosk combines statistical classification with a deterministic clinical red-flag override layer to guarantee emergency presentations are routed immediately to Urgent Attention.

---

## 1. Scientific Integrity Audit & Target Leakage Prevention

During testing of a candidate multi-feature schema (`symptoms_v2.csv`), an automated target leakage audit revealed that candidate non-symptom columns (`severity`, `duration`, `age_group`) had been back-filled from the target column `triage_priority` (`severity` mapped 1:1 to priority categories, achieving 98.8% CV accuracy without symptom inputs). 

**Corrective Actions Enforced**:
1. Candidate `symptoms_v2.csv` was permanently **quarantined** to `data/quarantine/symptoms_v2_INVALID_LEAKAGE.csv`.
2. All production model training and reporting was **strictly reverted to the authentic v1 dataset** ([`data/symptoms.csv`](../data/symptoms.csv), 16 clinical symptoms).
3. Form inputs for age, duration, and severity in the UI are retained **strictly as optional clinical context for doctor/EHR consultation notes**; they are **never** passed into the model feature vector.
4. An automated **Target Leakage Check** is enforced in `ml/train_model.py`: training automatically aborts if any single feature or non-symptom subset predicts the label with CV accuracy $> 90\%$.

---

## 2. Deterministic Red-Flag Safety Override Verification (Rule Test)

To ensure clinical emergency safety is evaluated independently of statistical model accuracy, the red-flag safety override was tested separately across all four red-flag symptoms (`chest_pain`, `breathing_difficulty`, `loss_of_consciousness`, `severe_bleeding`):

- **Rule Logic**: Any presentation with at least one active red-flag symptom is unconditionally escalated to **Urgent Attention**, overriding baseline classifier predictions.
- **Combinations Evaluated**: All $2^4 - 1 = 15$ non-empty combinations (singles, pairs, triplets, and all four).
- **Test Scenarios**: Each combination was tested against all 4 possible baseline model outputs (`Low Priority`, `Moderate Priority`, `High Priority`, `Urgent Attention`), yielding **60 test vectors**.
- **Rule Verification Result**:
  - **Passed Scenarios**: 60 / 60
  - **Safety Trigger Rate**: **100.0%**
  - **Failures**: 0

---

## 3. Multi-Model Comparison: Nested Repeated 5-Fold Cross-Validation

To prevent data leakage during hyperparameter selection, all models were evaluated using **Nested Cross-Validation**:
- **Outer Loop**: `RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42)` (50 distinct outer fold splits).
- **Inner Loop**: `StratifiedKFold(n_splits=3)` with `GridSearchCV(scoring='f1_weighted')` on each training fold.

### Pure Model-Only Performance (Mean $\pm$ Std across 50 iterations on v1 data)

| Algorithm | Model Accuracy | Weighted F1-Score | Macro F1-Score | Weighted Precision | Weighted Recall |
|---|---|---|---|---|---|
| **Logistic Regression** *(Selected)* | **76.73% $\pm$ 11.66%** | **74.80% $\pm$ 12.83%** | **74.10% $\pm$ 12.61%** | **77.78% $\pm$ 14.86%** | **76.73% $\pm$ 11.66%** |
| **Random Forest** | 75.62% $\pm$ 11.40% | 74.27% $\pm$ 12.48% | 73.40% $\pm$ 12.74% | 79.37% $\pm$ 13.21% | 75.62% $\pm$ 11.40% |
| **Gradient Boosting** | 71.62% $\pm$ 11.92% | 70.11% $\pm$ 12.46% | 68.06% $\pm$ 13.23% | 74.36% $\pm$ 13.37% | 71.62% $\pm$ 11.92% |

![Algorithm Comparison Bar Chart](figures/model_comparison.png)

---

## 4. System-Level Evaluation (Model + Clinical Red-Flag Override)

Evaluating the end-to-end system (statistical classifier combined with deterministic clinical safety override):

| Metric | Logistic Regression + Override | Random Forest + Override | Gradient Boosting + Override |
|---|---|---|---|
| **System Accuracy (Mean $\pm$ Std)** | **78.60% $\pm$ 10.82%** | **80.67% $\pm$ 8.17%** | 74.51% $\pm$ 9.46% |
| **System Weighted F1 (Mean $\pm$ Std)** | **76.50% $\pm$ 12.39%** | **79.16% $\pm$ 9.46%** | 72.67% $\pm$ 10.29% |
| **System Macro F1 (Mean $\pm$ Std)** | **75.63% $\pm$ 12.32%** | **77.82% $\pm$ 10.54%** | 70.37% $\pm$ 11.60% |
| **Urgent Attention Recall** | **100.00% $\pm$ 0.00%** | **100.00% $\pm$ 0.00%** | **100.00% $\pm$ 0.00%** |
| **Urgent Attention Precision** | **96.50% $\pm$ 8.67%** | **97.50% $\pm$ 7.50%** | **100.00% $\pm$ 0.00%** |
| **High Priority Recall** | **79.00% $\pm$ 28.44%** | 67.00% $\pm$ 34.07% | 63.00% $\pm$ 32.88% |
| **High Priority Precision** | **81.47% $\pm$ 25.94%** | 71.67% $\pm$ 33.54% | 67.67% $\pm$ 34.39% |

![Production System Performance](figures/metrics_bar.png)

### Key Clinical Insights:
1. **Critical Emergency Safety**: All three pipelines achieve **100.00% Recall on Urgent Attention** when combined with the clinical override, ensuring zero life-threatening false negatives.
2. **High Priority Sensitivity**: Logistic Regression achieves superior High Priority Recall (**79.00%**) and Precision (**81.47%**), properly separating acute complex presentations from routine sub-acute conditions.
3. **Realistic Baseline Performance**: On the 16 binary symptom features of `symptoms.csv`, pure model accuracy ranges from 71.6% to 76.7% due to natural symptom overlap between non-urgent categories (e.g. fever + headache). The deterministic override lifts overall system accuracy to 78.6% - 80.7%.

---

## 5. Pooled Out-of-Fold Performance & Confusion Matrix (Selected Model: Logistic Regression)

Across all 50 outer validation folds (representing 480 pooled out-of-sample evaluations):

| Class | Precision | Recall | F1-Score | Support (Pooled Folds) |
|---|---|---|---|---|
| **High Priority** | 79.00% | 79.00% | 79.00% | 100 |
| **Low Priority** | 68.38% | 80.00% | 73.73% | 100 |
| **Moderate Priority** | 63.21% | 51.54% | 56.78% | 130 |
| **Urgent Attention** | **95.54%** | **100.00%** | **97.72%** | 150 |
| **Overall System Accuracy** | — | — | **78.33%** | 480 |
| **Macro Average** | 76.53% | 77.63% | 76.81% | 480 |
| **Weighted Average** | 77.68% | 78.33% | 77.73% | 480 |

![Pooled Out-of-Fold Confusion Matrix](figures/confusion_matrix.png)

![Per-Class F1 Scores](figures/per_class_f1.png)

---

## 6. Secondary Hold-Out Split (Stratified 80/20)

As a secondary single-split benchmark:
- **Training Set**: 38 samples (80%)
- **Test Set**: 10 samples (20%)
- **Test System Accuracy**: **70.00%** (7/10 correct)
- **Weighted F1-Score**: **67.14%**
- **Macro F1-Score**: **64.29%**
- **Per-Class Holdout Performance**:
  - Urgent Attention: 3/3 correct (**100% precision, 100% recall**)
  - High Priority: 2/2 correct (**100% precision, 100% recall**)
  - Moderate Priority: 2/3 correct (**50.0% precision, 66.7% recall**)
  - Low Priority: 0/2 correct (misclassified as Moderate Priority due to single-split variance on small $N=2$)

---

## 7. Serialized Artifacts Summary

* **Trained Model**: [`models/triage_model.pkl`](../models/triage_model.pkl) (Logistic Regression, $C=1.0$, `solver='lbfgs'`).
* **Complete Metrics Payload**: [`models/model_metrics.json`](../models/model_metrics.json).
* **Figures**:
  - [`docs/figures/model_comparison.png`](figures/model_comparison.png)
  - [`docs/figures/confusion_matrix.png`](figures/confusion_matrix.png)
  - [`docs/figures/per_class_f1.png`](figures/per_class_f1.png)
  - [`docs/figures/metrics_bar.png`](figures/metrics_bar.png)
