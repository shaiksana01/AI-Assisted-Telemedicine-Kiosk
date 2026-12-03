"""
Doctor REST API endpoints.
"""

from flask import Blueprint, request, jsonify
import database.database as db
from backend.auth.auth_service import validate_doctor_profile_update
from utils.translations import get_language_name

doctor_bp = Blueprint("doctor_bp", __name__, url_prefix="/api/doctors")

@doctor_bp.route("", methods=["GET"])
def list_doctors():
    doctors = db.get_all_doctors()
    return jsonify({"success": True, "doctors": doctors}), 200

@doctor_bp.route("/<doctor_id>", methods=["GET"])
def get_doctor(doctor_id):
    doctor = db.get_doctor_by_id(doctor_id)
    if not doctor:
        return jsonify({"success": False, "error": "Doctor not found."}), 404
    doctor.pop("password_hash", None)
    return jsonify({"success": True, "doctor": doctor}), 200

@doctor_bp.route("/<doctor_id>", methods=["PUT", "PATCH"])
def update_doctor(doctor_id):
    existing = db.get_doctor_by_id(doctor_id)
    if not existing:
        return jsonify({"success": False, "error": "Doctor not found."}), 404

    data = request.get_json() or {}
    merged = {
        "full_name": data.get("full_name", existing["full_name"]),
        "specialization": data.get("specialization", existing.get("specialization", "General Medicine")),
        "license_number": data.get("license_number", existing.get("license_number", "")),
        "phone_number": data.get("phone_number", existing.get("phone_number", "")),
        "preferred_language": get_language_name(data.get("preferred_language", existing.get("preferred_language", "English"))),
        "new_password": data.get("new_password", "")
    }
    is_valid, err = validate_doctor_profile_update(merged)
    if not is_valid:
        return jsonify({"success": False, "error": err}), 400

    db.update_doctor_profile(
        doctor_id=doctor_id,
        full_name=merged["full_name"],
        specialization=merged["specialization"],
        license_number=merged["license_number"],
        phone_number=merged["phone_number"],
        preferred_language=merged["preferred_language"],
        new_password=merged["new_password"]
    )
    updated = db.get_doctor_by_id(doctor_id)
    updated.pop("password_hash", None)
    return jsonify({"success": True, "doctor": updated}), 200

@doctor_bp.route("/queue/stats", methods=["GET"])
def get_stats():
    stats = db.get_queue_summary_stats()
    return jsonify({"success": True, "stats": stats}), 200
