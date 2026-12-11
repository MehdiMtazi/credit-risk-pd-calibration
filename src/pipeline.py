"""Block 2: baseline, advanced models, calibration, profit-based cut-off, single Test evaluation.

Usage:  python src/pipeline.py        (about 1-2 minutes on CPU)

Data discipline
---------------
* Train (60%)  : fit every model; 5-fold CV for the baseline.
* Val   (20%)  : compare models, fit calibrators, choose the cut-off. Calibration quality is
                 measured on out-of-fold Val predictions so the calibrator never scores itself.
* Test  (20%)  : evaluated ONCE, in `evaluate_test_once`, for a set of models fixed beforehand.
"""
from __future__ import annotations

import json
import platform
import time
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import sklearn
from lightgbm import LGBMClassifier
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             precision_recall_curve, roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from data_prep import (RANDOM_STATE, ROOT, CreditPreprocessor, clean_deterministic, load_raw,
                       split_60_20_20)
from explain import error_analysis, shap_summary

# numpy 2.0.x + Apple Accelerate raises spurious "divide by zero / overflow / invalid value in
# matmul" warnings even when the result is exact (checked: matmul == einsum == long-double sum).
warnings.filterwarnings("ignore", message=".*encountered in matmul")

FIG = ROOT / "report" / "figures"
RES = ROOT / "results"
FIG.mkdir(parents=True, exist_ok=True)
RES.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid", context="notebook")
DPI = 200
PROB_CLIP = 1e-6  # clip applied only inside log-loss, so isotonic 0/1 outputs stay finite

# ---------------------------------------------------------------------------------------
# Business assumptions. The dataset has NO loan amounts or margins: these are ILLUSTRATIVE
# assumptions chosen by the author and must be presented as such, never as observed data.
# ---------------------------------------------------------------------------------------
BUSINESS = {
    "exposure_at_default": 10_000.0,   # loan size
    "lgd": 0.60,                       # share of exposure lost when a borrower defaults
    "revenue_if_repaid": 1_000.0,      # net margin earned on a loan that is repaid
    "max_default_rate": 0.025,         # cap on the (expected) default rate of accepted loans
}
SENS_LGD = [0.40, 0.60, 0.80]
SENS_CAP = [0.015, 0.02, 0.025, 0.03, 0.05, 1.00]  # 1.00 = no constraint


# ============================== metrics ==============================================
def ece(y, p, bins: int = 10) -> float:
    """Expected calibration error with equal-frequency bins."""
    order = np.argsort(p)
    chunks = np.array_split(order, bins)
    return float(sum(len(c) / len(p) * abs(y[c].mean() - p[c].mean()) for c in chunks))


def score_metrics(y, p) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    fpr, tpr, _ = roc_curve(y, p)
    auc = roc_auc_score(y, p)
    return {
        "roc_auc": float(auc), "gini": float(2 * auc - 1), "ks": float(np.max(tpr - fpr)),
        "pr_auc": float(average_precision_score(y, p)), "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, np.clip(p, PROB_CLIP, 1 - PROB_CLIP))),
        "ece": ece(y, p), "mean_pred": float(p.mean()), "base_rate": float(y.mean()),
    }


# ============================== models ===============================================
def make_models(scale_pos_weight: float) -> dict:
    """Baseline + 3 advanced models. Tree models are re-weighted for the rare class, which
    deliberately distorts their probabilities: that is what calibration must repair."""
    def tree_pipe(clf):
        return Pipeline([("prep", CreditPreprocessor(enrich=True)), ("clf", clf)])

    return {
        "LogReg_L2": Pipeline([
            ("prep", CreditPreprocessor()), ("scale", StandardScaler()),
            ("clf", LogisticRegression(penalty="l2", C=1.0, max_iter=1000, random_state=RANDOM_STATE))]),
        # Same model as the baseline but on engineered features (p99 caps and ratios learned on Train).
        "LogReg_L2_enriched": Pipeline([
            ("prep", CreditPreprocessor(enrich=True)), ("scale", StandardScaler()),
            ("clf", LogisticRegression(penalty="l2", C=1.0, max_iter=1000, random_state=RANDOM_STATE))]),
        "RandomForest": tree_pipe(RandomForestClassifier(
            n_estimators=300, max_depth=10, min_samples_leaf=50, max_features="sqrt",
            class_weight="balanced", n_jobs=-1, random_state=RANDOM_STATE)),
        "LightGBM": tree_pipe(LGBMClassifier(
            n_estimators=300, learning_rate=0.05, num_leaves=31, min_child_samples=100,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0,
            class_weight="balanced", n_jobs=-1, random_state=RANDOM_STATE, verbose=-1)),
        "XGBoost": tree_pipe(XGBClassifier(
            n_estimators=300, learning_rate=0.05, max_depth=4, min_child_weight=10,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=5.0, scale_pos_weight=scale_pos_weight,
            tree_method="hist", eval_metric="logloss", n_jobs=-1, random_state=RANDOM_STATE)),
    }


