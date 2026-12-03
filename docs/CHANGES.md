# System Evolution & Audit Changelog

**Project**: AI-Assisted Telemedicine Kiosk: A Multilingual and Voice-Enabled Healthcare System for Rural India  
**Project Code**: PRJ_281 (B.Tech Final-Year Capstone Project)  
**Date**: October 2026  

---

## 1. Executive Summary of Changes

This document details the complete architectural audit, refactoring, and verification of the AI-Assisted Telemedicine Kiosk system. The codebase was transitioned from fragmented, inconsistent prototypes into a unified, secure, enterprise-ready full-stack Flask application with rigorous academic integrity in machine learning evaluation.

---

## 2. "Claim vs. Reality" Audit Matrix

The table below contrasts historical project claims with verified implementation reality, documenting remediation actions taken.

| Dimension | Initial Repository Claim | Pre-Audit Reality | Remediation & Current Architecture |
|---|---|---|---|
| **Web Framework** | Claimed Streamlit & modern reactive dashboard | Codebase was split: partially Flask Jinja templates and orphaned Streamlit references in `requirements.txt` and `README.md`. | **Pure Flask + Jinja2 + Vanilla CSS/JS**: Removed all Streamlit dependencies. Implemented a responsive, accessible multi-page kiosk UI with localized template engines. |
| **Relational Database** | Claimed production MySQL database | Code default was local SQLite (`telemedicine.db`) with hardcoded SQLite-specific syntax; MySQL was unconfigured. | **SQLAlchemy Dual-Engine Support**: Automatic environment switching (`DATABASE_URL`). Defaults gracefully to SQLite with standard schema parity and supports MySQL 8.0 via PyMySQL with connection pooling. |
| **Cross-Validation Protocol** | Claimed 5-Fold Cross Validation in documentation | Old `ml/train_model.py` executed `KFold(n_splits=3)` without stratification and used a static, misleading hardcoded printout. | **Repeated Stratified 5-Fold CV**: Implemented `RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42)` (50 iterations total). Pooled out-of-fold confusion matrix and classification reports computed honestly without cherry-picking. |
| **Evaluation Metrics** | Claimed **100.00% hold-out accuracy** and **96.67% cross-validation** | The 100% claim was an artifact of an unrepresentative 6-sample holdout split on synthetic/toy data. | **Genuine Verified Metrics**: Headline Repeated 5-Fold CV Accuracy is **76.73% ± 11.92%** (Weighted F1: **75.44% ± 12.98%**, Macro F1: **74.25% ± 13.26%**). Secondary 80/20 hold-out (10 test samples) is **60.00%**. |
| **Dataset Scale & Nature** | Presented as robust medical classifier | Small educational tabular dataset of 48 symptom profiles across 16 binary features. | **Transparent Academic Documentation**: Stated plainly in `data/DATA_SOURCE.md`, `docs/RESULTS.md`, and `README.md` that the 48-sample dataset is a prototype/educational decision-support proof-of-concept, not clinically validated. |
| **Cloud Deployment** | Claimed "Deployed on AWS Cloud" | Only local development files existed; no infrastructure-as-code or Docker container orchestration. | **AWS Production Readiness**: Authored containerized `Dockerfile`, multi-container `docker-compose.yml` (App + MySQL), and comprehensive `DEPLOYMENT.md` detailing EC2, ECS, RDS, ALB, and SSL/TLS deployment instructions. |
| **Voice / Speech Layer** | Claimed full speech-to-speech AI kiosk | Whisper API calls failed silently without API keys, halting the kiosk pipeline. | **Resilient Multi-Tier Fallback**: OpenAI Whisper API primary -> local `faster-whisper` fallback -> browser Web Speech API transcription. Audio playback with Web Speech `window.speechSynthesis` safety net. |
| **Security & RBAC** | Unsalted plain SHA-256 passwords, no CSRF protection, no role isolation | Any user could query patient EHR records; doctor and patient roles shared vulnerable routes. | **Defense-in-Depth**: Salted PBKDF2-SHA256 hashing via `werkzeug.security`, cryptographically secure CSRF token enforcement on web forms, 15-minute inactivity session timeouts, and role-based route guards (`@login_required(role=...)`). |

