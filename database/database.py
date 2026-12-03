"""
Database module for AI-Assisted Telemedicine Kiosk.
Supports SQLite (local development) and MySQL (production / AWS RDS) via SQLAlchemy
with complete support for Patients, Doctors, Consultations, Triage Results,
Prescriptions, EHR, and real-world timing measurements.
"""

import os
import random
import string
import json
import sqlite3
from datetime import datetime
from typing import List, Dict, Any, Optional

from backend.auth.auth_service import hash_password, verify_password
from backend.database.schema import Base

DB_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "telemedicine.db")
DATABASE_URL = os.getenv("DATABASE_URL", "")


def get_database_url() -> str:
    """Return active database connection URL."""
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        return f"sqlite:///{DB_FILE}"
    return url


_engine = None

def get_engine():
    """Get or create the SQLAlchemy engine singleton."""
    global _engine
    if _engine is None:
        from sqlalchemy import create_engine
        url = get_database_url()
        connect_args = {}
        if url.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
        _engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    return _engine


class _DictRow(dict):
    """Row wrapper supporting both index access (row[0]) and dict/key access."""
    def __init__(self, columns, values):
        super().__init__(zip(columns, values))
        self._values = tuple(values)

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


class _DualCursor:
    """Adapter for MySQL DB-API cursors so '?' placeholders and dict(row) work seamlessly."""
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql: str, params=()):
        adapted_sql = sql.replace("?", "%s")
        return self._cursor.execute(adapted_sql, params)

    def _wrap_row(self, row):
        if row is None:
            return None
        cols = [d[0] for d in (self._cursor.description or [])]
        return _DictRow(cols, row) if cols else row

    def fetchone(self):
        return self._wrap_row(self._cursor.fetchone())

    def fetchall(self):
        rows = self._cursor.fetchall()
        cols = [d[0] for d in (self._cursor.description or [])]
        if not cols:
            return rows
        return [_DictRow(cols, r) for r in rows]

    def __getattr__(self, item):
        return getattr(self._cursor, item)


class _DualConnection:
    """Connection wrapper returning _DualCursor for non-SQLite engines."""
    def __init__(self, raw_conn):
        self._raw = raw_conn

    def cursor(self):
        return _DualCursor(self._raw.cursor())

    def commit(self):
        return self._raw.commit()

    def rollback(self):
        return self._raw.rollback()

    def close(self):
        return self._raw.close()


def get_connection():
    """
    Get raw database connection compatible with row indexing and cursor operations.
    Supports both SQLite and MySQL (via PyMySQL / SQLAlchemy).
    """
    url = get_database_url()
    if url.startswith("sqlite"):
        sqlite_path = url.replace("sqlite:///", "")
        conn = sqlite3.connect(sqlite_path)
        conn.row_factory = sqlite3.Row
        return conn
    else:
        eng = get_engine()
        raw_conn = eng.raw_connection()
        return _DualConnection(raw_conn)


