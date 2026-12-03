"""
Patient and Doctor REST API endpoints.
"""

from flask import Blueprint, request, jsonify
import database.database as db
from backend.auth.auth_service import validate_patient_profile_update
from backend.services.ehr_service import get_complete_patient_history
from utils.translations import get_language_name

patient_bp = Blueprint("patient_bp", __name__, url_prefix="/api/patients")
doctor_bp = Blueprint("doctor_bp", __name__, url_prefix="/api/doctors")

# --- Patient Endpoints ---
@patient_bp.route("/<patient_id>", methods=["GET"])
def get_patient(patient_id):
    patient = db.get_patient_by_id(patient_id)
    if not patient:
        return jsonify({"success": False, "error": "Patient not found."}), 404
    # Sanitize password hash before returning
    patient.pop("password_hash", None)
    return jsonify({"success": True, "patient": patient}), 200


@patient_bp.route("/<patient_id>", methods=["PUT", "PATCH"])
def update_patient(patient_id):
    existing = db.get_patient_by_id(patient_id)
    if not existing:
        return jsonify({"success": False, "error": "Patient not found."}), 404

    data = request.get_json() or {}
    merged = {
        "full_name": data.get("full_name", existing["full_name"]),
        "age": data.get("age", existing["age"]),
        "gender": data.get("gender", existing["gender"]),
        "location": data.get("location", existing.get("location", "")),
        "preferred_language": get_language_name(data.get("preferred_language", existing.get("preferred_language", "English"))),
        "email": data.get("email", existing.get("email", "")),
        "new_password": data.get("new_password", "")
    }
    is_valid, err = validate_patient_profile_update(merged)
    if not is_valid:
        return jsonify({"success": False, "error": err}), 400

    db.update_patient_profile(
        patient_id=patient_id,
        full_name=merged["full_name"],
        age=int(merged["age"]),
        gender=merged["gender"],
        location=merged["location"],
        preferred_language=merged["preferred_language"],
        email=merged["email"],
        new_password=merged["new_password"]
    )
    updated = db.get_patient_by_id(patient_id)
    updated.pop("password_hash", None)
    return jsonify({"success": True, "patient": updated}), 200

@patient_bp.route("/<patient_id>/ehr", methods=["GET"])
def get_patient_ehr_endpoint(patient_id):
    ehr = get_complete_patient_history(patient_id)
    if not ehr:
        return jsonify({"success": False, "error": "No EHR history found for this patient."}), 404
    if "patient" in ehr:
        ehr["patient"].pop("password_hash", None)
    return jsonify({"success": True, "ehr": ehr}), 200

# --- Doctor Endpoints ---
@doctor_bp.route("/<doctor_id>", methods=["GET"])
def get_doctor(doctor_id):
    doctor = db.get_doctor_by_id(doctor_id)
    if not doctor:
        return jsonify({"success": False, "error": "Doctor not found."}), 404
    doctor.pop("password_hash", None)
    return jsonify({"success": True, "doctor": doctor}), 200

@doctor_bp.route("/queue/stats", methods=["GET"])
def get_stats():
    stats = db.get_queue_summary_stats()
    return jsonify({"success": True, "stats": stats}), 200
