# AI-Assisted Telemedicine Kiosk: A Multilingual and Voice-Enabled Healthcare System for Rural India

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Web Framework](https://img.shields.io/badge/Framework-Flask%20Jinja2-black.svg)](https://flask.palletsprojects.com/)
[![ML Model](https://img.shields.io/badge/ML-Random%20Forest%20Classifier-green.svg)](https://scikit-learn.org/)
[![WebRTC](https://img.shields.io/badge/Video-Encrypted%20WebRTC-orange.svg)](https://webrtc.org/)
[![Database](https://img.shields.io/badge/Database-SQLite%20%2F%20MySQL%20(Dual--Engine)-blue.svg)](https://www.sqlalchemy.org/)
[![Testing](https://img.shields.io/badge/Tests-Pytest%20Passing-brightgreen.svg)](https://pytest.org/)

**Project Code**: PRJ_281 (B.Tech Final-Year Capstone Project)  
**Target Environment**: Primary Health Centers (PHCs), Rural Tele-Clinics, and Community Kiosks in India

---

## 1. Problem Statement
Rural healthcare in India faces severe systemic challenges: extreme shortages of qualified doctors at Primary Health Centers (PHCs), significant regional language divides, geographic remoteness, and an absence of structured clinical triage. As a result, critical life-threatening conditions (e.g., myocardial infarction, severe respiratory distress) suffer catastrophic delays, while non-urgent ailments overwhelm regional referral hospitals.

---

## 2. Project Objectives & Core Features
* **Touchscreen Rural Kiosk Interface**: High-contrast, card-based interface tailored for rural kiosks and non-technical patients.
* **Patient & Doctor Portals with Profile Management**: Separate authenticated patient and physician dashboards with editable demographics, language preferences, specializations, and medical license profiles.
* **Appointment Booking & Management**: Slot-conflict-checked appointment scheduling for patients with doctor confirmation, completion, and cancellation workflows.
* **Quad-Language Localization**: Full UI and voice readouts in **English**, **Hindi (हिंदी)**, **Kannada (ಕನ್ನಡ)**, and **Telugu (తెలుగు)** with 100% string parity across all 4 languages.
* **Speech-to-Text (STT) & Text-to-Speech (TTS)**: Voice-enabled symptom input powered by OpenAI Whisper with local `faster-whisper` and browser Web Speech API fallbacks, plus OpenAI TTS / browser `SpeechSynthesis` audio playback.
* **Clinical Decision-Support Triage**: Supervised ML triage classifier (Urgent Attention, High Priority, Moderate Priority, Low Priority) with deterministic clinical safety overrides (preliminary decision support only, not a medical diagnosis).
* **Peer-to-Peer WebRTC Consultations**: Real-time encrypted two-way audio/video consultations between rural kiosks and remote doctors with dynamic STUN/TURN configuration and ICE candidate buffering.
* **Structured EHR & Digital Prescriptions**: Longitudinal Electronic Health Records (EHR) and printable multi-item digital prescriptions (`RX-YYYY-XXXX`).
* **Dual-Engine Relational Storage**: SQLAlchemy engine switching smoothly between lightweight local SQLite and production MySQL 8.0 / AWS RDS.
* **Audit & Workflow Telemetry**: Automated tracking of timestamps across every patient stage (`kiosk_arrival` to `completed_at`) for healthcare operations research.

---

## 3. End-to-End System Workflow

```
[ Rural Patient @ Kiosk ]
         │
         ├── 1. Language Selection (EN / HI / KN / TE)
         ├── 2. Patient Registration / Login (PBKDF2-SHA256 Auth & CSRF Guard)
         ├── 3. Informed Clinical & Data Privacy Consent
         ├── 4. Voice / Text Symptom Entry (Whisper STT with Web Speech Fallback)
         ├── 5. Review & Confirm Transcribed Symptoms
         │
         ▼
[ ML Decision-Support Engine ]
         │
         ├── Random Forest Classifier (16 Clinical Indicators)
         ├── Deterministic Safety Override (Emergency chest pain / breathing distress)
         ├── Output: Triage Urgency + Confidence + Explanations + Voice TTS Output
         │
         ▼
[ Patient Waiting Room ] <──────────────┐
         │                               │
         ▼                               │ (Real-time Token & Queue State)
[ Doctor Telemedicine Dashboard ]        │
         │                               │
         ├── Priority-Sorted Queue ──────┘
         ├── Patient Demographics & Complete Longitudinal EHR
         ├── Review AI Triage Recommendations (Decision Support Only)
         ├── Initiate Encrypted WebRTC Video Call
         ├── Record Clinical Notes, Diagnosis & Advice
         ├── Issue Multi-Item Digital Prescription
         │
         ▼
[ Electronic Health Record (EHR) & Printable Prescription Output ]
```

---

## 4. Machine Learning Triage: Evaluation & Honest Transparency

### Model Architecture & Hyperparameters
- **Selected Production Algorithm**: `LogisticRegression(C=1.0, solver='lbfgs', random_state=42)` (outperformed Random Forest and Gradient Boosting in nested CV weighted F1 on v1 features)
- **Input Features (16 Binary Indicators)**: 16 core clinical symptoms (`fever`, `cough`, `cold`, `headache`, `body_pain`, `fatigue`, `sore_throat`, `vomiting`, `diarrhea`, `abdominal_pain`, `dizziness`, `chest_pain`, `breathing_difficulty`, `high_fever`, `loss_of_consciousness`, `severe_bleeding`).
- **Target Categories**: `Urgent Attention`, `High Priority`, `Moderate Priority`, `Low Priority`.
- **Note on UI Form Inputs**: Touchscreen fields for age group, symptom duration, and self-reported severity are collected strictly as optional clinical context for consulting physicians in EHR notes; they are excluded from model training to prevent target leakage.

### Genuine Computed Metrics (from `models/model_metrics.json`)

> [!CAUTION]
> ### Academic Dataset Limitations & Clinical Boundary
> - **Dataset Source**: **48 samples** ([`data/symptoms.csv`](data/symptoms.csv), 16 core clinical features). Candidate `symptoms_v2.csv` was quarantined due to target leakage (severity backfilled from labels).
> - **Nature of Data**: Prototype / educational dataset designed to validate the end-to-end kiosk architecture in rural telemedicine triage.
> - **Not Clinically Validated**: This system is an academic decision-support prototype and **must not be generalised** to real clinical populations without formal clinical trials and institutional review board (IRB) approval.

#### Primary Benchmark: Unbiased Nested Repeated 5-Fold Cross-Validation
Evaluated via `RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42)` (50 outer folds) with inner 3-fold `GridSearchCV` on training folds:

| Algorithm | Model Accuracy | Weighted F1 | Macro F1 | Weighted Precision | Weighted Recall |
|---|---|---|---|---|---|
| **Logistic Regression** *(Selected)* | **76.73% $\pm$ 11.66%** | **74.80% $\pm$ 12.83%** | **74.10% $\pm$ 12.61%** | **77.78% $\pm$ 14.86%** | **76.73% $\pm$ 11.66%** |
| **Random Forest** | 75.62% $\pm$ 11.40% | 74.27% $\pm$ 12.48% | 73.40% $\pm$ 12.74% | 79.37% $\pm$ 13.21% | 75.62% $\pm$ 11.40% |
| **Gradient Boosting** | 71.62% $\pm$ 11.92% | 70.11% $\pm$ 12.46% | 68.06% $\pm$ 13.23% | 74.36% $\pm$ 13.37% | 71.62% $\pm$ 11.92% |

#### System-Level Performance (Model + Deterministic Red-Flag Safety Override)
When the clinical safety override layer is active, critical life threats (`chest_pain`, `breathing_difficulty`, `loss_of_consciousness`, `severe_bleeding`) are immediately escalated to Urgent Attention:
* **System Accuracy**: **78.60% $\pm$ 10.82%** (Random Forest: 80.67% $\pm$ 8.17%)
* **System Weighted F1**: **76.50% $\pm$ 12.39%** (Random Forest: 79.16% $\pm$ 9.46%)
* **Urgent Attention Recall**: **100.00% $\pm$ 0.00%** (Zero false negatives on emergency presentations)
* **Urgent Attention Precision**: **96.50% $\pm$ 8.67%**
* **High Priority Recall**: **79.00% $\pm$ 28.44%**
* **High Priority Precision**: **81.47% $\pm$ 25.94%**

#### Deterministic Red-Flag Safety Override (Rule Verification)
Tested separately across all 15 non-empty combinations of the 4 red-flag symptoms against all potential model output classes (60 test scenarios):
* **Safety Trigger Rate**: **100.0%** (60/60 scenarios triggered Urgent Attention)
* **Status**: Verified as deterministic safety rule logic (reported separately from statistical model accuracy).

#### Secondary Stratified 80/20 Hold-Out Benchmark
- **Train Set**: 38 samples | **Test Set**: 10 samples
- **Test System Accuracy**: **70.00%** (7/10 correct)
- **Weighted F1**: **67.14%** | **Macro F1**: **64.29%**
- **Emergency Recall**: Urgent Attention: 3/3 (100%), High Priority: 2/2 (100%).

For full algorithm comparison plots, per-class F1 charts, and out-of-fold confusion matrices, see [`docs/RESULTS.md`](docs/RESULTS.md) and [`data/DATA_SOURCE.md`](data/DATA_SOURCE.md).

---

## 5. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Full-Stack Application** | Python 3.10+, Flask, Jinja2 Templates, Vanilla CSS/JS | Lightweight, responsive kiosk interface (no heavy frontend frameworks required) |
| **Machine Learning** | Scikit-learn, Pandas, NumPy, Matplotlib, Seaborn | Supervised triage classification, cross-validation, and metrics visualization |
| **Speech-to-Text (STT)** | OpenAI Whisper API, `faster-whisper`, Web Speech API | Multi-tiered spoken symptom capture in regional languages |
| **Text-to-Speech (TTS)** | OpenAI TTS, Browser `SpeechSynthesis` API | Audio guidance and spoken instructions for rural patients |
| **Video Telemedicine** | WebRTC (MediaDevices API) + Flask signaling | Low-latency, encrypted peer-to-peer video rooms |
| **Database & EHR** | SQLAlchemy (SQLite3 default / MySQL 8.0 production) | Normalized relational storage for patients, consultations, EHR, and prescriptions |
| **Security & Auth** | `werkzeug.security` (PBKDF2-SHA256), CSRF tokens, RBAC | Salted credential hashing, session hijacking prevention, role-based route guards |
| **Containerization** | Docker, Docker Compose | Reproducible development, testing, and production deployment |

---

## 6. Project Directory Structure

```
ai_telemedicine/
├── app.py                      # Core Flask kiosk application & web routes
├── requirements.txt            # Python dependencies (Streamlit removed)
├── pytest.ini                  # Pytest configuration
├── test_system.py              # End-to-end integration verification script
├── Dockerfile                  # Production container definition
├── docker-compose.yml          # App + MySQL container orchestration
├── DEPLOYMENT.md               # AWS deployment guide (EC2, ECS, RDS, ALB)
│
├── backend/                    # Core Backend Modules
│   ├── auth/                   # Authentication service & CSRF utilities
│   ├── database/               # SQLAlchemy engine & schema definitions
│   ├── routes/                 # REST API blueprints (auth, triage, speech, webrtc, ehr)
│   ├── services/               # EHR & prescription business logic
│   └── speech/                 # Whisper STT & TTS wrappers
│
├── database/                   # Database Interface Layer
│   └── database.py             # Dual-engine CRUD operations & EHR queries
│
├── ml/                         # Machine Learning Pipeline
│   ├── train_model.py          # Repeated 5-Fold CV training & figure generator
│   └── predict.py              # Symptom extraction & safety override engine
│
├── models/                     # Model Artifacts
│   ├── triage_model.pkl        # Serialized production model (Logistic Regression, C=1.0)
│   └── model_metrics.json      # Complete computed CV & holdout evaluation report
│
├── data/                       # Datasets & Measurement Data
│   ├── symptoms.csv            # Primary v1 baseline dataset (48 samples, 16 symptoms)
│   ├── quarantine/             # Quarantined datasets (symptoms_v2_INVALID_LEAKAGE.csv)
│   ├── LABELLING_TEMPLATE.csv  # Clinician labelling template with instructions
│   ├── DATA_SOURCE.md          # Dataset metadata, feature definitions & clinical mapping
│   └── timing_measurements.csv # Exported patient stage durations
│
├── docs/                       # Project Documentation & Figures
│   ├── CHANGES.md              # Audit changelog & Claim vs. Reality matrix
│   ├── RESULTS.md              # Detailed ML evaluation report
│   ├── figures/                # Publication plots (confusion matrix, metrics, ER diagram)
│   └── screenshots/            # Verified end-to-end UI kiosk screenshots
│
├── scripts/                    # Utility Scripts
│   ├── export_timing.py        # Stage duration telemetry export CLI
│   └── generate_er_diagram.py  # Automated schema visualization script
│
├── templates/                  # Jinja2 HTML Templates (Multilingual Kiosk)
│   ├── base.html               # Master layout with audio listen button & CSRF
│   ├── select_language.html    # High-contrast language picker card interface
│   ├── patient_profile.html    # Patient profile & language management
│   ├── patient_appointments.html # Patient appointment scheduling & history
│   ├── doctor_profile.html     # Doctor profile & specialization management
│   ├── symptoms.html           # Voice-enabled symptom input with review card
│   ├── consultation.html       # WebRTC video room & multi-item prescription builder
│   ├── doctor_dashboard.html   # Priority-sorted triage queue, appointments & EHR review
│   └── ...
│
├── static/                     # Static Frontend Assets
│   ├── css/style.css           # Custom responsive healthcare styling
│   └── js/                     # Client scripts (main.js, voice.js, webrtc.js)
│
├── translations/               # 100% Key-Aligned Localization Dictionaries
│   ├── en.json                 # English
│   ├── hi.json                 # Hindi (हिंदी)
│   ├── kn.json                 # Kannada (ಕನ್ನಡ)
│   └── te.json                 # Telugu (తెలుగు)
│
└── tests/                      # Automated Verification Test Suite (28 tests)
    ├── test_auth.py            # Password hashing & login tests
    ├── test_database.py        # Schema, consultation, & prescription tests
    ├── test_ml.py              # ML triage & feature extraction tests
    ├── test_profiles_appointments.py # Profiles, appointments, RBAC & MySQL adapter tests
    ├── test_safety_override.py # Red-flag clinical safety override tests
    ├── test_security.py        # RBAC & EHR privacy isolation tests
    ├── test_speech.py          # Whisper & TTS fallback tests
    ├── test_translations.py    # 100% key parity across all 4 languages
    └── test_api.py             # Flask REST API endpoints test
```

---

## 7. Installation, Environment & Database Setup

### Prerequisites
* Python 3.10+ (tested on Python 3.13)
* `pip` and virtual environment tool (`venv`)

### 1. Clone & Set Up Virtual Environment
```bash
git clone https://github.com/shaiksana01/AI-Assisted-Telemedicine-Kiosk.git
cd AI-Assisted-Telemedicine-Kiosk

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
```
Key variables in `.env`:
- `SECRET_KEY`: Flask session signing key
- `PORT`: Server port (defaults to `5000`; automatically scans forward to `5001`, `5002`, etc. if occupied)
- `DATABASE_URL`: `sqlite:///telemedicine.db` (default) or MySQL URL `mysql+pymysql://<user>:<password>@<host>:3306/telemedicine_db`
- `OPENAI_API_KEY`: Optional key for OpenAI Whisper STT and TTS (automatically falls back to local `faster-whisper` and browser Web Speech APIs if omitted)
- `STUN_SERVER` / `TURN_SERVER`: WebRTC ICE server configuration

### 3. Database Setup
- **Local SQLite (Default)**: Tables and demo doctor account (`DOC-101` / `doctor@kiosk.in`) are initialized automatically on app startup via `database.database.init_db()`.
- **MySQL 8.0 / Docker**: Run `docker-compose up -d` to launch both MySQL 8.0 and the Flask kiosk container, or point `DATABASE_URL` in `.env` to your MySQL / AWS RDS instance.

### 4. Run Automated Tests
```bash
# Run the 28-test automated pytest suite
pytest tests/

# Run the end-to-end integration verification harness
python test_system.py
```

### 5. Train Model & Generate Evaluation Figures
```bash
# Recompute Repeated Stratified 5-Fold CV metrics and generate docs/figures/
python ml/train_model.py
```

### 6. Export Patient Stage Timing Telemetry
```bash
# Export workflow durations to data/timing_measurements.csv
python scripts/export_timing.py
```

### 7. Launch Kiosk Application
```bash
python app.py
```
Open your browser at `http://127.0.0.1:5000` (or the fallback port printed in the terminal, such as `http://127.0.0.1:5002`, if lower ports are occupied).

---

## 8. Application Screenshots

| Screen | Preview |
|---|---|
| **Language Selection Kiosk** | ![Language Selection](docs/screenshots/01_language_selection.png) |
| **Patient Registration** | ![Registration](docs/screenshots/02_registration.png) |
| **Voice & Symptom Entry** | ![Symptom Entry](docs/screenshots/03_symptom_entry_voice.png) |
| **Preliminary AI Triage Result** | ![Triage Result](docs/screenshots/04_triage_result.png) |
| **Patient Waiting Room** | ![Waiting Room](docs/screenshots/05_waiting_room.png) |
| **WebRTC Video Consultation** | ![Video Consultation](docs/screenshots/06_video_consultation.png) |
| **Doctor Dashboard & Queue** | ![Doctor Dashboard](docs/screenshots/07_doctor_dashboard.png) |
| **Digital Prescription** | ![Digital Prescription](docs/screenshots/08_prescription.png) |
| **Longitudinal Health Record (EHR)** | ![Health Record](docs/screenshots/09_health_record.png) |

---

## 9. Demonstration Credentials

For examiners, reviewers, and demonstrations:

* **Doctor Portal**:
  * URL: `/doctor/login`
  * Username / Email: `doctor@kiosk.in` *(or `DOC-101`)*
  * Password: `doctor123`
  * Role: Dr. Arvind Sharma (General Medicine)
* **Patient Kiosk**:
  * URL: `/select-language` -> `/patient/register` or `/patient/login`
  * Register with any 10-digit mobile number starting with `6-9` or log in with existing patient credentials.

---

## 10. Cloud & AWS Deployment Summary

The project is packaged for containerized deployment on AWS:
- **Compute**: AWS EC2 or ECS (Fargate) running `Dockerfile`.
- **Database**: AWS RDS for MySQL (Multi-AZ) configured via `DATABASE_URL`.
- **Security**: HTTPS via AWS Application Load Balancer (ALB) and AWS Certificate Manager (ACM).
- **Orchestration**: `docker-compose up -d` launches both the application and MySQL 8.0 container.

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for full AWS step-by-step instructions.

---

## 11. Academic Integrity & Ethics Statement
1. **Decision Support Only**: The AI model functions solely as an initial triage priority recommender. It does not replace medical judgment or autonomously prescribe medication.
2. **Clinical Safety Safeguard**: High-risk emergencies immediately trigger Urgent Attention overrides.
3. **Data Protection**: Passwords are salted with PBKDF2-SHA256, sessions expire after 15 minutes of inactivity, and patient EHR records are protected by role-based authorization.
4. **Transparent Evaluation**: All reported performance figures derive directly from verified cross-validation runs on the actual dataset without synthetic padding or artificial inflation.

---

## 12. Authors & Academic Credits
- **Project**: PRJ_281 — B.Tech Final-Year Capstone Project
- **Domain**: Telemedicine, AI Triage, Multilingual Healthcare Systems
- **License**: Educational & Research Prototype