def init_db():
    """Initialize relational database tables and indexes if they do not exist."""
    # 1. Ensure SQLAlchemy metadata tables are created
    try:
        eng = get_engine()
        Base.metadata.create_all(bind=eng)
    except Exception as e:
        print(f"Warning: SQLAlchemy create_all notice: {e}")

    # 2. Perform SQLite migration check if using SQLite
    url = get_database_url()
    if url.startswith("sqlite"):
        conn = get_connection()
        cursor = conn.cursor()

        # Check and migrate columns on patients
        cursor.execute("PRAGMA table_info(patients)")
        patient_cols = [row[1] for row in cursor.fetchall()]
        if "email" not in patient_cols:
            cursor.execute("ALTER TABLE patients ADD COLUMN email TEXT DEFAULT ''")
        if "password_hash" not in patient_cols:
            cursor.execute("ALTER TABLE patients ADD COLUMN password_hash TEXT DEFAULT ''")

        # Check and migrate columns on doctors
        cursor.execute("PRAGMA table_info(doctors)")
        doc_cols = [row[1] for row in cursor.fetchall()]
        if "specialization" not in doc_cols:
            cursor.execute("ALTER TABLE doctors ADD COLUMN specialization TEXT DEFAULT 'General Medicine'")
        if "license_number" not in doc_cols:
            cursor.execute("ALTER TABLE doctors ADD COLUMN license_number TEXT DEFAULT ''")
        if "preferred_language" not in doc_cols:
            cursor.execute("ALTER TABLE doctors ADD COLUMN preferred_language TEXT DEFAULT 'English'")

        # Check and migrate columns on consultations
        cursor.execute("PRAGMA table_info(consultations)")
        cns_cols = [row[1] for row in cursor.fetchall()]
        migration_cols = [
            ("doctor_id", "TEXT DEFAULT ''"),
            ("chief_complaint", "TEXT DEFAULT ''"),
            ("doctor_observations", "TEXT DEFAULT ''"),
            ("doctor_advice", "TEXT DEFAULT ''"),
            ("follow_up_recommendation", "TEXT DEFAULT ''"),
            ("started_at", "TIMESTAMP NULL"),
            ("completed_at", "TIMESTAMP NULL"),
            ("kiosk_arrival", "TIMESTAMP NULL"),
            ("registration_done", "TIMESTAMP NULL"),
            ("symptoms_submitted", "TIMESTAMP NULL"),
            ("triage_done", "TIMESTAMP NULL"),
            ("consultation_started", "TIMESTAMP NULL"),
            ("is_demo", "INTEGER DEFAULT 0")
        ]
        for col_name, col_type in migration_cols:
            if col_name not in cns_cols:
                try:
                    cursor.execute(f"ALTER TABLE consultations ADD COLUMN {col_name} {col_type}")
                except Exception:
                    pass

        conn.commit()
        conn.close()

    # 3. Ensure default demo doctor account exists on both SQLite and MySQL
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM doctors WHERE doctor_id = 'DOC-101' OR email = 'doctor@kiosk.in'")
        if not cursor.fetchone():
            demo_doc_pwd = hash_password("doctor123")
            cursor.execute("""
                INSERT INTO doctors (doctor_id, full_name, specialization, license_number, email, phone_number, password_hash, preferred_language)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "DOC-101",
                "Arvind Sharma",
                "General Medicine & Rural Health",
                "MCI-2018-88492",
                "doctor@kiosk.in",
                "9876543210",
                demo_doc_pwd,
                "English"
            ))
            conn.commit()
        conn.close()
    except Exception as e:
        print(f"Warning: Demo doctor seed notice: {e}")


def generate_patient_id() -> str:
    """Generate unique patient identifier in PAT-YYYY-XXXX format."""
    year = datetime.now().year
    random_digits = "".join(random.choices(string.digits, k=4))
    return f"PAT-{year}-{random_digits}"


def generate_doctor_id() -> str:
    """Generate unique doctor identifier in DOC-YYYY-XXX format."""
    year = datetime.now().year
    random_digits = "".join(random.choices(string.digits, k=3))
    return f"DOC-{year}-{random_digits}"


def generate_consultation_id() -> str:
    """Generate unique consultation identifier in CNS-YYYY-XXXX format."""
    year = datetime.now().year
    random_digits = "".join(random.choices(string.digits, k=4))
    return f"CNS-{year}-{random_digits}"


def generate_prescription_id() -> str:
    """Generate unique prescription identifier in RX-YYYY-XXXX format."""
    year = datetime.now().year
    random_digits = "".join(random.choices(string.digits, k=4))
    return f"RX-{year}-{random_digits}"


# ------------------------------------------------------------------------------
# PATIENT AUTHENTICATION & MANAGEMENT
# ------------------------------------------------------------------------------

def register_patient_account(full_name: str, age: int, gender: str, phone_number: str,
                             preferred_language: str, location: str = "", password: str = "",
                             email: str = "") -> str:
    """Register a new patient account (prevents duplicate phone registrations)."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    clean_phone = phone_number.strip()
    cursor.execute("SELECT id FROM patients WHERE phone_number = ?", (clean_phone,))
    if cursor.fetchone():
        conn.close()
        raise ValueError("A patient account with this phone number already exists. Please log in.")

    patient_id = generate_patient_id()
    while True:
        cursor.execute("SELECT id FROM patients WHERE patient_id = ?", (patient_id,))
        if not cursor.fetchone():
            break
        patient_id = generate_patient_id()

    pwd_hash = hash_password(password) if password else ""

    cursor.execute("""
        INSERT INTO patients (patient_id, full_name, age, gender, phone_number, email, preferred_language, location, password_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (patient_id, full_name.strip(), int(age), gender.strip(), clean_phone, email.strip(), preferred_language.strip(), location.strip(), pwd_hash))

    conn.commit()
    conn.close()
    return patient_id


def authenticate_patient(phone_number: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate patient using phone number and password."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM patients 
        WHERE phone_number = ?
        ORDER BY id DESC
    """, (phone_number.strip(),))
    rows = cursor.fetchall()
    conn.close()

    for r in rows:
        p = dict(r)
        stored_hash = p.get("password_hash", "")
        if stored_hash:
            if verify_password(password, stored_hash):
                return p
        else:
            # Legacy passwordless account: only allow login with empty password
            if not password:
                return p

    return None


def get_patient_by_id(patient_id: str) -> Optional[Dict[str, Any]]:
    """Fetch patient details by patient_id."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def update_patient_preferred_language(patient_id: str, preferred_language: str) -> bool:
    """Update patient preferred language in database."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE patients 
        SET preferred_language = ?
        WHERE patient_id = ?
    """, (preferred_language.strip(), patient_id.strip()))
    conn.commit()
    conn.close()
    return True


def update_patient_profile(patient_id: str, full_name: str, age: int, gender: str,
                           location: str, preferred_language: str, email: str = "",
                           new_password: str = "") -> bool:
    """Update patient demographics, language preference, and optional password."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    if new_password:
        pwd_hash = hash_password(new_password)
        cursor.execute("""
            UPDATE patients
            SET full_name = ?, age = ?, gender = ?, location = ?, preferred_language = ?, email = ?, password_hash = ?
            WHERE patient_id = ?
        """, (full_name.strip(), int(age), gender.strip(), location.strip(), preferred_language.strip(), email.strip(), pwd_hash, patient_id.strip()))
    else:
        cursor.execute("""
            UPDATE patients
            SET full_name = ?, age = ?, gender = ?, location = ?, preferred_language = ?, email = ?
            WHERE patient_id = ?
        """, (full_name.strip(), int(age), gender.strip(), location.strip(), preferred_language.strip(), email.strip(), patient_id.strip()))
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


# ------------------------------------------------------------------------------
# DOCTOR AUTHENTICATION & MANAGEMENT
# ------------------------------------------------------------------------------

def register_doctor_account(full_name: str, email: str, doctor_id: str, phone_number: str, 
                            password: str, specialization: str = "General Medicine", 
                            license_number: str = "", preferred_language: str = "English") -> str:
    """Register a new doctor account (prevents duplicate email registrations)."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    clean_email = email.strip().lower()
    cursor.execute("SELECT id FROM doctors WHERE LOWER(email) = ?", (clean_email,))
    if cursor.fetchone():
        conn.close()
        raise ValueError("A doctor account with this email already exists. Please log in.")

    doc_id = doctor_id.strip() if doctor_id.strip() else generate_doctor_id()
    while True:
        cursor.execute("SELECT id FROM doctors WHERE doctor_id = ?", (doc_id,))
        if not cursor.fetchone():
            break
        doc_id = generate_doctor_id()

    p_hash = hash_password(password)

    cursor.execute("""
        INSERT INTO doctors (doctor_id, full_name, specialization, license_number, email, phone_number, password_hash, preferred_language)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (doc_id, full_name.strip(), specialization.strip() or "General Medicine", license_number.strip(), clean_email, phone_number.strip(), p_hash, preferred_language.strip()))

    conn.commit()
    conn.close()
    return doc_id