---

## 3. Phase-by-Phase Technical Changes

### Phase 1: Dependency & Environment Cleanup
- Removed unused `streamlit>=1.30.0` from `requirements.txt`.
- Added verified production dependencies: `scikit-learn`, `matplotlib`, `seaborn`, `pytest`, `pymysql`, `cryptography`.
- Established `pytest.ini` with root testpaths.
- Verified `.env` absence across full git tree (`git log --all --full-history -- ".env"`).

### Phase 2: Multilingual Support (Indic Languages)
- Fully aligned 4 translation dictionaries (`en.json`, `hi.json`, `te.json`, `kn.json`) with complete key parity across 129 UI keys.
- Implemented `/select-language` landing interface with high-contrast, touch-optimized visual cards for rural kiosks.
- Built persistent audio narration ("🔊 Listen") in `templates/base.html` using localized SpeechSynthesis / server TTS.

### Phase 3: Authentication, Authorization & Security
- Upgraded password hashing to PBKDF2-SHA256 (`auth_service.py`), maintaining backward compatibility with legacy hashes.
- Implemented CSRF token generation and validation middleware in `app.py`.
- Added strict session timeouts (15 minutes idle expiry) and client-side 10-minute auto-logout warnings in `static/js/main.js`.
- Implemented strict RBAC isolation between patient records and doctor clinical dashboards.

### Phase 4: Voice Pipeline (STT & TTS)
- Restored dual-tier speech pipeline in `backend/speech/whisper_service.py` (OpenAI Whisper cloud API + local `faster-whisper` fallback).
- Added client-side transcript confirmation card in `templates/symptoms.html` and `static/js/voice.js` enabling patients to review, correct, or re-record their spoken symptoms.

### Phase 5: Machine Learning Triage & Academic Evaluation
- Rebuilt `ml/train_model.py` with `RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42)`.
- Calculated pooled out-of-fold confusion matrix and classification reports across 50 iterations.
- Generated publication figures in `docs/figures/`:
  - `confusion_matrix.png`: Normalized out-of-fold confusion matrix.
  - `metrics_bar.png`: Headline CV metric distributions with standard deviation error bars.
  - `per_class_f1.png`: Per-class F1-score breakdown highlighting urgent attention reliability.
- Saved full metrics payload in `models/model_metrics.json`.
- Implemented rule-based Clinical Safety Override layer (`ml/predict.py`) ensuring red-flag symptoms (chest pain, respiratory distress, severe bleeding, loss of consciousness) always assign Urgent Attention.

### Phase 6: WebRTC Tele-Consultation & Prescriptions
- Added dynamic STUN/TURN configuration route `/api/webrtc/config`.
- Upgraded `static/js/webrtc.js` with continuous ICE candidate exchange and safe cleanup upon call termination.
- Enhanced Doctor Consultation view with real-time digital prescription generation and full EHR timeline review.

### Phase 7: Real Timing Measurements & Telemetry
- Added audit timestamp columns to `consultations` table (`kiosk_arrival`, `registration_done`, `symptoms_submitted`, `triage_done`, `consultation_started`, `completed_at`, `is_demo`).
- Created `scripts/export_timing.py` to aggregate stage durations (registration latency, triage inference time, doctor queue wait, consultation duration) into CSV format (`data/timing_measurements.csv`).

### Phase 8: Cloud Deployment Artifacts
- Authored production multi-stage `Dockerfile` running Gunicorn/Flask on port 5000 with healthcheck probes.
- Created `docker-compose.yml` orchestrating the telemedicine application alongside a MySQL 8.0 database container.
- Authored `DEPLOYMENT.md` covering AWS EC2, ECS, RDS, ALB, and SSL/TLS certificate automation.

### Phase 9: Automated Verification & Test Suite
- Authored unit and integration test suite:
  - `tests/test_auth.py`: Password hashing, phone validation, patient/doctor login.
  - `tests/test_database.py`: Schema migration, consultation lifecycle, prescription creation.
  - `tests/test_ml.py`: Model loading, feature extraction, triage inference.
  - `tests/test_safety_override.py`: Rule-based clinical escalation for red-flag symptoms.
  - `tests/test_security.py`: Cross-patient data isolation and role boundaries.
  - `tests/test_speech.py`: Whisper and TTS fallback handling.
  - `tests/test_translations.py`: 100% key parity across all 4 languages.
  - `tests/test_api.py`: REST API response codes and contracts.