def cv_baseline(model, X, y) -> dict:
    """5-fold stratified CV of the baseline on Train only."""
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    folds = []
    for tr, va in skf.split(X, y):
        m = clone(model).fit(X.iloc[tr], y.iloc[tr])
        folds.append(score_metrics(y.iloc[va].to_numpy(), m.predict_proba(X.iloc[va])[:, 1]))
    keys = ["roc_auc", "gini", "ks", "pr_auc", "brier", "log_loss", "ece"]
    return {k: {"mean": float(np.mean([f[k] for f in folds])),
                "std": float(np.std([f[k] for f in folds]))} for k in keys}


def calibrate_oof(model, X_val, y_val, method: str) -> np.ndarray:
    """Out-of-fold calibrated probabilities on Val: for each of 5 folds, a calibrator is fitted
    on 4/5 of Val (base model frozen, trained on Train) and applied to the held-out 1/5."""
    out = np.zeros(len(y_val))
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    for tr, te in skf.split(X_val, y_val):
        cal = CalibratedClassifierCV(FrozenEstimator(model), method=method)
        cal.fit(X_val.iloc[tr], y_val.iloc[tr])
        out[te] = cal.predict_proba(X_val.iloc[te])[:, 1]
    return out


# ============================== business decision ====================================
def optimize_cutoff(p, R: float, L: float, cap: float) -> dict:
    """Accept applicants in increasing PD order; keep the cut-off that maximises expected net
    profit  sum[(1-p)*R - p*L]  subject to  mean PD of accepted <= cap."""
    order = np.argsort(p)
    ps = p[order]
    k = np.arange(1, len(p) + 1)
    cum_profit = np.cumsum((1 - ps) * R - ps * L)
    cum_pd = np.cumsum(ps) / k
    ok = cum_pd <= cap
    if not ok.any():
        return {"threshold": 0.0, "accept_rate": 0.0, "expected_profit": 0.0, "feasible": False}
    i = int(np.argmax(np.where(ok, cum_profit, -np.inf)))
    return {"threshold": float(ps[i]), "accept_rate": float((i + 1) / len(p)),
            "expected_profit": float(cum_profit[i]), "expected_default_rate": float(cum_pd[i]),
            "feasible": True}


def realized(y, p, thr: float, R: float, L: float) -> dict:
    """Realised outcome of the rule 'accept if PD <= thr' against the true labels."""
    y = np.asarray(y)
    acc = p <= thr
    n_acc = int(acc.sum())
    profit = float(np.where(y[acc] == 0, R, -L).sum())
    return {"n_accepted": n_acc, "accept_rate": float(n_acc / len(y)),
            "default_rate_accepted": float(y[acc].mean()) if n_acc else 0.0,
            "realized_profit": profit, "profit_per_applicant": float(profit / len(y))}


def expected_profit(p, thr: float, R: float, L: float) -> float:
    acc = p <= thr
    return float(((1 - p[acc]) * R - p[acc] * L).sum())


