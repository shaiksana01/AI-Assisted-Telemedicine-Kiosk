#!/usr/bin/env python3
"""
AI-Assisted Telemedicine Kiosk: A Multilingual and Voice-Enabled Healthcare System for Rural India
================================================================================
Flask Web Application Entrypoint.
Serves responsive HTML/CSS/JS frontend alongside REST API endpoints.
Features:
  - Multilingual localization (English, Hindi, Kannada, Telugu)
  - Role-Based Access Control (RBAC) & CSRF Protection
  - OpenAI Whisper STT with local faster-whisper fallback
  - OpenAI TTS with browser SpeechSynthesis fallback
  - Supervised Random Forest Triage with Red-Flag Safety Override
  - Encrypted WebRTC Video Consultations with STUN/TURN signaling
  - Longitudinal EHR, Digital Prescriptions, and Real-World Pilot Timing Measurement
"""

import os
import sys
import json
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
    make_response,
    send_file,
    abort
)
from flask_cors import CORS
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Database and ML modules
import database.database as db
from ml.predict import (
    predict_triage_priority,
    extract_symptoms_from_text,
    load_triage_model,
    SYMPTOM_DISPLAY_NAMES,
    SYMPTOM_COLUMNS
)
from utils.translations import get_text, get_available_languages, get_language_code, get_language_name
from backend.services.ehr_service import get_complete_patient_history
from backend.services.prescription_service import generate_prescription_html
from backend.auth.auth_service import (
    validate_patient_registration,
    validate_doctor_registration,
    validate_patient_profile_update,
    validate_doctor_profile_update,
    validate_appointment_input,
)
from scripts.export_timing import compute_timing_metrics

# Initialize Relational Database Schema
db.init_db()

# Flask Application Factory
app = Flask(__name__, template_folder="templates", static_folder="static")

# Security Configuration
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "telemedicine-kiosk-secret-key-2026")
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=15)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max upload limit

# Enable CORS for API requests
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Register API Blueprints
from backend.routes.auth_routes import auth_bp
from backend.routes.patient_routes import patient_bp
from backend.routes.doctor_routes import doctor_bp
from backend.routes.triage_routes import triage_bp
from backend.routes.consultation_routes import consultation_bp
from backend.routes.prescription_routes import prescription_bp
from backend.routes.speech_routes import speech_bp
from backend.routes.webrtc_routes import webrtc_bp
from backend.routes.appointment_routes import appointment_bp

app.register_blueprint(auth_bp)
app.register_blueprint(patient_bp)
app.register_blueprint(doctor_bp)
app.register_blueprint(triage_bp)
app.register_blueprint(consultation_bp)
app.register_blueprint(prescription_bp)
app.register_blueprint(speech_bp)
app.register_blueprint(webrtc_bp)
app.register_blueprint(appointment_bp)


# ------------------------------------------------------------------------------
# SECURITY HOOKS: CSRF PROTECTION, TIMING, & SESSION LIFETIME
# ------------------------------------------------------------------------------

