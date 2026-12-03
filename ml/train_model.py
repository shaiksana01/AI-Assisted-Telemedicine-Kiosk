"""
Machine Learning Training & Comparative Evaluation Pipeline for Telemedicine Kiosk Triage.

Academic Integrity & Scientific Rigor Standards:
- Training Data: Strictly v1 baseline dataset (data/symptoms.csv, 48 samples, 16 clinical symptoms).
- Automated Target Leakage Check:
    Asserts that no single feature (or small non-symptom subset) predicts the label
    with cross-validation accuracy > 90%. Training immediately aborts if leakage is detected.
- Multi-Model Fair Comparison:
    - Random Forest Classifier
    - Gradient Boosting Classifier
    - Logistic Regression
- Unbiased Nested Cross-Validation:
    - Outer Loop: RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42) [50 outer folds]
    - Inner Loop: GridSearchCV with StratifiedKFold(n_splits=3) on training fold for hyperparameter selection.
- Dual Reporting:
    1. Pure ML Model-Only Metrics (Accuracy, Weighted Precision/Recall/F1, Macro F1, mean ± std).
    2. System-Level Metrics (Model + Deterministic Clinical Safety Red-Flag Override),
       measuring clinical sensitivity/recall and precision on Urgent Attention & High Priority.
- Deterministic Rule Test (Separately Evaluated):
    - Tests safety override on all 4 red-flag symptoms across all 15 non-empty combinations
      and all potential model prediction classes (60 test scenarios).
    - Reported strictly as a deterministic rule test (100% trigger rate), NOT as model accuracy.
- Artifacts:
    - models/triage_model.pkl (Serialized production model)
    - models/model_metrics.json (Comprehensive JSON metrics report)
    - docs/figures/ (High-resolution publication figures)
"""

import os
import json
import itertools
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import (
    RepeatedStratifiedKFold,
    StratifiedKFold,
    GridSearchCV,
    cross_val_score,
    train_test_split
)
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    classification_report,
    confusion_matrix
)

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "symptoms.csv")
MODELS_DIR = os.path.join(BASE_DIR, "models")
FIGURES_DIR = os.path.join(BASE_DIR, "docs", "figures")
MODEL_PATH = os.path.join(MODELS_DIR, "triage_model.pkl")
METRICS_PATH = os.path.join(MODELS_DIR, "model_metrics.json")

SYMPTOM_COLUMNS = [
    "fever",
    "cough",
    "cold",
    "headache",
    "body_pain",
    "fatigue",
    "sore_throat",
    "vomiting",
    "diarrhea",
    "abdominal_pain",
    "dizziness",
    "chest_pain",
    "breathing_difficulty",
    "high_fever",
    "loss_of_consciousness",
    "severe_bleeding"
]

RED_FLAG_COLUMNS = [
    "chest_pain",
    "breathing_difficulty",
    "loss_of_consciousness",
    "severe_bleeding"
]

TARGET_COLUMN = "triage_priority"
RANDOM_STATE = 42
FEATURE_COLUMNS = SYMPTOM_COLUMNS


def run_leakage_check(df: pd.DataFrame, feature_cols: list, target_col: str):
    """
    Automated target leakage audit:
    Fails if any single feature (or small subset of non-symptom columns)
    predicts the label with cross-validation accuracy above 90%.
    """
    print("\n--- Running Target Leakage Audit ---")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    y = df[target_col]

    # 1. Check each single feature individually
    for col in feature_cols:
        X_single = df[[col]]
        clf = DecisionTreeClassifier(max_depth=3, random_state=RANDOM_STATE)
        scores = cross_val_score(clf, X_single, y, cv=cv, scoring="accuracy")
        mean_score = float(scores.mean())
        if mean_score > 0.90:
            raise ValueError(
                f"TARGET LEAKAGE DETECTED! Single feature '{col}' predicts target '{target_col}' "
                f"with {mean_score:.2%} CV accuracy (> 90%). Training aborted."
            )

    # 2. Check non-symptom columns if any exist in the dataset
    ignored_metadata = [target_col, "source", "labeller_name", "patient_id", "timestamp"]
    non_symptom_cols = [c for c in df.columns if c not in feature_cols and c not in ignored_metadata]
    if non_symptom_cols:
        X_non_sym = pd.get_dummies(df[non_symptom_cols], drop_first=True)
        clf = DecisionTreeClassifier(max_depth=4, random_state=RANDOM_STATE)
        scores = cross_val_score(clf, X_non_sym, y, cv=cv, scoring="accuracy")
        mean_score = float(scores.mean())
        if mean_score > 0.90:
            raise ValueError(
                f"TARGET LEAKAGE DETECTED! Non-symptom columns {non_symptom_cols} predict '{target_col}' "
                f"with {mean_score:.2%} CV accuracy (> 90%). Training aborted."
            )

    print("✅ Leakage audit passed: No single feature or non-symptom subset predicts label > 90% CV accuracy.")