# ============================== final, single Test evaluation ========================
def evaluate_test_once(frozen: dict, X_te, y_te) -> dict:
    """The ONLY function that touches the Test set. Everything it needs was fixed on Train/Val."""
    R, L = BUSINESS["revenue_if_repaid"], BUSINESS["exposure_at_default"] * BUSINESS["lgd"]
    y = y_te.to_numpy()
    p_base = frozen["baseline"].predict_proba(X_te)[:, 1]
    p_base_cal = frozen["baseline_cal"].predict_proba(X_te)[:, 1]
    p_enr_raw = frozen["enr_raw"].predict_proba(X_te)[:, 1]
    p_enr_cal = frozen["enr_cal"].predict_proba(X_te)[:, 1]
    p_raw = frozen["final_raw"].predict_proba(X_te)[:, 1]
    p_cal = frozen["final_cal"].predict_proba(X_te)[:, 1]
    res = {
        "metrics": {"baseline_LogReg_L2": score_metrics(y, p_base),
                    "baseline_LogReg_L2_calibrated_isotonic": score_metrics(y, p_base_cal),
                    "LogReg_L2_enriched_raw": score_metrics(y, p_enr_raw),
                    "LogReg_L2_enriched_calibrated_isotonic": score_metrics(y, p_enr_cal),
                    f"{frozen['name']}_raw": score_metrics(y, p_raw),
                    f"{frozen['name']}_calibrated_{frozen['method']}": score_metrics(y, p_cal)},
        "profit": {
            "accept_all": realized(y, np.zeros(len(y)), 1.0, R, L),
            "baseline_LogReg_L2": {**realized(y, p_base, frozen["thr_base"], R, L),
                                   "threshold": frozen["thr_base"]},
            "baseline_LogReg_L2_calibrated": {**realized(y, p_base_cal, frozen["thr_base_cal"], R, L),
                                              "threshold": frozen["thr_base_cal"]},
            "LogReg_L2_enriched_calibrated": {**realized(y, p_enr_cal, frozen["thr_enr_cal"], R, L),
                                              "threshold": frozen["thr_enr_cal"]},
            "final_raw_uncalibrated": {**realized(y, p_raw, frozen["thr_raw"], R, L),
                                       "threshold": frozen["thr_raw"],
                                       "expected_profit_claimed": expected_profit(p_raw, frozen["thr_raw"], R, L)},
            "final_calibrated": {**realized(y, p_cal, frozen["thr_cal"], R, L),
                                 "threshold": frozen["thr_cal"],
                                 "expected_profit_claimed": expected_profit(p_cal, frozen["thr_cal"], R, L)},
        },
    }
    res["_probs"] = {"raw": p_raw, "cal": p_cal, "y": y}
    return res


# ============================== figures ==============================================
def save(name: str) -> None:
    plt.tight_layout()
    plt.savefig(FIG / name, dpi=DPI)
    plt.close()


def fig_roc_pr(y_val, val_raw: dict, final_label: str, final_oof) -> None:
    for kind, fname in [("roc", "roc_curves.png"), ("pr", "pr_curves.png")]:
        fig, ax = plt.subplots(figsize=(6.5, 5.2))
        curves = dict(val_raw)
        curves[final_label] = final_oof
        for name, p in curves.items():
            if kind == "roc":
                fpr, tpr, _ = roc_curve(y_val, p)
                ax.plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(y_val, p):.3f})",
                        ls="--" if name == final_label else "-")
            else:
                pr, rc, _ = precision_recall_curve(y_val, p)
                ax.plot(rc, pr, label=f"{name} (AP {average_precision_score(y_val, p):.3f})",
                        ls="--" if name == final_label else "-")
        if kind == "roc":
            ax.plot([0, 1], [0, 1], color="grey", lw=0.8)
            ax.set(xlabel="False positive rate", ylabel="True positive rate", title="ROC curves (Validation)")
        else:
            ax.axhline(y_val.mean(), color="grey", lw=0.8, label="No-skill")
            ax.set(xlabel="Recall", ylabel="Precision", title="Precision-recall curves (Validation)")
        ax.legend(fontsize=8)
        save(fname)


def fig_calibration_grid(y_val, variants: dict) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    for ax in axes.ravel()[len(variants):]:
        ax.axis("off")
    for ax, (name, probs) in zip(axes.ravel(), variants.items()):
        hi = 0.0
        for label, p in probs.items():
            frac, mean_p = calibration_curve(y_val, p, n_bins=10, strategy="quantile")
            ax.plot(mean_p, frac, marker="o", ms=4, label=label)
            hi = max(hi, mean_p.max(), frac.max())
        ax.plot([0, hi], [0, hi], color="grey", lw=0.8, ls=":")
        ax.set(title=name, xlabel="Mean predicted PD", ylabel="Observed default rate")
        ax.legend(fontsize=8)
    fig.suptitle("Reliability diagrams on Validation: raw vs Platt vs isotonic (out-of-fold)", y=1.0)
    save("calibration_before_after.png")


