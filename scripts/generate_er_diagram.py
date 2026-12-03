"""
Generates the Entity-Relationship (ER) Diagram figure for docs/figures/er_diagram.png
and creates docs/figures/er_diagram.md with GitHub Mermaid syntax.
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

DOCS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "figures")
os.makedirs(DOCS_DIR, exist_ok=True)

MERMAID_CONTENT = """# Entity-Relationship (ER) Diagram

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
"""

def generate_diagram_image():
    with open(os.path.join(DOCS_DIR, "er_diagram.md"), "w") as f:
        f.write(MERMAID_CONTENT)

    fig, ax = plt.subplots(figsize=(14, 9), facecolor="#F8FAFC")
    ax.set_facecolor("#F8FAFC")
    ax.axis("off")

    plt.title("AI-Assisted Telemedicine Kiosk: Relational Entity-Relationship Diagram", fontsize=14, fontweight="bold", pad=20, color="#0F172A")

    # Draw entity cards
    entities = [
        {"name": "PATIENTS", "x": 0.05, "y": 0.65, "w": 0.25, "h": 0.28, "color": "#0284C7", "fields": ["patient_id (PK)", "full_name", "age, gender", "phone_number (UK)", "preferred_language", "password_hash (Salted)"]},
        {"name": "DOCTORS", "x": 0.70, "y": 0.65, "w": 0.25, "h": 0.28, "color": "#0D9488", "fields": ["doctor_id (PK)", "full_name", "specialization", "license_number", "email (UK)", "password_hash (Salted)"]},
        {"name": "CONSULTATIONS", "x": 0.35, "y": 0.40, "w": 0.30, "h": 0.45, "color": "#2563EB", "fields": ["consultation_id (PK)", "patient_id (FK)", "doctor_id (FK)", "triage_priority", "consultation_status", "kiosk_arrival (Time)", "registration_done", "symptoms_submitted", "triage_done", "consultation_started", "completed_at", "is_demo (Boolean)"]},
        {"name": "SYMPTOM_RECORDS", "x": 0.05, "y": 0.22, "w": 0.25, "h": 0.22, "color": "#6366F1", "fields": ["id (PK)", "consultation_id (FK)", "patient_id (FK)", "raw_symptom_text", "input_method (voice/text)"]},
        {"name": "TRIAGE_RESULTS", "x": 0.05, "y": 0.01, "w": 0.25, "h": 0.18, "color": "#DC2626", "fields": ["id (PK)", "consultation_id (FK)", "predicted_priority", "confidence_score", "is_emergency (Override)"]},
        {"name": "PRESCRIPTIONS", "x": 0.70, "y": 0.35, "w": 0.25, "h": 0.22, "color": "#16A34A", "fields": ["prescription_id (PK)", "consultation_id (FK)", "patient_id (FK)", "doctor_id (FK)", "general_notes"]},
        {"name": "PRESCRIPTION_ITEMS", "x": 0.70, "y": 0.08, "w": 0.25, "h": 0.22, "color": "#059669", "fields": ["id (PK)", "prescription_id (FK)", "medicine_name", "dosage, frequency", "duration, instructions"]}
    ]

    for e in entities:
        rect = patches.FancyBboxPatch((e["x"], e["y"]), e["w"], e["h"], boxstyle="round,pad=0.01,rounding_size=0.02", facecolor="#FFFFFF", edgecolor=e["color"], linewidth=2.0)
        ax.add_patch(rect)
        # Header banner
        header_rect = patches.FancyBboxPatch((e["x"], e["y"] + e["h"] - 0.045), e["w"], 0.045, boxstyle="round,pad=0.01,rounding_size=0.01", facecolor=e["color"], edgecolor=e["color"])
        ax.add_patch(header_rect)
        ax.text(e["x"] + e["w"]/2, e["y"] + e["h"] - 0.025, e["name"], ha="center", va="center", color="#FFFFFF", fontweight="bold", fontsize=10)
        
        # Field text
        y_offset = e["y"] + e["h"] - 0.075
        for fld in e["fields"]:
            ax.text(e["x"] + 0.015, y_offset, f"• {fld}", ha="left", va="center", color="#334155", fontsize=8.5)
            y_offset -= 0.03

    # Add relation connectors
    ax.annotate("", xy=(0.35, 0.72), xytext=(0.30, 0.72), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.8))
    ax.annotate("", xy=(0.65, 0.72), xytext=(0.70, 0.72), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.8))
    ax.annotate("", xy=(0.30, 0.32), xytext=(0.35, 0.45), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.8))
    ax.annotate("", xy=(0.65, 0.45), xytext=(0.70, 0.45), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.8))
    ax.annotate("", xy=(0.82, 0.35), xytext=(0.82, 0.30), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.8))

    img_path = os.path.join(DOCS_DIR, "er_diagram.png")
    plt.tight_layout()
    plt.savefig(img_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"ER diagram saved: {img_path}")
    print(f"Mermaid ER markdown saved: {os.path.join(DOCS_DIR, 'er_diagram.md')}")

if __name__ == "__main__":
    generate_diagram_image()
