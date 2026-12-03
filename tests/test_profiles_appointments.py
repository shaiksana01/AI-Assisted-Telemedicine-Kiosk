"""
Integration & Unit Tests for Profile Management, Appointment Booking,
RBAC Ownership Isolation, Auth Security Fixes, WebRTC Reset, and Dual-Engine Adapter.
"""

import random
from datetime import date, timedelta
import pytest
import database.database as db
from backend.webrtc.signaling import WebRTCSignalingManager


def _unique_phone():
    return f"987{random.randint(1000000, 9999999)}"


def test_patient_profile_and_duplicate_protection():
    import app as main_app
    main_app.app.testing = True
    client = main_app.app.test_client()

    phone = _unique_phone()
    res_reg = client.post("/patient/register", data={
        "full_name": "Profile Patient",
        "age": "30",
        "gender": "Female",
        "phone_number": phone,
        "location": "Kolar",
        "preferred_language": "English",
        "password": "pass1234"
    }, follow_redirects=True)
    assert res_reg.status_code == 200
    assert b"Profile Patient" in res_reg.data

    # Duplicate registration with same phone must be rejected cleanly
    with client.session_transaction() as sess:
        pid = sess["patient_id"]

    client.get("/logout")
    res_dup = client.post("/patient/register", data={
        "full_name": "Duplicate Patient",
        "age": "31",
        "gender": "Male",
        "phone_number": phone,
        "password": "pass1234"
    }, follow_redirects=True)
    assert res_dup.status_code == 200
    assert b"already exists" in res_dup.data

    # Login and update profile
    client.post("/patient/login", data={"phone_number": phone, "password": "pass1234"}, follow_redirects=True)
    res_prof = client.post("/patient/profile", data={
        "full_name": "Profile Patient Updated",
        "age": "31",
        "gender": "Female",
        "location": "Tumkur",
        "email": "patient.updated@example.com",
        "preferred_language": "Kannada",
        "new_password": ""
    }, follow_redirects=True)
    assert res_prof.status_code == 200
    assert b"updated successfully" in res_prof.data

    updated = db.get_patient_by_id(pid)
    assert updated["full_name"] == "Profile Patient Updated"
    assert updated["age"] == 31
    assert updated["location"] == "Tumkur"
    assert updated["preferred_language"] == "Kannada"

    # REST API profile update check
    api_res = client.put(f"/api/patients/{pid}", json={"location": "Chikkaballapur"})
    assert api_res.status_code == 200
    assert api_res.json["patient"]["location"] == "Chikkaballapur"
    assert "password_hash" not in api_res.json["patient"]


def test_doctor_profile_and_api_sanitization():
    import app as main_app
    main_app.app.testing = True
    client = main_app.app.test_client()

    rand_num = random.randint(10000, 99999)
    email = f"doc.prof.{rand_num}@hospital.in"
    res_reg = client.post("/api/auth/doctor/register", json={
        "full_name": "Dr. Kavita Nair",
        "email": email,
        "phone_number": _unique_phone(),
        "password": "docpass123",
        "specialization": "Pediatrics",
        "license_number": "MCI-99881"
    })
    assert res_reg.status_code == 201
    assert "password_hash" not in res_reg.json["doctor"]
    doc_id = res_reg.json["doctor_id"]

    # Duplicate email returns 409 Conflict
    res_dup = client.post("/api/auth/doctor/register", json={
        "full_name": "Dr. Duplicate",
        "email": email,
        "phone_number": _unique_phone(),
        "password": "docpass123"
    })
    assert res_dup.status_code == 409

    # Login via web form and update doctor profile
    res_login = client.post("/doctor/login", data={
        "id_or_email": doc_id,
        "password": "docpass123"
    }, follow_redirects=True)
    assert res_login.status_code == 200

    res_prof = client.post("/doctor/profile", data={
        "full_name": "Kavita Nair",
        "specialization": "Pediatrics & Neonatology",
        "license_number": "MCI-99881-R",
        "phone_number": "9876501234",
        "preferred_language": "Telugu",
        "new_password": ""
    }, follow_redirects=True)
    assert res_prof.status_code == 200
    assert b"updated successfully" in res_prof.data

    doc = db.get_doctor_by_id(doc_id)
    assert doc["specialization"] == "Pediatrics & Neonatology"
    assert doc["preferred_language"] == "Telugu"