def fig_profit(p_val, y_val, R, L, cap, opt, label) -> None:
    order = np.argsort(p_val)
    ps = p_val[order]
    k = np.arange(1, len(ps) + 1)
    cum_profit = np.cumsum((1 - ps) * R - ps * L)
    cum_pd = np.cumsum(ps) / k
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.plot(ps, cum_profit / 1e6, color="#4C72B0")
    ax.set(xlabel="Cut-off on calibrated PD (accept if PD <= cut-off)", ylabel="Expected net profit (M, Validation)",
           title=f"Expected profit vs cut-off ({label})", xlim=(0, min(0.5, ps.max())))
    ax2 = ax.twinx()
    ax2.plot(ps, cum_pd * 100, color="#C44E52", ls="--")
    ax2.axhline(cap * 100, color="#C44E52", lw=0.8, ls=":")
    ax2.set_ylabel("Expected default rate of accepted (%)", color="#C44E52")
    ax2.grid(False)
    ax.axvline(opt["threshold"], color="black", lw=1)
    ax.annotate(f"chosen cut-off {opt['threshold']:.3f}\naccept {opt['accept_rate']*100:.1f}%",
                (opt["threshold"], ax.get_ylim()[0]), xytext=(8, 14), textcoords="offset points")
    save("profit_vs_threshold.png")


def fig_sensitivity(rows: list) -> None:
    df = pd.DataFrame(rows)
    df["cap_label"] = df["max_default_rate"].map(lambda c: "none" if c >= 1 else f"{c*100:.1f}%")
    col_order = [("none" if c >= 1 else f"{c*100:.1f}%") for c in SENS_CAP]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for ax, col, title, fmt in [(axes[0], "accept_rate", "Acceptance rate (Val)", ".2f"),
                                (axes[1], "profit_per_applicant", "Realised profit per applicant (Val)", ".0f")]:
        piv = df.pivot(index="lgd", columns="cap_label", values=col)[col_order]
        sns.heatmap(piv, annot=True, fmt=fmt, cmap="YlGnBu", ax=ax, cbar=False)
        ax.set(title=title, xlabel="Max default rate of accepted loans", ylabel="LGD")
    save("profit_sensitivity.png")


def fig_importance(imp: pd.DataFrame, label: str) -> None:
    imp = imp.sort_values("mean")
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.barh(imp.index, imp["mean"], xerr=imp["std"], color="#4C72B0")
    ax.set(xlabel="Drop in ROC-AUC when the feature is shuffled (Validation)",
           title=f"Permutation feature importance ({label})")
    save("feature_importance.png")


def fig_test_calibration(t: dict, label: str) -> None:
    fig, ax = plt.subplots(figsize=(5.8, 5.2))
    hi = 0.0
    for lab, p in [("Raw (class-weighted)", t["raw"]), (f"Calibrated ({label})", t["cal"])]:
        frac, mean_p = calibration_curve(t["y"], p, n_bins=10, strategy="quantile")
        ax.plot(mean_p, frac, marker="o", ms=4, label=lab)
        hi = max(hi, mean_p.max(), frac.max())
    ax.plot([0, hi], [0, hi], color="grey", lw=0.8, ls=":")
    ax.set(xlabel="Mean predicted PD", ylabel="Observed default rate", title="Final model on Test: reliability")
    ax.legend()
    save("calibration_test_final.png")


