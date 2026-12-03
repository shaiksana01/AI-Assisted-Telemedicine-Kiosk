"""
Unit Tests for Machine Learning Triage Model.
"""

from ml.predict import predict_triage_priority, extract_symptoms_from_text, load_triage_model

def test_symptom_extraction():
    # Mild cold and cough
    feat, keys = extract_symptoms_from_text("I have a slight cold and coughing since yesterday")
    assert "cold" in keys
    assert "cough" in keys

    # Multilingual Hindi (transliterated & native)
    feat_hi, keys_hi = extract_symptoms_from_text("मुझे दो दिनों से तेज बुखार और सिरदर्द है")
    assert "high_fever" in keys_hi or "fever" in keys_hi
    assert "headache" in keys_hi

    # Multilingual Kannada (native script)
    feat_kn, keys_kn = extract_symptoms_from_text("ನನಗೆ ಎರಡು ದಿನಗಳಿಂದ ಜ್ವರ ಮತ್ತು ಕೆಮ್ಮು ಇದೆ")
    assert "fever" in keys_kn
    assert "cough" in keys_kn

    # Multilingual Telugu (native script)
    feat_te, keys_te = extract_symptoms_from_text("నాకు తీవ్ర జ్వరం మరియు దగ్గు ఉంది")
    assert "high_fever" in keys_te or "fever" in keys_te
    assert "cough" in keys_te


def test_triage_predictions():
    # Model load test
    model_payload = load_triage_model()
    assert "model" in model_payload
    assert "feature_names" in model_payload

    # Mild case
    res_mild = predict_triage_priority("I have a mild runny nose and slight sneeze")
    assert res_mild["predicted_priority"] in ["Low Priority", "Moderate Priority"]
    assert res_mild["is_emergency"] is False

    # Emergency safety override
    res_emergency = predict_triage_priority("Severe chest pain, breathlessness, patient is collapsing!")
    assert res_emergency["predicted_priority"] == "Urgent Attention"
    assert res_emergency["is_emergency"] is True

    # Unknown symptoms safe handling
    res_unknown = predict_triage_priority("I am feeling a strange unusual sensation in my arm")
    assert res_unknown["predicted_priority"] == "Low Priority"
    assert "General Mild Discomfort" in res_unknown["detected_symptoms"][0]


def test_optional_clinical_context():
    """Test optional age_group, symptom_duration, and severity are passed as context without polluting 16-symptom feature vector."""
    res = predict_triage_priority(
        symptom_text="Fever and cough",
        age_group="elderly",
        symptom_duration=">3 days",
        severity="severe"
    )
    assert res["age_group"] == "elderly"
    assert res["symptom_duration"] == ">3 days"
    assert res["severity"] == "severe"
    # Verify the model feature vector strictly contains 16 symptoms and no leaked target proxies
    assert len(res["feature_vector"]) == 16
    assert "age_elderly" not in res["feature_vector"]
    assert "severity_severe" not in res["feature_vector"]
    assert res["feature_vector"]["fever"] == 1
    assert res["feature_vector"]["cough"] == 1


def test_model_metrics_structure():
    """Verify models_comparison and system_level_metrics exist in models/model_metrics.json."""
    import os
    import json
    metrics_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "model_metrics.json")
    assert os.path.exists(metrics_path)
    with open(metrics_path, "r") as f:
        metrics = json.load(f)

    assert "models_comparison" in metrics
    for model_name in ["Random Forest", "Gradient Boosting", "Logistic Regression"]:
        assert model_name in metrics["models_comparison"]
        m_cfg = metrics["models_comparison"][model_name]
        assert "model_only_metrics" in m_cfg
        assert "system_level_metrics" in m_cfg
        assert "urgent_attention_recall_mean" in m_cfg["system_level_metrics"]


if __name__ == "__main__":
    test_symptom_extraction()
    test_triage_predictions()
    test_optional_clinical_context()
    test_model_metrics_structure()
    print("✅ All ML triage tests passed!")
