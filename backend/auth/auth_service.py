"""
Authentication and Authorization Service for AI-Assisted Telemedicine Kiosk.
Handles secure password hashing via Werkzeug, CSRF protection,
token validation, and role-based permissions.
"""

import os
import re
import secrets
import hashlib
from typing import Dict, Any, Optional, Tuple
from werkzeug.security import generate_password_hash, check_password_hash

def hash_password(password: str) -> str:
    """
    Generate secure salted password hash using Werkzeug (pbkdf2:sha256).
    """
    if not password:
        return ""
    return generate_password_hash(password, method="pbkdf2:sha256")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify plaintext password against stored hash.
    Supports Werkzeug salted hashes and backward-compatible legacy SHA-256 hashes.
    """
    if not plain_password or not hashed_password:
        return False

    # 1. Standard Werkzeug hash check (pbkdf2:sha256$... or scrypt$...)
    try:
        if check_password_hash(hashed_password, plain_password):
            return True
    except Exception:
        pass

    # 2. Legacy fallback for pre-seeded SHA-256 hex hashes (length 64)
    if len(hashed_password) == 64:
        legacy_hash = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
        if secrets.compare_digest(legacy_hash, hashed_password):
            return True

    return False


def validate_phone_number(phone: str) -> bool:
    """Validate 10-digit Indian mobile number."""
    if not phone:
        return False
    clean = re.sub(r"[^\d]", "", str(phone))
    return len(clean) == 10 and clean[0] in "6789"


def validate_patient_registration(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate patient registration inputs."""
    name = data.get("full_name", "").strip()
    if not name or len(name) < 2:
        return False, "Please enter a valid full name."
    
    try:
        age = int(data.get("age", 0))
        if age <= 0 or age > 125:
            return False, "Please enter a valid age between 1 and 125."
    except (ValueError, TypeError):
        return False, "Age must be a valid number."
    
    gender = data.get("gender", "").strip()
    if not gender or gender.startswith("--") or gender not in ["Male", "Female", "Other"]:
        return False, "Please select a valid gender (Male, Female, Other)."
    
    phone = data.get("phone_number", "").strip()
    if not validate_phone_number(phone):
        return False, "Please enter a valid 10-digit mobile number starting with 6, 7, 8, or 9."
    
    password = data.get("password", "")
    if password and len(password) < 4:
        return False, "Password must be at least 4 characters long."

    return True, None


def validate_doctor_registration(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate doctor registration inputs."""
    name = data.get("full_name", "").strip()
    if not name or len(name) < 2:
        return False, "Doctor full name is required."
    
    email = data.get("email", "").strip()
    email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    if not email or not re.match(email_regex, email):
        return False, "A valid official email address is required."
    
    phone = data.get("phone_number", "").strip()
    clean_phone = re.sub(r"[^\d]", "", phone)
    if not clean_phone or len(clean_phone) < 10:
        return False, "A valid 10-digit phone number is required."
    
    password = data.get("password", "")
    if not password or len(password) < 6:
        return False, "Doctor password must be at least 6 characters long."
    
    return True, None


def validate_patient_profile_update(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate patient profile update inputs."""
    name = str(data.get("full_name", "")).strip()
    if not name or len(name) < 2:
        return False, "Please enter a valid full name."

    try:
        age = int(data.get("age", 0))
        if age <= 0 or age > 125:
            return False, "Please enter a valid age between 1 and 125."
    except (ValueError, TypeError):
        return False, "Age must be a valid number."

    gender = str(data.get("gender", "")).strip()
    if gender not in ["Male", "Female", "Other"]:
        return False, "Please select a valid gender (Male, Female, Other)."

    email = str(data.get("email", "")).strip()
    if email:
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_regex, email):
            return False, "Please enter a valid email address."

    new_password = str(data.get("new_password", ""))
    if new_password and len(new_password) < 4:
        return False, "New password must be at least 4 characters long."

    return True, None


def validate_doctor_profile_update(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate doctor profile update inputs."""
    name = str(data.get("full_name", "")).strip()
    if not name or len(name) < 2:
        return False, "Doctor full name is required."

    phone = str(data.get("phone_number", "")).strip()
    clean_phone = re.sub(r"[^\d]", "", phone)
    if not clean_phone or len(clean_phone) < 10:
        return False, "A valid 10-digit phone number is required."

    new_password = str(data.get("new_password", ""))
    if new_password and len(new_password) < 6:
        return False, "New password must be at least 6 characters long."

    return True, None


def validate_appointment_input(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate appointment booking fields."""
    from datetime import date
    doctor_id = str(data.get("doctor_id", "")).strip()
    appt_date = str(data.get("appointment_date", "")).strip()
    appt_time = str(data.get("appointment_time", "")).strip()

    if not doctor_id:
        return False, "Please select a doctor."
    if not appt_date:
        return False, "Please select an appointment date."
    try:
        parsed_date = date.fromisoformat(appt_date)
        if parsed_date < date.today():
            return False, "Appointment date cannot be in the past."
    except ValueError:
        return False, "Invalid appointment date format (YYYY-MM-DD)."

    if not appt_time:
        return False, "Please select an appointment time slot."

    return True, None


# Lightweight CSRF Token Generator and Validator
def generate_csrf_token() -> str:
    """Generate a cryptographically secure random token for CSRF protection."""
    return secrets.token_hex(32)


def validate_csrf_token(session_token: Optional[str], submitted_token: Optional[str]) -> bool:
    """Validate that the submitted CSRF token matches the session token."""
    if not session_token or not submitted_token:
        return False
    return secrets.compare_digest(session_token, submitted_token)
