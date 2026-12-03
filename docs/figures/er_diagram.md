# Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    PATIENTS ||--o{ CONSULTATIONS : "requests"
    DOCTORS ||--o{ CONSULTATIONS : "attends"
    CONSULTATIONS ||--|| SYMPTOM_RECORDS : "records"
    CONSULTATIONS ||--|| TRIAGE_RESULTS : "evaluates"
    CONSULTATIONS ||--o| PRESCRIPTIONS : "generates"
    PRESCRIPTIONS ||--|{ PRESCRIPTION_ITEMS : "contains"
    DOCTORS ||--o{ PRESCRIPTIONS : "issues"
    PATIENTS ||--o{ PRESCRIPTIONS : "receives"

    PATIENTS {
        string patient_id PK "PAT-YYYY-XXXX"
        string full_name
        int age
        string gender
        string phone_number UK
        string email
        string preferred_language
        string location
        string password_hash "Salted PBKDF2"
        datetime created_at
    }

    DOCTORS {
        string doctor_id PK "DOC-YYYY-XXX"
        string full_name
        string specialization
        string license_number
        string email UK
        string phone_number
        string password_hash "Salted PBKDF2"
        string preferred_language
        datetime created_at
    }

    CONSULTATIONS {
        string consultation_id PK "CNS-YYYY-XXXX"
        string patient_id FK
        string doctor_id FK
        string symptoms_text
        string detected_symptoms
        string triage_priority
        float triage_confidence
        string consultation_status
        string chief_complaint
        string doctor_notes
        string doctor_observations
        string doctor_advice
        datetime kiosk_arrival "Timing log"
        datetime registration_done "Timing log"
        datetime symptoms_submitted "Timing log"
        datetime triage_done "Timing log"
        datetime consultation_started "Timing log"
        datetime completed_at "Timing log"
        boolean is_demo "Excluded from pilot stats"
        datetime created_at
    }

    SYMPTOM_RECORDS {
        int id PK
        string consultation_id FK
        string patient_id FK
        string raw_symptom_text
        string input_method "text or voice"
        string detected_symptoms_json
        datetime created_at
    }

    TRIAGE_RESULTS {
        int id PK
        string consultation_id FK
        string patient_id FK
        string predicted_priority
        float confidence_score
        string feature_vector_json
        string probabilities_json
        string explanation
        boolean is_emergency "Safety override flag"
        datetime created_at
    }

    PRESCRIPTIONS {
        string prescription_id PK "RX-YYYY-XXXX"
        string consultation_id FK
        string patient_id FK
        string doctor_id FK
        string general_notes
        datetime created_at
    }

    PRESCRIPTION_ITEMS {
        int id PK
        string prescription_id FK
        string medicine_name
        string dosage
        string frequency
        string duration
        string instructions
    }
```