def authenticate_doctor(id_or_email: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate doctor using Doctor ID / Email and password."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    query_val = id_or_email.strip().lower()

    cursor.execute("""
        SELECT * FROM doctors 
        WHERE LOWER(doctor_id) = ? OR LOWER(email) = ?
    """, (query_val, query_val))
    rows = cursor.fetchall()
    conn.close()

    for r in rows:
        d = dict(r)
        if verify_password(password, d.get("password_hash", "")):
            return d

    return None


def get_doctor_by_id(doctor_id: str) -> Optional[Dict[str, Any]]:
    """Fetch doctor details by doctor_id."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors WHERE doctor_id = ?", (doctor_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_doctors() -> List[Dict[str, Any]]:
    """Return all registered doctors (without password hashes)."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT doctor_id, full_name, specialization, license_number, email, phone_number, preferred_language, created_at
        FROM doctors
        ORDER BY id ASC
    """)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def update_doctor_profile(doctor_id: str, full_name: str, specialization: str,
                          license_number: str, phone_number: str,
                          preferred_language: str = "English", new_password: str = "") -> bool:
    """Update doctor profile information and optional password."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    if new_password:
        p_hash = hash_password(new_password)
        cursor.execute("""
            UPDATE doctors
            SET full_name = ?, specialization = ?, license_number = ?, phone_number = ?, preferred_language = ?, password_hash = ?
            WHERE doctor_id = ?
        """, (full_name.strip(), specialization.strip() or "General Medicine", license_number.strip(), phone_number.strip(), preferred_language.strip(), p_hash, doctor_id.strip()))
    else:
        cursor.execute("""
            UPDATE doctors
            SET full_name = ?, specialization = ?, license_number = ?, phone_number = ?, preferred_language = ?
            WHERE doctor_id = ?
        """, (full_name.strip(), specialization.strip() or "General Medicine", license_number.strip(), phone_number.strip(), preferred_language.strip(), doctor_id.strip()))
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


# ------------------------------------------------------------------------------
# CONSULTATION & TRIAGE OPERATIONS
# ------------------------------------------------------------------------------

def create_consultation(patient_id: str, symptoms_text: str, detected_symptoms: str, 
                        triage_priority: str, triage_confidence: float,
                        input_method: str = "text", triage_metadata: Optional[Dict[str, Any]] = None,
                        kiosk_arrival: Optional[str] = None, registration_done: Optional[str] = None,
                        symptoms_submitted: Optional[str] = None, triage_done: Optional[str] = None,
                        is_demo: bool = False) -> str:
    """Create a new consultation with timing logs and triage results."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    consultation_id = generate_consultation_id()
    while True:
        cursor.execute("SELECT id FROM consultations WHERE consultation_id = ?", (consultation_id,))
        if not cursor.fetchone():
            break
        consultation_id = generate_consultation_id()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    arr_time = kiosk_arrival or now_str
    reg_time = registration_done or now_str
    sym_time = symptoms_submitted or now_str
    trg_time = triage_done or now_str

    # Insert into consultations
    cursor.execute("""
        INSERT INTO consultations (
            consultation_id, patient_id, symptoms_text, detected_symptoms, 
            triage_priority, triage_confidence, consultation_status,
            kiosk_arrival, registration_done, symptoms_submitted, triage_done, is_demo
        ) VALUES (?, ?, ?, ?, ?, ?, 'Waiting for doctor consultation', ?, ?, ?, ?, ?)
    """, (
        consultation_id,
        patient_id,
        symptoms_text,
        detected_symptoms,
        triage_priority,
        float(triage_confidence),
        arr_time,
        reg_time,
        sym_time,
        trg_time,
        1 if is_demo else 0
    ))

    # Insert into symptom_records
    cursor.execute("""
        INSERT INTO symptom_records (
            consultation_id, patient_id, raw_symptom_text, input_method, detected_symptoms_json
        ) VALUES (?, ?, ?, ?, ?)
    """, (consultation_id, patient_id, symptoms_text, input_method, json.dumps(detected_symptoms.split(", ") if detected_symptoms else [])))

    # Insert into triage_results if metadata is provided
    if triage_metadata:
        cursor.execute("""
            INSERT INTO triage_results (
                consultation_id, patient_id, predicted_priority, confidence_score,
                feature_vector_json, probabilities_json, explanation, is_emergency
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            consultation_id,
            patient_id,
            triage_priority,
            float(triage_confidence),
            json.dumps(triage_metadata.get("feature_vector", {})),
            json.dumps(triage_metadata.get("probabilities", {})),
            triage_metadata.get("explanation", ""),
            1 if triage_metadata.get("is_emergency", False) else 0
        ))

    conn.commit()
    conn.close()
    return consultation_id