def apply_safety_override(row_features: pd.Series, model_pred: str) -> str:
    """
    Deterministic clinical red-flag override layer:
    Any presentation with chest pain, respiratory distress, loss of consciousness,
    or severe bleeding is unconditionally routed to Urgent Attention.
    """
    has_red_flag = any(row_features.get(col, 0) == 1 for col in RED_FLAG_COLUMNS)
    if has_red_flag:
        return "Urgent Attention"
    return model_pred


def verify_safety_override_rules() -> dict:
    """
    Separately test the deterministic red-flag safety override on all 4 red-flag
    symptoms and all 2^4 - 1 = 15 non-empty combinations across multiple mock model predictions.
    Reports this strictly as a deterministic rule test, NOT as model accuracy.
    """
    all_classes = ["Low Priority", "Moderate Priority", "High Priority", "Urgent Attention"]

    combinations = []
    for r in range(1, len(RED_FLAG_COLUMNS) + 1):
        combinations.extend(itertools.combinations(RED_FLAG_COLUMNS, r))

    total_tests = 0
    passed_tests = 0
    failures = []

    for combo in combinations:
        row_features = {col: (1 if col in combo else 0) for col in RED_FLAG_COLUMNS}
        for mock_model_pred in all_classes:
            total_tests += 1
            override_pred = apply_safety_override(pd.Series(row_features), mock_model_pred)
            if override_pred == "Urgent Attention":
                passed_tests += 1
            else:
                failures.append({
                    "active_red_flags": list(combo),
                    "mock_model_prediction": mock_model_pred,
                    "override_result": override_pred
                })

    verification_result = {
        "rule_name": "Deterministic Clinical Red-Flag Safety Override",
        "red_flag_symptoms_evaluated": RED_FLAG_COLUMNS,
        "combinations_tested_count": len(combinations),   # 15 non-empty combinations
        "total_scenarios_tested": total_tests,            # 15 * 4 = 60 test vectors
        "scenarios_passed": passed_tests,
        "safety_override_trigger_rate": float(passed_tests / total_tests),
        "all_combinations_safeguarded": (passed_tests == total_tests),
        "failures": failures,
        "evaluation_nature": "Deterministic rule logic verification (Reported separately from statistical ML model metrics)"
    }
    print(f"\n--- Red-Flag Deterministic Rule Verification ---")
    print(f"Combinations tested: {len(combinations)} | Total scenarios: {total_tests}")
    print(f"Trigger rate: {verification_result['safety_override_trigger_rate']:.1%} ({passed_tests}/{total_tests} passed)")
    return verification_result


