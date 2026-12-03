#!/usr/bin/env python3
"""
Real Timing Measurement & Pilot Export Script for AI-Assisted Telemedicine Kiosk.
Queries live database timestamps for empirical timing analytics:
  - kiosk_arrival -> registration_done -> symptoms_submitted -> triage_done -> consultation_started -> completed_at
Computes real average time-to-consultation and exports records to CSV.
Excludes demo consultations (is_demo=True) to guarantee authentic research pilot data.
"""

import os
import sys
import csv
import argparse
from datetime import datetime
from typing import Optional, List, Dict, Any

# Ensure project root in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database.database as db

DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S.%f"
]

def parse_dt(dt_str: Optional[str]) -> Optional[datetime]:
    if not dt_str:
        return None
    s = str(dt_str).strip()
    for fmt in DATETIME_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None

def compute_timing_metrics(include_demo: bool = False, output_csv: Optional[str] = None) -> Dict[str, Any]:
    records = db.get_timing_logs(include_demo=include_demo)
    processed_rows = []

    time_to_consult_list = []
    reg_dur_list = []
    triage_dur_list = []
    waiting_dur_list = []
    consult_dur_list = []

    for r in records:
        t_arr = parse_dt(r.get("kiosk_arrival"))
        t_reg = parse_dt(r.get("registration_done"))
        t_sym = parse_dt(r.get("symptoms_submitted"))
        t_trg = parse_dt(r.get("triage_done"))
        t_cns = parse_dt(r.get("consultation_started"))
        t_cmp = parse_dt(r.get("completed_at"))

        dur_reg = (t_reg - t_arr).total_seconds() if t_reg and t_arr and t_reg >= t_arr else None
        dur_trg = (t_trg - t_sym).total_seconds() if t_trg and t_sym and t_trg >= t_sym else None
        dur_wait = (t_cns - t_trg).total_seconds() if t_cns and t_trg and t_cns >= t_trg else None
        dur_cns = (t_cmp - t_cns).total_seconds() if t_cmp and t_cns and t_cmp >= t_cns else None
        time_to_consult = (t_cns - t_arr).total_seconds() if t_cns and t_arr and t_cns >= t_arr else None

        if dur_reg is not None: reg_dur_list.append(dur_reg)
        if dur_trg is not None: triage_dur_list.append(dur_trg)
        if dur_wait is not None: waiting_dur_list.append(dur_wait)
        if dur_cns is not None: consult_dur_list.append(dur_cns)
        if time_to_consult is not None: time_to_consult_list.append(time_to_consult)

        processed_rows.append({
            "consultation_id": r.get("consultation_id"),
            "patient_id": r.get("patient_id"),
            "doctor_id": r.get("doctor_id") or "Unassigned",
            "triage_priority": r.get("triage_priority"),
            "consultation_status": r.get("consultation_status"),
            "is_demo": bool(r.get("is_demo")),
            "kiosk_arrival": r.get("kiosk_arrival"),
            "registration_done": r.get("registration_done"),
            "symptoms_submitted": r.get("symptoms_submitted"),
            "triage_done": r.get("triage_done"),
            "consultation_started": r.get("consultation_started"),
            "completed_at": r.get("completed_at"),
            "time_to_consultation_sec": round(time_to_consult, 2) if time_to_consult is not None else "",
            "registration_duration_sec": round(dur_reg, 2) if dur_reg is not None else "",
            "triage_duration_sec": round(dur_trg, 2) if dur_trg is not None else "",
            "waiting_room_duration_sec": round(dur_wait, 2) if dur_wait is not None else "",
            "consultation_duration_sec": round(dur_cns, 2) if dur_cns is not None else ""
        })

    # Summary statistics
    summary = {
        "total_records_analyzed": len(records),
        "consultations_started": len(time_to_consult_list),
        "mean_time_to_consultation_sec": round(sum(time_to_consult_list) / len(time_to_consult_list), 2) if time_to_consult_list else None,
        "mean_time_to_consultation_min": round((sum(time_to_consult_list) / len(time_to_consult_list)) / 60.0, 2) if time_to_consult_list else None,
        "mean_registration_sec": round(sum(reg_dur_list) / len(reg_dur_list), 2) if reg_dur_list else None,
        "mean_triage_sec": round(sum(triage_dur_list) / len(triage_dur_list), 2) if triage_dur_list else None,
        "mean_waiting_sec": round(sum(waiting_dur_list) / len(waiting_dur_list), 2) if waiting_dur_list else None,
        "mean_consultation_sec": round(sum(consult_dur_list) / len(consult_dur_list), 2) if consult_dur_list else None
    }

    # CSV Export
    if output_csv:
        fieldnames = [
            "consultation_id", "patient_id", "doctor_id", "triage_priority", "consultation_status",
            "is_demo", "kiosk_arrival", "registration_done", "symptoms_submitted", "triage_done",
            "consultation_started", "completed_at", "time_to_consultation_sec",
            "registration_duration_sec", "triage_duration_sec", "waiting_room_duration_sec", "consultation_duration_sec"
        ]
        with open(output_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(processed_rows)

    return {"summary": summary, "rows": processed_rows}

def main():
    parser = argparse.ArgumentParser(description="Export Telemedicine Kiosk Timing Measurements")
    parser.add_argument("--output", "-o", default="data/timing_measurements.csv", help="Output CSV path")
    parser.add_argument("--include-demo", action="store_true", help="Include demo rows marked is_demo=true")
    args = parser.parse_args()

    results = compute_timing_metrics(include_demo=args.include_demo, output_csv=args.output)
    s = results["summary"]

    print("=" * 60)
    print("TELEMEDICINE KIOSK EMPIRICAL TIMING ANALYSIS REPORT")
    print("=" * 60)
    print(f"Total Sessions Analyzed:       {s['total_records_analyzed']}")
    print(f"Started Consultations:        {s['consultations_started']}")
    if s["mean_time_to_consultation_sec"] is not None:
        print(f"Mean Time-to-Consultation:    {s['mean_time_to_consultation_sec']}s ({s['mean_time_to_consultation_min']} min)")
    else:
        print("Mean Time-to-Consultation:    No completed non-demo sessions recorded yet.")
    if s["mean_registration_sec"] is not None:
        print(f"Mean Registration Duration:   {s['mean_registration_sec']}s")
    if s["mean_triage_sec"] is not None:
        print(f"Mean Triage AI Inference:     {s['mean_triage_sec']}s")
    if s["mean_waiting_sec"] is not None:
        print(f"Mean Waiting Room Queue:      {s['mean_waiting_sec']}s")
    if s["mean_consultation_sec"] is not None:
        print(f"Mean Video Consultation:      {s['mean_consultation_sec']}s")
    print(f"Exported CSV:                 {args.output}")
    print("=" * 60)

if __name__ == "__main__":
    main()