def get_consultation_by_id(consultation_id: str) -> Optional[Dict[str, Any]]:
    """Fetch consultation details with patient and doctor information."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            c.*, 
            p.full_name as patient_name, 
            p.age, 
            p.gender, 
            p.phone_number, 
            p.preferred_language, 
            p.location,
            d.full_name as doctor_name,
            d.specialization as doctor_specialization
        FROM consultations c
        JOIN patients p ON c.patient_id = p.patient_id
        LEFT JOIN doctors d ON c.doctor_id = d.doctor_id
        WHERE c.consultation_id = ?
    """, (consultation_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_consultations() -> List[Dict[str, Any]]:
    """Retrieve all consultations ordered by clinical priority (Urgent first) and recency."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            c.*,
            p.full_name as patient_name,
            p.age,
            p.gender,
            p.phone_number,
            p.preferred_language,
            p.location,
            d.full_name as doctor_name
        FROM consultations c
        JOIN patients p ON c.patient_id = p.patient_id
        LEFT JOIN doctors d ON c.doctor_id = d.doctor_id
        ORDER BY 
            CASE c.triage_priority
                WHEN 'Urgent Attention' THEN 1
                WHEN 'High Priority' THEN 2
                WHEN 'Moderate Priority' THEN 3
                WHEN 'Low Priority' THEN 4
                ELSE 5
            END ASC,
            c.id DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_consultation_status(consultation_id: str, new_status: str, doctor_id: Optional[str] = None):
    """Update consultation state and record timestamps."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Fetch existing to check consultation_started
    cursor.execute("SELECT consultation_started, completed_at FROM consultations WHERE consultation_id = ?", (consultation_id,))
    row = cursor.fetchone()
    c_started = row[0] if row else None
    c_completed = row[1] if row else None

    if new_status == "Under consultation" and not c_started:
        c_started = now
    if new_status == "Completed" and not c_completed:
        c_completed = now

    if doctor_id:
        cursor.execute("""
            UPDATE consultations
            SET consultation_status = ?, doctor_id = ?, updated_at = ?, consultation_started = COALESCE(consultation_started, ?), completed_at = COALESCE(completed_at, ?)
            WHERE consultation_id = ?
        """, (new_status, doctor_id, now, c_started, c_completed, consultation_id))
    else:
        cursor.execute("""
            UPDATE consultations
            SET consultation_status = ?, updated_at = ?, consultation_started = COALESCE(consultation_started, ?), completed_at = COALESCE(completed_at, ?)
            WHERE consultation_id = ?
        """, (new_status, now, c_started, c_completed, consultation_id))
        
    conn.commit()
    conn.close()


def update_doctor_notes(consultation_id: str, notes: str, chief_complaint: str = "",
                        observations: str = "", advice: str = "", followup: str = ""):
    """Save doctor clinical notes and structured observations."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        UPDATE consultations
        SET 
            doctor_notes = ?,
            chief_complaint = ?,
            doctor_observations = ?,
            doctor_advice = ?,
            follow_up_recommendation = ?,
            updated_at = ?
        WHERE consultation_id = ?
    """, (notes, chief_complaint, observations, advice, followup, now, consultation_id))
    conn.commit()
    conn.close()