# ============================== main =================================================
def run() -> dict:
    t0 = time.time()
    raw = load_raw()
    clean = clean_deterministic(raw)
    X_tr, X_val, X_te, y_tr, y_val, y_te = split_60_20_20(clean)
    pos_weight = float((y_tr == 0).sum() / (y_tr == 1).sum())
    models = make_models(pos_weight)
    out: dict = {
        "config": {"random_state": RANDOM_STATE, "scale_pos_weight_train": pos_weight,
                   "business_assumptions_ILLUSTRATIVE": BUSINESS,
                   "split": {"train": len(y_tr), "val": len(y_val), "test": len(y_te)}},
        "models": {},
    }

    # --- baseline CV (Train only) ---
    out["baseline_cv_5fold_train"] = cv_baseline(models["LogReg_L2"], X_tr, y_tr)
    print("Baseline 5-fold CV AUC: %.4f +/- %.4f" % (
        out["baseline_cv_5fold_train"]["roc_auc"]["mean"], out["baseline_cv_5fold_train"]["roc_auc"]["std"]))

    # --- fit all on Train; raw metrics on Train and Val; calibration comparison on Val ---
    val_raw, cal_oof = {}, {}
    for name, m in models.items():
        t1 = time.time()
        m.fit(X_tr, y_tr)
        p_tr = m.predict_proba(X_tr)[:, 1]
        p_val = m.predict_proba(X_val)[:, 1]
        assert np.isfinite(p_val).all()
        val_raw[name] = p_val
        entry = {"train_raw": score_metrics(y_tr, p_tr), "val_raw": score_metrics(y_val, p_val),
                 "fit_seconds": round(time.time() - t1, 1)}
        cal_oof[name] = {"raw": p_val}
        for method in ["sigmoid", "isotonic"]:
            p_c = calibrate_oof(m, X_val, y_val, method)
            cal_oof[name][method] = p_c
            entry[f"val_oof_{method}"] = score_metrics(y_val, p_c)
        out["models"][name] = entry
        print(f"{name:13s} Val AUC {entry['val_raw']['roc_auc']:.4f} | Brier raw {entry['val_raw']['brier']:.4f}"
              f" sig {entry['val_oof_sigmoid']['brier']:.4f} iso {entry['val_oof_isotonic']['brier']:.4f}"
              f" | {entry['fit_seconds']}s")

    # --- selection rule fixed in advance: lowest out-of-fold Val Brier among calibrated variants ---
    cands = [(n, mth, out["models"][n][f"val_oof_{mth}"]["brier"])
             for n in models for mth in ["sigmoid", "isotonic"]]
    best_name, best_method, best_brier = min(cands, key=lambda t: t[2])
    out["selection"] = {"rule": "lowest out-of-fold Validation Brier among calibrated variants",
                        "selected_model": best_name, "selected_method": best_method,
                        "val_oof_brier": best_brier,
                        "candidates": [{"model": n, "method": m_, "val_oof_brier": b} for n, m_, b in cands]}
    print(f"Selected: {best_name} + {best_method} (Val OOF Brier {best_brier:.4f})")

    # --- final calibrator fitted on the full Val set (base model frozen) ---
    final_raw = models[best_name]
    final_cal = CalibratedClassifierCV(FrozenEstimator(final_raw), method=best_method).fit(X_val, y_val)
    p_oof_final = cal_oof[best_name][best_method]
    p_raw_final = cal_oof[best_name]["raw"]

    # --- profit-optimal cut-off on Validation ---
    R = BUSINESS["revenue_if_repaid"]
    L = BUSINESS["exposure_at_default"] * BUSINESS["lgd"]
    cap = BUSINESS["max_default_rate"]
    yv = y_val.to_numpy()
    opt_cal = optimize_cutoff(p_oof_final, R, L, cap)
    opt_raw = optimize_cutoff(p_raw_final, R, L, cap)
    opt_base = optimize_cutoff(val_raw["LogReg_L2"], R, L, cap)
    p_base_cal_oof = cal_oof["LogReg_L2"]["isotonic"]
    opt_base_cal = optimize_cutoff(p_base_cal_oof, R, L, cap)
    base_cal = CalibratedClassifierCV(FrozenEstimator(models["LogReg_L2"]), method="isotonic").fit(X_val, y_val)
    p_enr_cal_oof = cal_oof["LogReg_L2_enriched"]["isotonic"]
    opt_enr_cal = optimize_cutoff(p_enr_cal_oof, R, L, cap)
    enr_cal = CalibratedClassifierCV(FrozenEstimator(models["LogReg_L2_enriched"]), method="isotonic").fit(X_val, y_val)
    out["business_val"] = {
        "loss_per_default": L, "revenue_per_repaid_loan": R, "max_default_rate": cap,
        "break_even_pd": R / (R + L),
        "accept_all": realized(yv, np.zeros(len(yv)), 1.0, R, L),
        "baseline_LogReg_L2": {**opt_base, **realized(yv, val_raw["LogReg_L2"], opt_base["threshold"], R, L)},
        "baseline_LogReg_L2_calibrated_oof": {**opt_base_cal, **realized(yv, p_base_cal_oof, opt_base_cal["threshold"], R, L)},
        "LogReg_L2_enriched_calibrated_oof": {**opt_enr_cal, **realized(yv, p_enr_cal_oof, opt_enr_cal["threshold"], R, L)},
        "final_raw_uncalibrated": {**opt_raw, **realized(yv, p_raw_final, opt_raw["threshold"], R, L)},
        "final_calibrated_oof": {**opt_cal, **realized(yv, p_oof_final, opt_cal["threshold"], R, L)},
    }
    sens = []
    for lgd in SENS_LGD:
        for c in SENS_CAP:
            Ls = BUSINESS["exposure_at_default"] * lgd
            o = optimize_cutoff(p_oof_final, R, Ls, c)
            r = realized(yv, p_oof_final, o["threshold"], R, Ls)
            sens.append({"lgd": lgd, "max_default_rate": c, "threshold": o["threshold"],
                         "expected_profit": o["expected_profit"], **r})
    out["sensitivity_val"] = sens

    # --- feature importance (permutation, Validation, base model) ---
    pi = permutation_importance(final_raw, X_val, y_val, scoring="roc_auc", n_repeats=5,
                                random_state=RANDOM_STATE, n_jobs=1)
    imp = pd.DataFrame({"mean": pi.importances_mean, "std": pi.importances_std}, index=X_val.columns)
    out["feature_importance_val"] = imp.sort_values("mean", ascending=False).round(5).to_dict("index")

    # --- ablation: does feature engineering help the best tree model? (Validation only) ---
    xgb_orig = clone(models["XGBoost"]).set_params(prep__enrich=False).fit(X_tr, y_tr)
    p_xo = xgb_orig.predict_proba(X_val)[:, 1]
    out["ablation_xgboost_original_features"] = {
        "val_raw": score_metrics(y_val, p_xo),
        "val_oof_isotonic": score_metrics(y_val, calibrate_oof(xgb_orig, X_val, y_val, "isotonic"))}

    # --- ablation: how much of the logistic gain is due to winsorising RevolvingUtilization alone? ---
    lr_cap = clone(models["LogReg_L2"]).set_params(prep__cap_ru_only=True).fit(X_tr, y_tr)
    out["ablation_logreg_ru_cap_only"] = {"val_raw": score_metrics(y_val, lr_cap.predict_proba(X_val)[:, 1])}

    # --- interpretability and error analysis (Validation only) ---
    out["shap_xgboost"] = shap_summary(models["XGBoost"], X_val, y_val)
    out["error_analysis_val"] = {"model": f"{best_name} + {best_method}",
                                 **error_analysis(final_raw, X_val, y_val, p_oof_final, opt_cal["threshold"])}

    # --- Test: ONE evaluation of a pre-fixed set ---
    frozen = {"name": best_name, "method": best_method, "baseline": models["LogReg_L2"],
              "final_raw": final_raw, "final_cal": final_cal, "thr_cal": opt_cal["threshold"],
              "thr_raw": opt_raw["threshold"], "thr_base": opt_base["threshold"],
              "baseline_cal": base_cal, "thr_base_cal": opt_base_cal["threshold"],
              "enr_raw": models["LogReg_L2_enriched"], "enr_cal": enr_cal, "thr_enr_cal": opt_enr_cal["threshold"]}
    test = evaluate_test_once(frozen, X_te, y_te)
    probs_test = test.pop("_probs")
    out["test"] = test

    # --- figures ---
    label = f"{best_name} + {best_method}"
    fig_roc_pr(yv, val_raw, label + " (OOF)", p_oof_final)
    fig_calibration_grid(yv, {n: {"Raw": cal_oof[n]["raw"], "Platt (sigmoid)": cal_oof[n]["sigmoid"],
                                  "Isotonic": cal_oof[n]["isotonic"]} for n in models})
    fig_profit(p_oof_final, yv, R, L, cap, opt_cal, label)
    fig_sensitivity(sens)
    fig_importance(imp, best_name)
    fig_test_calibration(probs_test, best_method)

    out["runtime_seconds"] = round(time.time() - t0, 1)
    out["environment"] = {"python": platform.python_version(), "sklearn": sklearn.__version__,
                          "numpy": np.__version__, "pandas": pd.__version__}
    with open(RES / "metrics.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"Done in {out['runtime_seconds']}s -> results/metrics.json")
    return out


if __name__ == "__main__":
    run()