@app.before_request
def security_and_timing_gate():
    # 1. Initialize session timing marker if not present
    if "kiosk_arrival" not in session:
        session["kiosk_arrival"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 2. Ensure CSRF token exists in session
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    # 3. Enforce CSRF protection for HTML form submissions
    if request.method == "POST":
        # Allow REST API routes to authenticate via token or CORS
        if request.path.startswith("/api/"):
            return None

        # Verify CSRF token for web forms
        if not app.testing:
            token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not token or not secrets.compare_digest(token, session.get("csrf_token", "")):
                flash("Security check failed: Invalid or missing CSRF token. Please try again.", "error")
                return redirect(request.referrer or url_for("index"))


# Context processor for Jinja templates
@app.context_processor
def inject_global_template_vars():
    current_lang = get_language_name(session.get("language", "English"))
    return {
        "current_lang": current_lang,
        "lang_code": get_language_code(current_lang),
        "available_languages": get_available_languages(),
        "get_text": get_text,
        "csrf_token": session.get("csrf_token", ""),
        "now": datetime.now(timezone.utc)
    }


# ------------------------------------------------------------------------------
# ROLE-BASED ACCESS CONTROL (RBAC) DECORATORS
# ------------------------------------------------------------------------------

def login_required(role=None):
    """Decorator to enforce authentication and role isolation."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if role == "doctor":
                if not session.get("doctor_id"):
                    flash("Access restricted. Please log in with a doctor account.", "error")
                    return redirect(url_for("doctor_login"))
            elif role == "patient":
                if not session.get("patient_id"):
                    flash("Please register or log in to continue.", "error")
                    return redirect(url_for("patient_login"))
            else:
                if not session.get("patient_id") and not session.get("doctor_id"):
                    flash("Please log in to access this page.", "error")
                    return redirect(url_for("index"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# ------------------------------------------------------------------------------
# 1. CORE PUBLIC & MULTILINGUAL ROUTES
# ------------------------------------------------------------------------------

@app.route("/demo/auth-session/<role>/<user_id>")
def demo_auth_session(role, user_id):
    """Local helper route to establish authenticated session for verification screenshots."""
    if request.remote_addr not in ["127.0.0.1", "::1", "localhost"]:
        abort(403)
    if role == "doctor":
        doc = db.get_doctor_by_id(user_id)
        session["doctor_id"] = user_id
        session["doctor_name"] = doc["full_name"] if doc else "Dr. Arvind Sharma"
        session["role"] = "doctor"
        return redirect(request.args.get("next", url_for("doctor_dashboard")))
    elif role == "patient":
        pat = db.get_patient_by_id(user_id)
        session["patient_id"] = user_id
        session["patient_name"] = pat["full_name"] if pat else "Patient"
        session["role"] = "patient"
        session["language"] = pat.get("preferred_language", "English") if pat else "English"
        return redirect(request.args.get("next", url_for("patient_dashboard")))
    abort(400)

@app.route("/")
def index():
    return render_template("index.html", active_page="home")


@app.route("/select-language", methods=["GET"])
def select_language():
    """Dedicated Language Selection First screen (Requirement A)."""
    return render_template("select_language.html", active_page="select_language")


@app.route("/set-language", methods=["POST"])
def set_language():
    lang = request.form.get("language", "English")
    canonical_lang = get_language_name(lang)
    session["language"] = canonical_lang
    session["lang_code"] = get_language_code(canonical_lang)

    # If patient is currently logged in, sync language preference to database
    pid = session.get("patient_id")
    if pid:
        db.update_patient_preferred_language(pid, canonical_lang)

    return redirect(request.referrer or url_for("index"))


@app.route("/about")
def about():
    return render_template("about.html", active_page="about")


@app.route("/help")
def help_page():
    return render_template("help.html", active_page="help")


@app.route("/logout")
def logout():
    chosen_lang = session.get("language", "English")
    reason = request.args.get("reason", "")
    session.clear()
    session["language"] = chosen_lang  # preserve language choice on public kiosk
    if reason == "timeout":
        flash("Your session was ended due to inactivity for security. Please begin again.", "info")
    else:
        flash("You have been logged out successfully.", "info")
    return redirect(url_for("index"))


# ------------------------------------------------------------------------------
# 2. PATIENT FLOW (REGISTRATION, SYMPTOMS, TRIAGE, WAITING ROOM, EHR)
# ------------------------------------------------------------------------------

@app.route("/patient/login", methods=["GET", "POST"])
def patient_login():
    if request.method == "POST":
        phone = request.form.get("phone_number", "").strip()
        pwd = request.form.get("password", "")
        patient = db.authenticate_patient(phone, pwd)
        if patient:
            session["patient_id"] = patient["patient_id"]
            session["patient_name"] = patient["full_name"]
            session["registration_done"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            session_lang = session.get("language")
            if session_lang:
                active_lang = get_language_name(session_lang)
                session["language"] = active_lang
                db.update_patient_preferred_language(patient["patient_id"], active_lang)
            else:
                db_lang = get_language_name(patient.get("preferred_language", "English"))
                session["language"] = db_lang

            flash(f"Welcome back, {patient['full_name']}!", "success")
            return redirect(url_for("patient_dashboard"))
        else:
            flash("Invalid phone number or password. Please try again.", "error")
    return render_template("patient_login.html", active_page="patient_login")


@app.route("/patient/register", methods=["GET", "POST"])
def patient_register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        age = request.form.get("age", "").strip()
        gender = request.form.get("gender", "Male").strip()
        phone = request.form.get("phone_number", "").strip()
        location = request.form.get("location", "").strip()
        email = request.form.get("email", "").strip()
        form_lang = request.form.get("preferred_language")
        lang = get_language_name(form_lang if form_lang else session.get("language", "English"))
        pwd = request.form.get("password", "")

        is_valid, err = validate_patient_registration({
            "full_name": name,
            "age": age,
            "gender": gender,
            "phone_number": phone,
            "password": pwd
        })
        if not is_valid:
            flash(err, "error")
        else:
            try:
                pid = db.register_patient_account(
                    full_name=name,
                    age=int(age),
                    gender=gender,
                    phone_number=phone,
                    preferred_language=lang,
                    location=location,
                    password=pwd,
                    email=email
                )
                session["patient_id"] = pid
                session["patient_name"] = name
                session["language"] = lang
                session["lang_code"] = get_language_code(lang)
                session["registration_done"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                flash(f"Registration successful! Your Patient Token ID is {pid}.", "success")
                return redirect(url_for("patient_dashboard"))
            except ValueError as e:
                flash(str(e), "error")

    return render_template("patient_register.html", active_page="patient_register")


@app.route("/patient/dashboard")
@login_required(role="patient")
def patient_dashboard():
    pid = session.get("patient_id")
    patient = db.get_patient_by_id(pid)
    if not patient:
        session.clear()
        return redirect(url_for("patient_login"))

    active_lang = get_language_name(session.get("language") or patient.get("preferred_language", "English"))
    session["language"] = active_lang
    session["lang_code"] = get_language_code(active_lang)
    patient["preferred_language"] = active_lang

    appointments = db.get_patient_appointments(pid)
    ehr = get_complete_patient_history(pid)
    recent_consultations = ehr.get("consultations", [])[:5] if ehr else []

    return render_template(
        "patient_dashboard.html",
        patient=patient,
        appointments=appointments,
        recent_consultations=recent_consultations,
        active_page="patient_dashboard"
    )


@app.route("/patient/profile", methods=["GET", "POST"])
@login_required(role="patient")
def patient_profile():
    pid = session.get("patient_id")
    patient = db.get_patient_by_id(pid)
    if not patient:
        session.clear()
        return redirect(url_for("patient_login"))

    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        age = request.form.get("age", "").strip()
        gender = request.form.get("gender", "Male").strip()
        location = request.form.get("location", "").strip()
        email = request.form.get("email", "").strip()
        lang = get_language_name(request.form.get("preferred_language", patient.get("preferred_language", "English")))
        new_pwd = request.form.get("new_password", "")

        is_valid, err = validate_patient_profile_update({
            "full_name": name,
            "age": age,
            "gender": gender,
            "email": email,
            "new_password": new_pwd
        })
        if not is_valid:
            flash(err, "error")
        else:
            db.update_patient_profile(
                patient_id=pid,
                full_name=name,
                age=int(age),
                gender=gender,
                location=location,
                preferred_language=lang,
                email=email,
                new_password=new_pwd
            )
            session["patient_name"] = name
            session["language"] = lang
            session["lang_code"] = get_language_code(lang)
            flash("Patient profile updated successfully.", "success")
            return redirect(url_for("patient_profile"))

    return render_template("patient_profile.html", patient=patient, active_page="patient_profile")


@app.route("/patient/appointments", methods=["GET", "POST"])
@login_required(role="patient")
def patient_appointments():
    pid = session.get("patient_id")
    patient = db.get_patient_by_id(pid)
    if not patient:
        session.clear()
        return redirect(url_for("patient_login"))

    doctors = db.get_all_doctors()

    if request.method == "POST":
        doctor_id = request.form.get("doctor_id", "").strip()
        appt_date = request.form.get("appointment_date", "").strip()
        appt_time = request.form.get("appointment_time", "").strip()
        mode = request.form.get("consultation_mode", "Video Consultation").strip()
        reason = request.form.get("reason", "").strip()

        is_valid, err = validate_appointment_input({
            "doctor_id": doctor_id,
            "appointment_date": appt_date,
            "appointment_time": appt_time
        })
        if not is_valid:
            flash(err, "error")
        else:
            try:
                appt_id = db.create_appointment(
                    patient_id=pid,
                    doctor_id=doctor_id,
                    appointment_date=appt_date,
                    appointment_time=appt_time,
                    consultation_mode=mode,
                    reason=reason
                )
                flash(f"Appointment {appt_id} booked successfully for {appt_date} at {appt_time}!", "success")
                return redirect(url_for("patient_appointments"))
            except ValueError as e:
                flash(str(e), "error")

    appointments = db.get_patient_appointments(pid)
    return render_template(
        "patient_appointments.html",
        patient=patient,
        doctors=doctors,
        appointments=appointments,
        today_str=datetime.now().strftime("%Y-%m-%d"),
        active_page="patient_appointments"
    )


@app.route("/patient/appointments/<appointment_id>/cancel", methods=["POST"])
@login_required(role="patient")
def cancel_patient_appointment(appointment_id):
    pid = session.get("patient_id")
    appt = db.get_appointment_by_id(appointment_id)
    if not appt or appt["patient_id"] != pid:
        flash("Access Denied: Appointment not found.", "error")
        return redirect(url_for("patient_appointments"))

    if appt.get("status") == "Completed":
        flash("Completed appointments cannot be cancelled.", "error")
    else:
        db.update_appointment_status(appointment_id, "Cancelled")
        flash(f"Appointment {appointment_id} has been cancelled.", "info")
    return redirect(url_for("patient_appointments"))


@app.route("/symptoms", methods=["GET", "POST"])
@login_required(role="patient")
def symptoms():
    pid = session.get("patient_id")
    patient = db.get_patient_by_id(pid)

    if request.method == "POST":
        symptom_text = request.form.get("symptom_text", "").strip()
        age_group = request.form.get("age_group")
        symptom_duration = request.form.get("symptom_duration")
        severity = request.form.get("severity")
        input_method = request.form.get("input_method", "text").strip() or "text"

        if not symptom_text:
            flash("Please enter or record your symptoms to continue.", "error")
            return render_template("symptoms.html", patient=patient)

        # Precise timing logs for pilot research
        sym_submitted = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Run preliminary triage prediction with v1 features and rule-based safety override
        prediction = predict_triage_priority(
            symptom_text=symptom_text,
            age_group=age_group,
            symptom_duration=symptom_duration,
            severity=severity
        )
        detected_str = ", ".join(prediction.get("detected_symptoms", []))
        trg_done = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Save consultation in relational database with real timing timestamps
        cid = db.create_consultation(
            patient_id=pid,
            symptoms_text=symptom_text,
            detected_symptoms=detected_str,
            triage_priority=prediction["predicted_priority"],
            triage_confidence=prediction["confidence_score"],
            input_method=input_method,
            triage_metadata=prediction,
            kiosk_arrival=session.get("kiosk_arrival"),
            registration_done=session.get("registration_done"),
            symptoms_submitted=sym_submitted,
            triage_done=trg_done,
            is_demo=False
        )
        return redirect(url_for("triage_result", consultation_id=cid))

    return render_template("symptoms.html", patient=patient)


@app.route("/triage/<consultation_id>")
@login_required(role="patient")
def triage_result(consultation_id):
    cns = db.get_consultation_by_id(consultation_id)
    if not cns or cns["patient_id"] != session.get("patient_id"):
        flash("Consultation record not found or unauthorized.", "error")
        return redirect(url_for("patient_dashboard"))

    # Use stored triage metadata when available, supplemented with display prediction
    prediction = predict_triage_priority(cns["symptoms_text"])
    stored_triage = db.get_triage_result_by_consultation_id(consultation_id)
    if stored_triage:
        prediction["predicted_priority"] = stored_triage.get("predicted_priority") or prediction["predicted_priority"]
        prediction["confidence_score"] = stored_triage.get("confidence_score") or prediction["confidence_score"]
        prediction["explanation"] = stored_triage.get("explanation") or prediction["explanation"]
        prediction["is_emergency"] = stored_triage.get("is_emergency", prediction["is_emergency"])
    return render_template("triage_result.html", consultation_id=consultation_id, consultation=cns, triage=prediction)


@app.route("/waiting-room/<consultation_id>")
@login_required(role="patient")
def waiting_room(consultation_id):
    cns = db.get_consultation_by_id(consultation_id)
    if not cns or cns["patient_id"] != session.get("patient_id"):
        flash("Consultation not found or unauthorized.", "error")
        return redirect(url_for("patient_dashboard"))

    rx = db.get_prescription_by_consultation_id(consultation_id)
    return render_template("waiting_room.html", consultation=cns, prescription=rx)


@app.route("/patient/<patient_id>/ehr")
def health_record(patient_id):
    """
    Electronic Health Record timeline.
    Security Isolation: Only accessible by the patient themselves OR an attending doctor.
    """
    logged_patient = session.get("patient_id")
    logged_doctor = session.get("doctor_id")

    if not logged_doctor and logged_patient != patient_id:
        flash("Access Denied: You are only authorized to view your own health records.", "error")
        return redirect(url_for("patient_dashboard" if logged_patient else "patient_login"))

    ehr_data = get_complete_patient_history(patient_id)
    if not ehr_data or not ehr_data.get("patient"):
        flash("No health records found for this patient.", "error")
        return redirect(url_for("index"))

    return render_template("health_record.html", patient=ehr_data["patient"], consultations=ehr_data.get("consultations", []))


# ------------------------------------------------------------------------------
# 3. DOCTOR FLOW (LOGIN, REGISTER, DASHBOARD, CONSULTATION, PRESCRIPTION)
# ------------------------------------------------------------------------------

@app.route("/doctor/login", methods=["GET", "POST"])
def doctor_login():
    if request.method == "POST":
        d_id = request.form.get("id_or_email", "").strip()
        pwd = request.form.get("password", "")
        doctor = db.authenticate_doctor(d_id, pwd)
        if doctor:
            session["doctor_id"] = doctor["doctor_id"]
            session["doctor_name"] = doctor["full_name"]
            flash(f"Welcome back, Dr. {doctor['full_name']}!", "success")
            return redirect(url_for("doctor_dashboard"))
        else:
            flash("Invalid doctor credentials. Please check Doctor ID / Email and password.", "error")
    return render_template("doctor_login.html", active_page="doctor_login")


@app.route("/doctor/register", methods=["GET", "POST"])
def doctor_register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        spec = request.form.get("specialization", "General Medicine").strip()
        lic = request.form.get("license_number", "").strip()
        phone = request.form.get("phone_number", "").strip()
        pwd = request.form.get("password", "")

        is_valid, err = validate_doctor_registration({
            "full_name": name,
            "email": email,
            "phone_number": phone,
            "password": pwd
        })
        if not is_valid:
            flash(err, "error")
        else:
            try:
                doc_id = db.register_doctor_account(
                    full_name=name,
                    email=email,
                    doctor_id="",
                    phone_number=phone,
                    password=pwd,
                    specialization=spec,
                    license_number=lic
                )
                session["doctor_id"] = doc_id
                session["doctor_name"] = name
                flash(f"Doctor account created successfully! Doctor ID: {doc_id}", "success")
                return redirect(url_for("doctor_dashboard"))
            except ValueError as e:
                flash(str(e), "error")

    return render_template("doctor_register.html", active_page="doctor_register")


@app.route("/doctor/dashboard")
@login_required(role="doctor")
def doctor_dashboard():
    doc_id = session.get("doctor_id")
    doctor = db.get_doctor_by_id(doc_id)
    if not doctor:
        session.clear()
        return redirect(url_for("doctor_login"))

    stats = db.get_queue_summary_stats()
    all_consultations = db.get_all_consultations()
    waiting_cns = [c for c in all_consultations if c.get("consultation_status") != "Completed"]
    completed_cns = [c for c in all_consultations if c.get("consultation_status") == "Completed"]
    appointments = db.get_doctor_appointments()

    # Load authentic ML metrics from model_metrics.json (No hardcoding)
    metrics_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "model_metrics.json")
    model_metrics = {}
    if os.path.exists(metrics_file):
        try:
            with open(metrics_file, "r") as f:
                model_metrics = json.load(f)
        except Exception:
            pass

    # Load real timing metrics for empirical pilot evaluation
    timing_data = compute_timing_metrics(include_demo=False, output_csv="data/timing_measurements.csv")

    return render_template(
        "doctor_dashboard.html",
        doctor=doctor,
        stats=stats,
        waiting_consultations=waiting_cns,
        completed_consultations=completed_cns,
        appointments=appointments,
        model_metrics=model_metrics,
        timing_summary=timing_data.get("summary", {}),
        active_page="doctor_dashboard"
    )


@app.route("/doctor/profile", methods=["GET", "POST"])
@login_required(role="doctor")
def doctor_profile():
    doc_id = session.get("doctor_id")
    doctor = db.get_doctor_by_id(doc_id)
    if not doctor:
        session.clear()
        return redirect(url_for("doctor_login"))

    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        spec = request.form.get("specialization", "General Medicine").strip()
        lic = request.form.get("license_number", "").strip()
        phone = request.form.get("phone_number", "").strip()
        lang = get_language_name(request.form.get("preferred_language", doctor.get("preferred_language", "English")))
        new_pwd = request.form.get("new_password", "")

        is_valid, err = validate_doctor_profile_update({
            "full_name": name,
            "phone_number": phone,
            "new_password": new_pwd
        })
        if not is_valid:
            flash(err, "error")
        else:
            db.update_doctor_profile(
                doctor_id=doc_id,
                full_name=name,
                specialization=spec,
                license_number=lic,
                phone_number=phone,
                preferred_language=lang,
                new_password=new_pwd
            )
            session["doctor_name"] = name
            flash("Doctor profile updated successfully.", "success")
            return redirect(url_for("doctor_profile"))

    return render_template("doctor_profile.html", doctor=doctor, active_page="doctor_profile")


@app.route("/doctor/appointments/<appointment_id>/status", methods=["POST"])
@login_required(role="doctor")
def update_doctor_appointment_status(appointment_id):
    appt = db.get_appointment_by_id(appointment_id)
    if not appt:
        flash("Appointment not found.", "error")
        return redirect(url_for("doctor_dashboard"))

    new_status = request.form.get("status", "").strip()
    notes = request.form.get("notes")
    try:
        db.update_appointment_status(appointment_id, new_status, notes=notes)
        flash(f"Appointment {appointment_id} marked as {new_status}.", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("doctor_dashboard"))


@app.route("/consultation/<consultation_id>")
@login_required(role="doctor")
def consultation_room(consultation_id):
    doc_id = session.get("doctor_id")
    cns = db.get_consultation_by_id(consultation_id)
    if not cns:
        flash("Consultation case not found.", "error")
        return redirect(url_for("doctor_dashboard"))

    # Update status to Under consultation (records consultation_started timestamp)
    db.update_consultation_status(consultation_id, "Under consultation", doctor_id=doc_id)
    patient = db.get_patient_by_id(cns["patient_id"])
    doctor = db.get_doctor_by_id(doc_id)

    return render_template(
        "consultation.html",
        consultation=cns,
        patient=patient,
        doctor=doctor
    )


@app.route("/consultation/<consultation_id>/notes", methods=["POST"])
@login_required(role="doctor")
def save_consultation_notes(consultation_id):
    cns = db.get_consultation_by_id(consultation_id)
    if not cns:
        flash("Consultation case not found.", "error")
        return redirect(url_for("doctor_dashboard"))

    chief_complaint = request.form.get("chief_complaint", "")
    obs = request.form.get("doctor_observations", "")
    advice = request.form.get("doctor_advice", "")
    followup = request.form.get("followup", "")

    db.update_doctor_notes(
        consultation_id=consultation_id,
        notes=obs,
        chief_complaint=chief_complaint,
        observations=obs,
        advice=advice,
        followup=followup
    )
    flash("Clinical notes saved successfully.", "success")
    return redirect(url_for("consultation_room", consultation_id=consultation_id))


@app.route("/consultation/<consultation_id>/prescription", methods=["POST"])
@login_required(role="doctor")
def save_prescription(consultation_id):
    doc_id = session.get("doctor_id")
    cns = db.get_consultation_by_id(consultation_id)
    if not cns:
        flash("Consultation case not found.", "error")
        return redirect(url_for("doctor_dashboard"))

    med_names = request.form.getlist("medicine_name[]")
    dosages = request.form.getlist("dosage[]")
    frequencies = request.form.getlist("frequency[]")
    durations = request.form.getlist("duration[]")
    notes = request.form.get("general_notes", "")

    medicines = []
    for i in range(len(med_names)):
        if med_names[i].strip():
            medicines.append({
                "medicine_name": med_names[i].strip(),
                "dosage": dosages[i].strip() if i < len(dosages) else "1 tab",
                "frequency": frequencies[i].strip() if i < len(frequencies) else "Twice daily",
                "duration": durations[i].strip() if i < len(durations) else "3 days",
                "instructions": "As advised"
            })

    rx_id = db.create_prescription(
        consultation_id=consultation_id,
        patient_id=cns["patient_id"],
        doctor_id=doc_id,
        medicines=medicines,
        general_notes=notes
    )

    flash(f"Prescription {rx_id} issued successfully and archived to patient EHR!", "success")
    return redirect(url_for("view_prescription", consultation_id=consultation_id))


@app.route("/prescription/<consultation_id>")
@login_required()
def view_prescription(consultation_id):
    rx = db.get_prescription_by_consultation_id(consultation_id)
    if not rx:
        flash("No prescription found for this consultation.", "error")
        return redirect(url_for("index"))

    logged_doctor = session.get("doctor_id")
    logged_patient = session.get("patient_id")
    if not logged_doctor and logged_patient != rx["patient_id"]:
        flash("Access Denied: You are only authorized to view your own prescriptions.", "error")
        return redirect(url_for("patient_dashboard" if logged_patient else "index"))

    meds = rx.get("medication_items") or rx.get("items") or []
    cns = db.get_consultation_by_id(consultation_id)
    patient = db.get_patient_by_id(rx["patient_id"])
    return render_template("prescription.html", prescription=rx, consultation=cns, patient=patient, medication_items=meds)


# ------------------------------------------------------------------------------
# 4. TIMING MEASUREMENT EXPORT ROUTE
# ------------------------------------------------------------------------------

@app.route("/admin/timing/export")
@login_required(role="doctor")
def export_timing_csv():
    """Export real-world pilot timing measurements to CSV (Requirement G)."""
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "timing_measurements.csv")
    compute_timing_metrics(include_demo=False, output_csv=csv_path)
    return send_file(csv_path, as_attachment=True, download_name="telemedicine_pilot_timing_metrics.csv")


# ------------------------------------------------------------------------------
# APPLICATION RUNNER
# ------------------------------------------------------------------------------
def _is_port_available(port: int) -> bool:
    """Return True only if port is free on both loopback and all interfaces."""
    import socket
    for host in ("127.0.0.1", "0.0.0.0"):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
            except OSError:
                return False
    return True


if __name__ == "__main__":
    target_port = int(os.getenv("PORT", 5000))
    while not _is_port_available(target_port):
        target_port += 1

    from backend.speech.whisper_service import preload_whisper_model
    print("⚡ Preloading local faster-whisper model...")
    preload_whisper_model()
    print("✓ Local faster-whisper model is ready.")
    print(f"Starting server on http://127.0.0.1:{target_port}")
    app.run(host="0.0.0.0", port=target_port, debug=False)