# ------------------------------------------------------------------------------
# PRESCRIPTIONS & ELECTRONIC HEALTH RECORDS (EHR)
# ------------------------------------------------------------------------------

def create_prescription(consultation_id: str, patient_id: str, doctor_id: str, 
                        medicines: List[Dict[str, str]], general_notes: str = "") -> str:
    """Create a digital prescription record with multiple medicine items."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    prescription_id = generate_prescription_id()
    while True:
        cursor.execute("SELECT id FROM prescriptions WHERE prescription_id = ?", (prescription_id,))
        if not cursor.fetchone():
            break
        prescription_id = generate_prescription_id()

    # Insert Prescription header
    cursor.execute("""
        INSERT INTO prescriptions (prescription_id, consultation_id, patient_id, doctor_id, general_notes)
        VALUES (?, ?, ?, ?, ?)
    """, (prescription_id, consultation_id, patient_id, doctor_id, general_notes))

    # Insert Prescription items
    for med in medicines:
        med_name = med.get("medicine_name", "").strip()
        if not med_name:
            continue
        cursor.execute("""
            INSERT INTO prescription_items (prescription_id, medicine_name, dosage, frequency, duration, instructions)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            prescription_id,
            med_name,
            med.get("dosage", "1 tab").strip(),
            med.get("frequency", "Once daily").strip(),
            med.get("duration", "3 days").strip(),
            med.get("instructions", "").strip()
        ))

    # Mark consultation as completed and set completed_at
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        UPDATE consultations 
        SET consultation_status = 'Completed', completed_at = ?, updated_at = ?
        WHERE consultation_id = ?
    """, (now, now, consultation_id))

    conn.commit()
    conn.close()
    return prescription_id


def get_prescription_by_consultation_id(consultation_id: str) -> Optional[Dict[str, Any]]:
    """Get prescription details for a given consultation."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT pr.*, d.full_name as doctor_name, d.specialization, d.license_number
        FROM prescriptions pr
        LEFT JOIN doctors d ON pr.doctor_id = d.doctor_id
        WHERE pr.consultation_id = ?
        ORDER BY pr.id DESC LIMIT 1
    """, (consultation_id.strip(),))
    p_row = cursor.fetchone()
    if not p_row:
        conn.close()
        return None

    rx = dict(p_row)
    cursor.execute("""
        SELECT * FROM prescription_items WHERE prescription_id = ?
    """, (rx["prescription_id"],))
    rx["items"] = [dict(r) for r in cursor.fetchall()]
    rx["medication_items"] = rx["items"]
    conn.close()
    return rx


def get_patient_ehr(patient_id: str) -> Dict[str, Any]:
    """Retrieve full Electronic Health Record (EHR) timeline for a patient."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id.strip(),))
    p_row = cursor.fetchone()
    if not p_row:
        conn.close()
        return {}
    
    patient = dict(p_row)

    cursor.execute("""
        SELECT c.*, d.full_name as doctor_name, d.specialization as doctor_specialization
        FROM consultations c
        LEFT JOIN doctors d ON c.doctor_id = d.doctor_id
        WHERE c.patient_id = ?
        ORDER BY c.created_at DESC
    """, (patient_id.strip(),))
    consultations = [dict(r) for r in cursor.fetchall()]

    for cns in consultations:
        cursor.execute("""
            SELECT pr.*, d.full_name as doctor_name, d.specialization
            FROM prescriptions pr
            LEFT JOIN doctors d ON pr.doctor_id = d.doctor_id
            WHERE pr.consultation_id = ?
        """, (cns["consultation_id"],))
        pr_row = cursor.fetchone()
        if pr_row:
            pr_dict = dict(pr_row)
            cursor.execute("SELECT * FROM prescription_items WHERE prescription_id = ?", (pr_dict["prescription_id"],))
            pr_dict["items"] = [dict(i) for i in cursor.fetchall()]
            pr_dict["medication_items"] = pr_dict["items"]
            cns["prescription"] = pr_dict
        else:
            cns["prescription"] = None

    conn.close()
    return {
        "patient": patient,
        "total_consultations": len(consultations),
        "consultations": consultations
    }