def train_and_evaluate():
    """Run nested cross-validation across 3 algorithms on v1 data and save metrics & figures."""
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(FIGURES_DIR, exist_ok=True)

    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(f"Required v1 dataset not found: {DATA_PATH}")

    raw_df = pd.read_csv(DATA_PATH)
    total_samples = len(raw_df)
    y = raw_df[TARGET_COLUMN]
    classes = sorted(list(y.unique()))
    X = raw_df[FEATURE_COLUMNS]

    print(f"Loaded v1 dataset: {DATA_PATH} ({total_samples} samples, {X.shape[1]} features)")
    print(f"Class distribution: {y.value_counts().to_dict()}")

    # 1. Run Automated Target Leakage Check
    run_leakage_check(raw_df, FEATURE_COLUMNS, TARGET_COLUMN)

    # 2. Run Deterministic Safety Override Rule Test
    rule_verification = verify_safety_override_rules()

    # 3. Algorithm candidates and hyperparameter grids for nested CV
    models_config = {
        "Random Forest": {
            "estimator": RandomForestClassifier(random_state=RANDOM_STATE, class_weight="balanced"),
            "params": {
                "n_estimators": [50, 100],
                "max_depth": [4, 6, None],
                "min_samples_split": [2, 4]
            }
        },
        "Gradient Boosting": {
            "estimator": GradientBoostingClassifier(random_state=RANDOM_STATE),
            "params": {
                "n_estimators": [50, 100],
                "learning_rate": [0.05, 0.1],
                "max_depth": [3, 4]
            }
        },
        "Logistic Regression": {
            "estimator": LogisticRegression(random_state=RANDOM_STATE, max_iter=1000, class_weight="balanced"),
            "params": {
                "C": [0.1, 1.0, 10.0],
                "solver": ["lbfgs"]
            }
        }
    }

    # Outer cross-validation: 5-fold repeated 10 times = 50 folds
    rskf = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=RANDOM_STATE)

    model_eval_results = {}
    best_overall_model_name = None
    highest_f1 = -1.0

    primary_oof = {
        "y_true": [],
        "y_pred_model": [],
        "y_pred_system": []
    }

    for model_name, cfg in models_config.items():
        print(f"\nEvaluating {model_name} via Nested Repeated 5-Fold Cross-Validation...")
        fold_accs = []
        fold_w_precs = []
        fold_w_recs = []
        fold_w_f1s = []
        fold_m_f1s = []

        # System-level metrics (with safety override)
        fold_sys_accs = []
        fold_sys_w_f1s = []
        fold_sys_m_f1s = []
        fold_sys_urg_recalls = []
        fold_sys_urg_precs = []
        fold_sys_high_recalls = []
        fold_sys_high_precs = []

        oof_true = []
        oof_pred_model = []
        oof_pred_sys = []

        for fold_idx, (train_idx, val_idx) in enumerate(rskf.split(X, y)):
            X_train_f, X_val_f = X.iloc[train_idx], X.iloc[val_idx]
            y_train_f, y_val_f = y.iloc[train_idx], y.iloc[val_idx]

            # Inner CV for hyperparameter choice (nested, strictly unbiased)
            inner_cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=RANDOM_STATE + fold_idx)
            grid = GridSearchCV(
                estimator=cfg["estimator"],
                param_grid=cfg["params"],
                cv=inner_cv,
                scoring="f1_weighted",
                n_jobs=-1
            )
            grid.fit(X_train_f, y_train_f)
            best_fold_model = grid.best_estimator_

            # Pure Model predictions on out-of-fold validation set
            preds_model = best_fold_model.predict(X_val_f)

            # System-level predictions (Model + Safety Override)
            preds_system = []
            for i in range(len(X_val_f)):
                row_f = X_val_f.iloc[i]
                p_sys = apply_safety_override(row_f, preds_model[i])
                preds_system.append(p_sys)
            preds_system = np.array(preds_system)

            # Model metrics
            acc = accuracy_score(y_val_f, preds_model)
            w_prec, w_rec, w_f1, _ = precision_recall_fscore_support(y_val_f, preds_model, average="weighted", zero_division=0)
            _, _, m_f1, _ = precision_recall_fscore_support(y_val_f, preds_model, average="macro", zero_division=0)

            fold_accs.append(acc)
            fold_w_precs.append(w_prec)
            fold_w_recs.append(w_rec)
            fold_w_f1s.append(w_f1)
            fold_m_f1s.append(m_f1)

            # System metrics
            sys_acc = accuracy_score(y_val_f, preds_system)
            _, _, sys_w_f1, _ = precision_recall_fscore_support(y_val_f, preds_system, average="weighted", zero_division=0)
            _, _, sys_m_f1, _ = precision_recall_fscore_support(y_val_f, preds_system, average="macro", zero_division=0)

            rep_sys = classification_report(y_val_f, preds_system, output_dict=True, zero_division=0)
            urg_rec = rep_sys.get("Urgent Attention", {}).get("recall", 0.0)
            urg_prec = rep_sys.get("Urgent Attention", {}).get("precision", 0.0)
            high_rec = rep_sys.get("High Priority", {}).get("recall", 0.0)
            high_prec = rep_sys.get("High Priority", {}).get("precision", 0.0)

            fold_sys_accs.append(sys_acc)
            fold_sys_w_f1s.append(sys_w_f1)
            fold_sys_m_f1s.append(sys_m_f1)
            fold_sys_urg_recalls.append(urg_rec)
            fold_sys_urg_precs.append(urg_prec)
            fold_sys_high_recalls.append(high_rec)
            fold_sys_high_precs.append(high_prec)

            oof_true.extend(y_val_f)
            oof_pred_model.extend(preds_model)
            oof_pred_sys.extend(preds_system)

        mean_w_f1 = float(np.mean(fold_w_f1s))
        if mean_w_f1 > highest_f1:
            highest_f1 = mean_w_f1
            best_overall_model_name = model_name

        model_eval_results[model_name] = {
            "model_only_metrics": {
                "accuracy_mean": float(np.mean(fold_accs)),
                "accuracy_std": float(np.std(fold_accs)),
                "weighted_precision_mean": float(np.mean(fold_w_precs)),
                "weighted_precision_std": float(np.std(fold_w_precs)),
                "weighted_recall_mean": float(np.mean(fold_w_recs)),
                "weighted_recall_std": float(np.std(fold_w_recs)),
                "weighted_f1_mean": mean_w_f1,
                "weighted_f1_std": float(np.std(fold_w_f1s)),
                "macro_f1_mean": float(np.mean(fold_m_f1s)),
                "macro_f1_std": float(np.std(fold_m_f1s)),
            },
            "system_level_metrics": {
                "system_accuracy_mean": float(np.mean(fold_sys_accs)),
                "system_accuracy_std": float(np.std(fold_sys_accs)),
                "system_weighted_f1_mean": float(np.mean(fold_sys_w_f1s)),
                "system_weighted_f1_std": float(np.std(fold_sys_w_f1s)),
                "system_macro_f1_mean": float(np.mean(fold_sys_m_f1s)),
                "system_macro_f1_std": float(np.std(fold_sys_m_f1s)),
                "urgent_attention_recall_mean": float(np.mean(fold_sys_urg_recalls)),
                "urgent_attention_recall_std": float(np.std(fold_sys_urg_recalls)),
                "urgent_attention_precision_mean": float(np.mean(fold_sys_urg_precs)),
                "urgent_attention_precision_std": float(np.std(fold_sys_urg_precs)),
                "high_priority_recall_mean": float(np.mean(fold_sys_high_recalls)),
                "high_priority_recall_std": float(np.std(fold_sys_high_recalls)),
                "high_priority_precision_mean": float(np.mean(fold_sys_high_precs)),
                "high_priority_precision_std": float(np.std(fold_sys_high_precs))
            },
            "pooled_model_report": classification_report(oof_true, oof_pred_model, target_names=classes, output_dict=True, zero_division=0),
            "pooled_system_report": classification_report(oof_true, oof_pred_sys, target_names=classes, output_dict=True, zero_division=0),
            "pooled_system_confusion_matrix": confusion_matrix(oof_true, oof_pred_sys, labels=classes).tolist()
        }

        # Keep primary OOF from the selected best model (or default RF)
        if model_name == "Random Forest":
            primary_oof["y_true"] = oof_true
            primary_oof["y_pred_model"] = oof_pred_model
            primary_oof["y_pred_system"] = oof_pred_sys

    # If another model won, record its OOF
    if best_overall_model_name and best_overall_model_name != "Random Forest":
        primary_oof["y_true"] = oof_true
        primary_oof["y_pred_model"] = oof_pred_model
        primary_oof["y_pred_system"] = oof_pred_sys

    print(f"\nComparison complete. Best model by Weighted F1: {best_overall_model_name} ({highest_f1:.4f})")

    # 4. Train final production model on 100% of data using GridSearch
    print(f"\nTraining production model ({best_overall_model_name}) on 100% of v1 dataset...")
    prod_config = models_config[best_overall_model_name]
    final_grid = GridSearchCV(
        estimator=prod_config["estimator"],
        param_grid=prod_config["params"],
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=RANDOM_STATE),
        scoring="f1_weighted",
        n_jobs=-1
    )
    final_grid.fit(X, y)
    final_model = final_grid.best_estimator_
    best_hyperparams = final_grid.best_params_
    print("Optimal hyperparameters on full dataset:", best_hyperparams)

    # 5. Secondary Evaluation: Stratified 80/20 Holdout
    X_train_h, X_test_h, y_train_h, y_test_h = train_test_split(
        X, y, test_size=0.20, random_state=RANDOM_STATE, stratify=y
    )
    holdout_model = GridSearchCV(
        estimator=prod_config["estimator"],
        param_grid=prod_config["params"],
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=RANDOM_STATE),
        scoring="f1_weighted",
        n_jobs=-1
    )
    holdout_model.fit(X_train_h, y_train_h)
    best_holdout_estimator = holdout_model.best_estimator_
    holdout_preds_raw = best_holdout_estimator.predict(X_test_h)

    # Apply safety override to holdout
    holdout_preds_sys = []
    for i in range(len(X_test_h)):
        holdout_preds_sys.append(apply_safety_override(X_test_h.iloc[i], holdout_preds_raw[i]))
    holdout_preds_sys = np.array(holdout_preds_sys)

    h_acc = accuracy_score(y_test_h, holdout_preds_sys)
    h_wprec, h_wrec, h_wf1, _ = precision_recall_fscore_support(y_test_h, holdout_preds_sys, average="weighted", zero_division=0)
    _, _, h_mf1, _ = precision_recall_fscore_support(y_test_h, holdout_preds_sys, average="macro", zero_division=0)

    holdout_metrics = {
        "train_samples": int(len(X_train_h)),
        "test_samples": int(len(X_test_h)),
        "test_size_ratio": 0.20,
        "system_accuracy": float(h_acc),
        "system_weighted_precision": float(h_wprec),
        "system_weighted_recall": float(h_wrec),
        "system_weighted_f1": float(h_wf1),
        "system_macro_f1": float(h_mf1),
        "classification_report": classification_report(y_test_h, holdout_preds_sys, target_names=classes, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_test_h, holdout_preds_sys, labels=classes).tolist()
    }

    # 6. Save model binary
    model_payload = {
        "model": final_model,
        "model_architecture": best_overall_model_name,
        "feature_names": FEATURE_COLUMNS,
        "classes": list(final_model.classes_),
        "hyperparameters": best_hyperparams,
        "random_state": RANDOM_STATE
    }
    joblib.dump(model_payload, MODEL_PATH)
    print(f"Serialized production model to {MODEL_PATH}")

    # 7. Save comprehensive metrics JSON
    full_metrics = {
        "dataset_metadata": {
            "dataset_file": "data/symptoms.csv",
            "total_samples": total_samples,
            "features_count": len(FEATURE_COLUMNS),
            "features_list": FEATURE_COLUMNS,
            "classes": classes,
            "class_distribution": y.value_counts().to_dict(),
            "is_clinically_validated": False,
            "dataset_nature": "Prototype/Educational dataset for academic triage decision support (v1 baseline, 16 clinical symptoms)."
        },
        "selected_production_model": best_overall_model_name,
        "selected_hyperparameters": best_hyperparams,
        "evaluation_protocol": {
            "outer_cv": "RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42)",
            "inner_cv": "GridSearchCV(StratifiedKFold(n_splits=3), scoring='f1_weighted')",
            "nested_cv_iterations": 50
        },
        "deterministic_rule_verification": rule_verification,
        "models_comparison": model_eval_results,
        "headline_system_metrics": model_eval_results[best_overall_model_name]["system_level_metrics"],
        "headline_model_only_metrics": model_eval_results[best_overall_model_name]["model_only_metrics"],
        "secondary_holdout_metrics": holdout_metrics
    }

    with open(METRICS_PATH, "w") as f:
        json.dump(full_metrics, f, indent=4)
    print(f"Saved comprehensive metrics payload to {METRICS_PATH}")

    # 8. Generate High-Resolution Figures
    generate_figures(model_eval_results, best_overall_model_name, primary_oof, classes)

    return full_metrics


