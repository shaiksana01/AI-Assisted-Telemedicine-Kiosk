"""
Tests for Clinical Safety Overrides in ML Triage.
Asserts that high-risk red-flag symptoms (chest pain, respiratory distress,
loss of consciousness, severe bleeding) are escalated to Urgent Attention
regardless of standard classifier probability thresholds.
"""

from ml.predict import predict_triage_priority, extract_symptoms_from_text


def test_safety_override_chest_pain():
    """Test that chest pain escalates to Urgent Attention."""
    res = predict_triage_priority("Patient reports severe crushing chest pain radiating to left arm")
    assert res["predicted_priority"] == "Urgent Attention"
    assert res["is_emergency"] is True
    assert res["confidence_score"] >= 0.92
    assert "chest_pain" in res["detected_keys"]


def test_safety_override_breathing_difficulty():
    """Test that shortness of breath / breathing difficulty escalates to Urgent Attention."""
    res = predict_triage_priority("The patient cannot breathe properly and has acute breathlessness")
    assert res["predicted_priority"] == "Urgent Attention"
    assert res["is_emergency"] is True
    assert res["confidence_score"] >= 0.92
    assert "breathing_difficulty" in res["detected_keys"]


def test_safety_override_loss_of_consciousness():
    """Test that unconsciousness/fainting triggers immediate emergency triage."""
    res = predict_triage_priority("Patient fainted and has loss of consciousness with severe bleeding")
    assert res["predicted_priority"] == "Urgent Attention"
    assert res["is_emergency"] is True
    assert res["confidence_score"] >= 0.95


def test_non_emergency_mild_symptoms():
    """Test that benign/mild complaints are not flagged as emergencies."""
    res = predict_triage_priority("I have a slight headache and runny nose")
    assert res["is_emergency"] is False
    assert res["predicted_priority"] != "Urgent Attention"