def get_queue_summary_stats() -> Dict[str, int]:
    """Get dashboard summary metrics."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM patients")
    total_patients = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM consultations WHERE consultation_status = 'Waiting for doctor consultation'")
    waiting = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM consultations WHERE consultation_status = 'Under consultation'")
    in_progress = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM consultations WHERE triage_priority = 'Urgent Attention' AND consultation_status != 'Completed'")
    urgent = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM consultations WHERE consultation_status = 'Completed'")
    completed = cursor.fetchone()[0]

    conn.close()
    return {
        "total_patients": total_patients,
        "waiting": waiting,
        "in_progress": in_progress,
        "urgent_pending": urgent,
        "completed": completed
    }


def get_timing_logs(include_demo: bool = False) -> List[Dict[str, Any]]:
    """
    Retrieve real timing records for export and empirical pilot analysis.
    Filters out demo records (is_demo=1) when include_demo is False.
    """
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    demo_filter = "" if include_demo else "WHERE c.is_demo = 0 OR c.is_demo IS NULL"
    query = f"""
        SELECT 
            c.consultation_id,
            c.patient_id,
            c.doctor_id,
            c.triage_priority,
            c.triage_confidence,
            c.consultation_status,
            c.kiosk_arrival,
            c.registration_done,
            c.symptoms_submitted,
            c.triage_done,
            c.consultation_started,
            c.completed_at,
            c.is_demo,
            c.created_at
        FROM consultations c
        {demo_filter}
        ORDER BY c.id ASC
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_triage_result_by_consultation_id(consultation_id: str) -> Optional[Dict[str, Any]]:
    """Fetch stored triage metadata for a consultation."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM triage_results
        WHERE consultation_id = ?
        ORDER BY id DESC LIMIT 1
    """, (consultation_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    data = dict(row)
    try:
        data["feature_vector"] = json.loads(data.get("feature_vector_json") or "{}")
    except Exception:
        data["feature_vector"] = {}
    try:
        data["probabilities"] = json.loads(data.get("probabilities_json") or "{}")
    except Exception:
        data["probabilities"] = {}
    data["is_emergency"] = bool(data.get("is_emergency", False))
    return data


# ------------------------------------------------------------------------------
# APPOINTMENT BOOKING & MANAGEMENT
# ------------------------------------------------------------------------------

def generate_appointment_id() -> str:
    """Generate unique appointment identifier in APT-YYYY-XXXX format."""
    year = datetime.now().year
    random_digits = "".join(random.choices(string.digits, k=4))
    return f"APT-{year}-{random_digits}"


def create_appointment(patient_id: str, doctor_id: str, appointment_date: str,
                       appointment_time: str, consultation_mode: str = "Video Consultation",
                       reason: str = "") -> str:
    """Book a new patient appointment, preventing double-booked active slots."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    clean_pid = patient_id.strip()
    clean_did = doctor_id.strip()
    clean_date = appointment_date.strip()
    clean_time = appointment_time.strip()

    # Verify patient and doctor exist
    cursor.execute("SELECT id FROM patients WHERE patient_id = ?", (clean_pid,))
    if not cursor.fetchone():
        conn.close()
        raise ValueError("Patient account not found.")

    cursor.execute("SELECT id FROM doctors WHERE doctor_id = ?", (clean_did,))
    if not cursor.fetchone():
        conn.close()
        raise ValueError("Selected doctor not found.")

    # Prevent duplicate active booking for same doctor, date, and time slot
    cursor.execute("""
        SELECT appointment_id FROM appointments
        WHERE doctor_id = ? AND appointment_date = ? AND appointment_time = ? AND status != 'Cancelled'
    """, (clean_did, clean_date, clean_time))
    if cursor.fetchone():
        conn.close()
        raise ValueError("This doctor already has an appointment booked for that date and time slot.")

    # Prevent same patient booking identical active slot
    cursor.execute("""
        SELECT appointment_id FROM appointments
        WHERE patient_id = ? AND appointment_date = ? AND appointment_time = ? AND status != 'Cancelled'
    """, (clean_pid, clean_date, clean_time))
    if cursor.fetchone():
        conn.close()
        raise ValueError("You already have an appointment booked at this date and time.")

    appointment_id = generate_appointment_id()
    while True:
        cursor.execute("SELECT id FROM appointments WHERE appointment_id = ?", (appointment_id,))
        if not cursor.fetchone():
            break
        appointment_id = generate_appointment_id()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO appointments (
            appointment_id, patient_id, doctor_id, appointment_date, appointment_time,
            consultation_mode, reason, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Scheduled', ?, ?)
    """, (
        appointment_id, clean_pid, clean_did, clean_date, clean_time,
        consultation_mode.strip() or "Video Consultation", reason.strip(), now_str, now_str
    ))

    conn.commit()
    conn.close()
    return appointment_id


