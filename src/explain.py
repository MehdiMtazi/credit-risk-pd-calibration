"""Interpretability (SHAP) and false-negative error analysis. Validation data only, never Test."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.model_selection import train_test_split

from data_prep import RANDOM_STATE, ROOT

FIG = ROOT / "report" / "figures"
DPI = 200


def shap_summary(model, X_val: pd.DataFrame, y_val: pd.Series, n: int = 2000) -> dict:
    """SHAP values of a fitted (preprocessor + tree classifier) pipeline on a stratified Validation sample.

    Values are in log-odds of the class-weighted raw model (before calibration), so they explain
    the ranking, not the calibrated PD level.
    """
    X_s, _, y_s, _ = train_test_split(X_val, y_val, train_size=n, stratify=y_val, random_state=RANDOM_STATE)
    Z = model.named_steps["prep"].transform(X_s)
    sv = shap.TreeExplainer(model.named_steps["clf"]).shap_values(Z)
    shap.summary_plot(sv, Z, show=False, max_display=15, plot_size=(9.5, 6.5))
    plt.title(f"SHAP summary - XGBoost (stratified Validation sample, n={len(Z):,})")
    plt.xlabel("SHAP value (impact on the log-odds of default, raw class-weighted model)")
    plt.tight_layout()
    plt.savefig(FIG / "shap_summary.png", dpi=DPI)
    plt.close("all")
    mean_abs = pd.Series(np.abs(sv).mean(axis=0), index=Z.columns).sort_values(ascending=False)
    return {"n_sample": int(len(Z)), "n_defaults_in_sample": int(y_s.sum()),
            "mean_abs_shap": {k: round(float(v), 5) for k, v in mean_abs.items()}}


def error_analysis(model, X_val: pd.DataFrame, y_val: pd.Series, p: np.ndarray, thr: float) -> dict:
    """Compare accepted defaulters (false negatives) with accepted good borrowers (true negatives).

    The rule 'accept if calibrated PD <= thr' predicts 'no default' for accepted applicants, so
    FN = accepted and defaulted, TN = accepted and repaid. Feature values are the preprocessed ones.
    """
    Z = model.named_steps["prep"].transform(X_val)
    y = y_val.to_numpy()
    accepted = p <= thr
    fn, tn = accepted & (y == 1), accepted & (y == 0)
    std_acc = Z[accepted].std().replace(0, np.nan)
    rows = {}
    for c in Z.columns:
        m_fn, m_tn = float(Z.loc[fn, c].mean()), float(Z.loc[tn, c].mean())
        rows[c] = {"fn_mean": m_fn, "tn_mean": m_tn,
                   "ratio_fn_over_tn": (m_fn / m_tn) if m_tn else None,
                   "std_diff": float((m_fn - m_tn) / std_acc[c]) if std_acc[c] == std_acc[c] else 0.0}
    ranked = sorted(rows, key=lambda c: -abs(rows[c]["std_diff"]))
    return {
        "cutoff": float(thr), "n_accepted": int(accepted.sum()),
        "n_false_negative": int(fn.sum()), "n_true_negative": int(tn.sum()),
        "fn_rate_among_accepted": float(fn.sum() / accepted.sum()),
        "share_of_all_defaulters_accepted": float(fn.sum() / y.sum()),
        "mean_calibrated_pd_fn": float(p[fn].mean()), "mean_calibrated_pd_tn": float(p[tn].mean()),
        "features_ranked_by_abs_std_diff": ranked,
        "features": rows,
    }