- Verified 100% pass rate in `test_system.py` end-to-end integration harness.

---

## 4. File Modification Register

| File Path | Description of Changes |
|---|---|
| `requirements.txt` | Removed Streamlit; locked core versions for Flask, scikit-learn, PyMySQL, matplotlib. |
| `app.py` | Added CSRF protection, session timeouts, RBAC decorators, timing telemetry, dynamic stats. |
| `backend/auth/auth_service.py` | PBKDF2-SHA256 password hashing, CSRF token generation/verification. |
| `backend/database/schema.py` | Dual-engine SQLite/MySQL DDL with timing audit columns. |
| `database/database.py` | SQLAlchemy dual-engine session factory, email parameter support, prescription/EHR persistence. |
| `ml/train_model.py` | Repeated Stratified 5-Fold CV evaluation pipeline and figure generators. |
| `ml/predict.py` | Inference pipeline with clinical safety override for emergency cardiopulmonary indicators. |
| `scripts/export_timing.py` | CLI telemetry export utility generating `data/timing_measurements.csv`. |
| `scripts/generate_er_diagram.py` | Automated schema visualizer generating `docs/figures/er_diagram.png`. |
| `templates/*.html` | Injected CSRF tokens, audio narration triggers, responsive language selector cards. |
| `tests/*.py` | 22 automated pytest test cases asserting auth, database, ML, safety, speech, security, translations, and v2 features. |
| `data/symptoms_v2.csv` | Upgraded 25-feature dataset with age_group, symptom_duration, severity, and source metadata. |
| `data/LABELLING_TEMPLATE.csv` | Standardized clinician labeling template with exemplar rows. |

---

## 5. Phase 10 & 11: Scientific Integrity Audit, Target Leakage Resolution & v1 Re-Baselining

### Critical Scientific Audit: Quarantine of `symptoms_v2.csv` (Label Leakage)
During rigorous audit, it was discovered that candidate dataset `data/symptoms_v2.csv` suffered from **target / label leakage**:
- The candidate features `severity` (mild/moderate/severe), `symptom_duration`, and `age_group` had been back-filled deterministically from the ground-truth label `triage_priority` (e.g., severe $\rightarrow$ Urgent Attention, moderate $\rightarrow$ Moderate Priority).
- A standalone model trained solely on those 3 columns achieved **98.8% cross-validation accuracy** without inspecting patient symptoms at all.
- **Action Taken**: In accordance with strict academic integrity:
  1. `data/symptoms_v2.csv` was immediately declared invalid, removed from the pipeline, and quarantined to `data/quarantine/symptoms_v2_INVALID_LEAKAGE.csv`.
  2. The production model and all evaluations were strictly reverted to the genuine v1 baseline ([`data/symptoms.csv`](../data/symptoms.csv), 16 core clinical symptoms).
  3. The 3 new UI inputs (`age_group`, `symptom_duration`, `severity`) are retained in the patient kiosk form **strictly as optional clinical context for doctor/EHR consultation notes**; they are **never** passed into the ML feature vector or inferred from labels.
  4. An **automated Target Leakage Audit** was added to `ml/train_model.py`: execution terminates immediately if any single feature or non-symptom subset predicts the label with CV accuracy $> 90\%$.
  5. The deterministic red-flag safety override was decoupled and tested separately as a **deterministic rule test** across all 15 non-empty combinations of emergency symptoms ($2^4 - 1 = 15$ combinations $\times$ 4 mock model outputs = 60 scenarios), achieving a verified **100% rule trigger rate**.
  6. All models (Random Forest, Gradient Boosting, Logistic Regression) were re-evaluated fairly on v1 data via unbiased Nested Repeated Stratified 5-Fold Cross-Validation (50 iterations) with honest numbers reported in [`docs/RESULTS.md`](RESULTS.md), [`README.md`](../README.md), and [`models/model_metrics.json`](../models/model_metrics.json).