def test_appointment_booking_and_management():
    import app as main_app
    main_app.app.testing = True
    client = main_app.app.test_client()

    phone = _unique_phone()
    pid = db.register_patient_account("Appt Patient", 40, "Male", phone, "English", password="apptpass")
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    # Patient logs in and books an appointment
    client.post("/patient/login", data={"phone_number": phone, "password": "apptpass"})
    res_book = client.post("/patient/appointments", data={
        "doctor_id": "DOC-101",
        "appointment_date": tomorrow,
        "appointment_time": "10:30 AM",
        "consultation_mode": "Video Consultation",
        "reason": "Persistent cough and mild fever"
    }, follow_redirects=True)
    assert res_book.status_code == 200
    assert b"booked successfully" in res_book.data

    appts = db.get_patient_appointments(pid)
    assert len(appts) == 1
    appt_id = appts[0]["appointment_id"]
    assert appts[0]["status"] == "Scheduled"

    # Double booking same doctor slot should be rejected
    res_conflict = client.post("/api/appointments", json={
        "patient_id": pid,
        "doctor_id": "DOC-101",
        "appointment_date": tomorrow,
        "appointment_time": "10:30 AM"
    })
    assert res_conflict.status_code == 409

    # Doctor confirms appointment
    client.get("/logout")
    client.post("/doctor/login", data={"id_or_email": "doctor@kiosk.in", "password": "doctor123"})
    res_confirm = client.post(f"/doctor/appointments/{appt_id}/status", data={"status": "Confirmed"}, follow_redirects=True)
    assert res_confirm.status_code == 200
    assert db.get_appointment_by_id(appt_id)["status"] == "Confirmed"

    # Patient cancels appointment
    client.get("/logout")
    client.post("/patient/login", data={"phone_number": phone, "password": "apptpass"})
    res_cancel = client.post(f"/patient/appointments/{appt_id}/cancel", follow_redirects=True)
    assert res_cancel.status_code == 200
    assert db.get_appointment_by_id(appt_id)["status"] == "Cancelled"


def test_cross_patient_route_isolation_and_auth_bypass_fix():
    import app as main_app
    main_app.app.testing = True
    client = main_app.app.test_client()

    # Passwordless patient account must NOT authenticate with non-empty password
    p_nopwd = _unique_phone()
    db.register_patient_account("Legacy Patient", 22, "Male", p_nopwd, "English", password="")
    assert db.authenticate_patient(p_nopwd, "wrong-password") is None
    assert db.authenticate_patient(p_nopwd, "") is not None

    # Create two patients and consultation for Patient 1
    p1_phone = _unique_phone()
    p2_phone = _unique_phone()
    pid1 = db.register_patient_account("Patient One", 35, "Male", p1_phone, "English", password="pwd1")
    pid2 = db.register_patient_account("Patient Two", 29, "Female", p2_phone, "English", password="pwd2")
    cid1 = db.create_consultation(pid1, "Fever and cough", "Fever, Cough", "Moderate Priority", 0.85)
    db.create_prescription(cid1, pid1, "DOC-101", [{"medicine_name": "Paracetamol", "dosage": "500mg", "frequency": "BD", "duration": "3 days"}])

    # Patient 2 logs in and tries to view Patient 1's triage, waiting room, and prescription
    client.post("/patient/login", data={"phone_number": p2_phone, "password": "pwd2"})
    res_triage = client.get(f"/triage/{cid1}", follow_redirects=True)
    assert b"unauthorized" in res_triage.data.lower()
    res_wait = client.get(f"/waiting-room/{cid1}", follow_redirects=True)
    assert b"unauthorized" in res_wait.data.lower()
    res_rx = client.get(f"/prescription/{cid1}", follow_redirects=True)
    assert b"access denied" in res_rx.data.lower()


def test_webrtc_offer_resets_stale_state():
    mgr = WebRTCSignalingManager()
    room_id = "RESET-ROOM-1"
    mgr.set_offer(room_id, {"type": "offer", "sdp": "old-offer"})
    mgr.set_answer(room_id, {"type": "answer", "sdp": "old-answer"})
    mgr.add_ice_candidate(room_id, "doctor", {"candidate": "old-cand"})

    # New offer should clear old answer and candidates
    mgr.set_offer(room_id, {"type": "offer", "sdp": "new-offer"})
    assert mgr.get_offer(room_id)["sdp"] == "new-offer"
    assert mgr.get_answer(room_id) is None
    assert mgr.get_peer_ice_candidates(room_id, "patient") == []


def test_mysql_dual_cursor_adapter():
    class FakeCursor:
        def __init__(self):
            self.description = [("id",), ("patient_id",), ("full_name",)]
            self.last_sql = None
            self.last_params = None

        def execute(self, sql, params=()):
            self.last_sql = sql
            self.last_params = params

        def fetchone(self):
            return (1, "PAT-2026-0001", "Ramesh")

        def fetchall(self):
            return [(1, "PAT-2026-0001", "Ramesh")]

    cur = db._DualCursor(FakeCursor())
    cur.execute("SELECT * FROM patients WHERE patient_id = ?", ("PAT-2026-0001",))
    assert cur._cursor.last_sql == "SELECT * FROM patients WHERE patient_id = %s"
    row = cur.fetchone()
    assert row[1] == "PAT-2026-0001"
    assert row["full_name"] == "Ramesh"
    assert dict(row)["patient_id"] == "PAT-2026-0001"