def get_appointment_by_id(appointment_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a single appointment with patient and doctor details."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.*, p.full_name as patient_name, p.phone_number as patient_phone,
               d.full_name as doctor_name, d.specialization as doctor_specialization
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.appointment_id = ?
    """, (appointment_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_patient_appointments(patient_id: str) -> List[Dict[str, Any]]:
    """List appointments for a patient ordered by date/time."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.*, d.full_name as doctor_name, d.specialization as doctor_specialization
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.patient_id = ?
        ORDER BY a.appointment_date DESC, a.appointment_time DESC, a.id DESC
    """, (patient_id.strip(),))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def get_doctor_appointments(doctor_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """List appointments for a doctor (or all doctors if omitted)."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    if doctor_id:
        cursor.execute("""
            SELECT a.*, p.full_name as patient_name, p.age as patient_age, p.gender as patient_gender,
                   p.phone_number as patient_phone, d.full_name as doctor_name
            FROM appointments a
            JOIN patients p ON a.patient_id = p.patient_id
            JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE a.doctor_id = ?
            ORDER BY a.appointment_date ASC, a.appointment_time ASC, a.id DESC
        """, (doctor_id.strip(),))
    else:
        cursor.execute("""
            SELECT a.*, p.full_name as patient_name, p.age as patient_age, p.gender as patient_gender,
                   p.phone_number as patient_phone, d.full_name as doctor_name
            FROM appointments a
            JOIN patients p ON a.patient_id = p.patient_id
            JOIN doctors d ON a.doctor_id = d.doctor_id
            ORDER BY a.appointment_date ASC, a.appointment_time ASC, a.id DESC
        """)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def update_appointment_status(appointment_id: str, new_status: str,
                              notes: Optional[str] = None,
                              consultation_id: Optional[str] = None) -> bool:
    """Update appointment status (Scheduled, Confirmed, Completed, Cancelled)."""
    allowed = {"Scheduled", "Confirmed", "Completed", "Cancelled"}
    if new_status not in allowed:
        raise ValueError(f"Invalid appointment status: {new_status}")

    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if notes is not None and consultation_id is not None:
        cursor.execute("""
            UPDATE appointments
            SET status = ?, notes = ?, consultation_id = ?, updated_at = ?
            WHERE appointment_id = ?
        """, (new_status, notes, consultation_id, now_str, appointment_id.strip()))
    elif notes is not None:
        cursor.execute("""
            UPDATE appointments
            SET status = ?, notes = ?, updated_at = ?
            WHERE appointment_id = ?
        """, (new_status, notes, now_str, appointment_id.strip()))
    else:
        cursor.execute("""
            UPDATE appointments
            SET status = ?, updated_at = ?
            WHERE appointment_id = ?
        """, (new_status, now_str, appointment_id.strip()))
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated
