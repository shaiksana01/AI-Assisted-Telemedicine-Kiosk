"""
Appointment Booking and Management REST API endpoints.
"""

from flask import Blueprint, request, jsonify
import database.database as db
from backend.auth.auth_service import validate_appointment_input

appointment_bp = Blueprint("appointment_bp", __name__, url_prefix="/api/appointments")


@appointment_bp.route("", methods=["GET"])
def list_appointments():
    patient_id = request.args.get("patient_id")
    doctor_id = request.args.get("doctor_id")
    status_filter = request.args.get("status")

    if patient_id:
        appointments = db.get_patient_appointments(patient_id)
    elif doctor_id:
        appointments = db.get_doctor_appointments(doctor_id)
    else:
        appointments = db.get_doctor_appointments()

    if status_filter:
        appointments = [a for a in appointments if a.get("status") == status_filter]

    return jsonify({"success": True, "appointments": appointments}), 200


@appointment_bp.route("", methods=["POST"])
def book_appointment():
    data = request.get_json() or {}
    patient_id = (data.get("patient_id") or "").strip()
    if not patient_id:
        return jsonify({"success": False, "error": "patient_id is required."}), 400

    is_valid, err = validate_appointment_input(data)
    if not is_valid:
        return jsonify({"success": False, "error": err}), 400

    try:
        appt_id = db.create_appointment(
            patient_id=patient_id,
            doctor_id=data.get("doctor_id", ""),
            appointment_date=data.get("appointment_date", ""),
            appointment_time=data.get("appointment_time", ""),
            consultation_mode=data.get("consultation_mode", "Video Consultation"),
            reason=data.get("reason", "")
        )
        appt = db.get_appointment_by_id(appt_id)
        return jsonify({"success": True, "appointment_id": appt_id, "appointment": appt}), 201
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 409
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@appointment_bp.route("/<appointment_id>/status", methods=["PATCH"])
def update_status(appointment_id):
    appt = db.get_appointment_by_id(appointment_id)
    if not appt:
        return jsonify({"success": False, "error": "Appointment not found."}), 404

    data = request.get_json() or {}
    new_status = (data.get("status") or "").strip()
    notes = data.get("notes")
    consultation_id = data.get("consultation_id")

    if not new_status:
        return jsonify({"success": False, "error": "status is required."}), 400

    try:
        db.update_appointment_status(appointment_id, new_status, notes=notes, consultation_id=consultation_id)
        updated = db.get_appointment_by_id(appointment_id)
        return jsonify({"success": True, "appointment": updated}), 200
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