def generate_figures(models_results: dict, best_model_name: str, primary_oof: dict, classes: list):
    """Generate high-resolution publication charts in docs/figures/."""
    plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")

    # --- Figure 1: Model Comparison Bar Chart (Nested CV with Error Bars) ---
    fig, ax = plt.subplots(figsize=(10, 6), dpi=300)
    model_names = list(models_results.keys())
    x = np.arange(len(model_names))
    width = 0.22

    acc_means = [models_results[m]["model_only_metrics"]["accuracy_mean"] * 100 for m in model_names]
    acc_stds = [models_results[m]["model_only_metrics"]["accuracy_std"] * 100 for m in model_names]

    f1_means = [models_results[m]["model_only_metrics"]["weighted_f1_mean"] * 100 for m in model_names]
    f1_stds = [models_results[m]["model_only_metrics"]["weighted_f1_std"] * 100 for m in model_names]

    sys_f1_means = [models_results[m]["system_level_metrics"]["system_weighted_f1_mean"] * 100 for m in model_names]
    sys_f1_stds = [models_results[m]["system_level_metrics"]["system_weighted_f1_std"] * 100 for m in model_names]

    rects1 = ax.bar(x - width, acc_means, width, yerr=acc_stds, capsize=5, label="Model Accuracy", color="#3b82f6", alpha=0.9)
    rects2 = ax.bar(x, f1_means, width, yerr=f1_stds, capsize=5, label="Model Weighted F1", color="#10b981", alpha=0.9)
    rects3 = ax.bar(x + width, sys_f1_means, width, yerr=sys_f1_stds, capsize=5, label="System Weighted F1 (+ Safety Override)", color="#f59e0b", alpha=0.9)

    ax.set_ylabel("Performance (%)", fontsize=12, fontweight="bold")
    ax.set_title("Algorithm Comparison: Nested Repeated 5-Fold Cross-Validation (50 Iterations, v1 Data)", fontsize=13, fontweight="bold", pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels(model_names, fontsize=11, fontweight="bold")
    ax.set_ylim(0, 110)
    ax.legend(loc="lower right", fontsize=10)

    for rects in [rects1, rects2, rects3]:
        for rect in rects:
            height = rect.get_height()
            ax.annotate(f"{height:.1f}%",
                        xy=(rect.get_x() + rect.get_width() / 2, height),
                        xytext=(0, 4), textcoords="offset points",
                        ha="center", va="bottom", fontsize=9, fontweight="bold")

    fig.tight_layout()
    comp_path = os.path.join(FIGURES_DIR, "model_comparison.png")
    fig.savefig(comp_path, dpi=300)
    plt.close(fig)
    print(f"Generated {comp_path}")

    # Figure 1b: metrics_bar.png
    fig_mb, ax_mb = plt.subplots(figsize=(9, 5), dpi=300)
    headline_m = models_results[best_model_name]["system_level_metrics"]
    metrics_labels = ["System Accuracy", "System Weighted F1", "System Macro F1", "Urgent Recall", "Urgent Precision"]
    metrics_vals = [
        headline_m["system_accuracy_mean"] * 100,
        headline_m["system_weighted_f1_mean"] * 100,
        headline_m["system_macro_f1_mean"] * 100,
        headline_m["urgent_attention_recall_mean"] * 100,
        headline_m["urgent_attention_precision_mean"] * 100
    ]
    metrics_errs = [
        headline_m["system_accuracy_std"] * 100,
        headline_m["system_weighted_f1_std"] * 100,
        headline_m["system_macro_f1_std"] * 100,
        headline_m["urgent_attention_recall_std"] * 100,
        headline_m["urgent_attention_precision_std"] * 100
    ]
    colors = ["#2563eb", "#059669", "#7c3aed", "#dc2626", "#ea580c"]
    bars = ax_mb.bar(metrics_labels, metrics_vals, yerr=metrics_errs, capsize=6, color=colors, alpha=0.9)
    ax_mb.set_ylabel("Score (%)", fontsize=11, fontweight="bold")
    ax_mb.set_title(f"Production System Performance: {best_model_name} + Red-Flag Safety Override\n(Mean ± Std across 50 Repeated 5-Fold Folds on v1 Data)", fontsize=12, fontweight="bold")
    ax_mb.set_ylim(0, 115)
    for bar in bars:
        h = bar.get_height()
        ax_mb.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=9, fontweight="bold")
    fig_mb.tight_layout()
    mb_path = os.path.join(FIGURES_DIR, "metrics_bar.png")
    fig_mb.savefig(mb_path, dpi=300)
    plt.close(fig_mb)
    print(f"Generated {mb_path}")

    # --- Figure 2: Confusion Matrix (System-Level Pooled Out-of-Fold) ---
    cm_sys = np.array(models_results[best_model_name]["pooled_system_confusion_matrix"])
    cm_norm = cm_sys.astype("float") / np.maximum(cm_sys.sum(axis=1)[:, np.newaxis], 1e-12)

    fig_cm, ax_cm = plt.subplots(figsize=(8, 6.5), dpi=300)
    annot = np.empty_like(cm_sys).astype(str)
    for i in range(len(classes)):
        for j in range(len(classes)):
            annot[i, j] = f"{cm_sys[i, j]}\n({cm_norm[i, j]:.1%})"

    sns.heatmap(cm_norm, annot=annot, fmt="", cmap="Blues", cbar=True,
                xticklabels=classes, yticklabels=classes, ax=ax_cm,
                linewidths=1.0, linecolor="#cbd5e1")
    ax_cm.set_title(f"Pooled Out-of-Fold Confusion Matrix (System-Level: {best_model_name} + Override)\n(N=480 Pooled Validation Samples across 50 Folds)", fontsize=11, fontweight="bold", pad=12)
    ax_cm.set_xlabel("Predicted Priority Class", fontsize=11, fontweight="bold")
    ax_cm.set_ylabel("Actual Ground Truth Priority", fontsize=11, fontweight="bold")
    plt.setp(ax_cm.get_xticklabels(), rotation=20, ha="right", fontsize=9)
    plt.setp(ax_cm.get_yticklabels(), rotation=0, fontsize=9)
    fig_cm.tight_layout()
    cm_path = os.path.join(FIGURES_DIR, "confusion_matrix.png")
    fig_cm.savefig(cm_path, dpi=300)
    plt.close(fig_cm)
    print(f"Generated {cm_path}")

    # --- Figure 3: Per-Class F1 Score (Model-Only vs System-Level) ---
    rep_mod = models_results[best_model_name]["pooled_model_report"]
    rep_sys = models_results[best_model_name]["pooled_system_report"]

    fig_f1, ax_f1 = plt.subplots(figsize=(8.5, 5.5), dpi=300)
    x = np.arange(len(classes))
    width = 0.35

    mod_f1s = [rep_mod[c]["f1-score"] * 100 for c in classes]
    sys_f1s = [rep_sys[c]["f1-score"] * 100 for c in classes]

    r1 = ax_f1.bar(x - width/2, mod_f1s, width, label="Pure Model (No Override)", color="#64748b", alpha=0.9)
    r2 = ax_f1.bar(x + width/2, sys_f1s, width, label="System-Level (+ Safety Override)", color="#0284c7", alpha=0.9)

    ax_f1.set_ylabel("F1 Score (%)", fontsize=11, fontweight="bold")
    ax_f1.set_title(f"Per-Class F1 Performance: Pure Machine Learning vs Full Clinical System\n({best_model_name} on v1 Data)", fontsize=12, fontweight="bold", pad=12)
    ax_f1.set_xticks(x)
    ax_f1.set_xticklabels(classes, fontsize=10, fontweight="bold")
    ax_f1.set_ylim(0, 115)
    ax_f1.legend(loc="lower right", fontsize=10)

    for r in [r1, r2]:
        for bar in r:
            h = bar.get_height()
            ax_f1.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=9, fontweight="bold")

    fig_f1.tight_layout()
    f1_path = os.path.join(FIGURES_DIR, "per_class_f1.png")
    fig_f1.savefig(f1_path, dpi=300)
    plt.close(fig_f1)
    print(f"Generated {f1_path}")


if __name__ == "__main__":
    train_and_evaluate()
