"""Build report/Report_Group_Solo.pdf from results/metrics.json and results/eda_stats.json.

Every number printed in the report is read from those two files (nothing is typed by hand),
except the model hyper-parameters, which are copied from src/pipeline.py.
Run:  python src/make_report.py
"""
from __future__ import annotations

import json
from datetime import date

from fpdf import FPDF
from fpdf.fonts import FontFace
from PIL import Image

from data_prep import ROOT

FIG = ROOT / "report" / "figures"
OUT = ROOT / "report" / "Report_Group_Solo.pdf"
M = json.loads((ROOT / "results" / "metrics.json").read_text())
E = json.loads((ROOT / "results" / "eda_stats.json").read_text())

NAVY, GREY = (31, 78, 121), (90, 90, 90)
MODELS = ["LogReg_L2", "LogReg_L2_enriched", "RandomForest", "LightGBM", "XGBoost"]
NICE = {"LogReg_L2": "LogReg L2 (raw)", "LogReg_L2_enriched": "LogReg L2 enriched", "RandomForest": "Random Forest", "LightGBM": "LightGBM", "XGBoost": "XGBoost"}
BIZ = M["config"]["business_assumptions_ILLUSTRATIVE"]
LOSS = BIZ["exposure_at_default"] * BIZ["lgd"]
SEL, METH = M["selection"]["selected_model"], M["selection"]["selected_method"]
TEST, TPROFIT = M["test"]["metrics"], M["test"]["profit"]
BV = M["business_val"]

pct = lambda v, d=2: f"{v * 100:.{d}f}%"
f4 = lambda v: f"{v:.4f}"
money = lambda v: f"{v:,.0f}"


class Report(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*GREY)
        self.cell(0, 6, f"Credit Risk PD Calibration - Group Solo - page {self.page_no()}/{{nb}}", align="C")


pdf = Report(format="A4")
pdf.set_margins(16, 14, 16)
pdf.set_auto_page_break(True, margin=15)
pdf.alias_nb_pages()
pdf.add_page()
W = pdf.w - pdf.l_margin - pdf.r_margin


def h1(text):
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12.5)
    pdf.set_text_color(*NAVY)
    pdf.cell(0, 7, text, new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*NAVY)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(1.5)
    pdf.set_text_color(0, 0, 0)


def h2(text):
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(*NAVY)
    pdf.cell(0, 5.5, text, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)


def para(text, size=9.2, gap=1.2):
    pdf.set_font("Helvetica", "", size)
    pdf.multi_cell(0, 4.5, text.replace("`", ""), markdown=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(gap)


def bullets(items, size=9.2):
    pdf.set_font("Helvetica", "", size)
    for it in items:
        pdf.set_x(pdf.l_margin + 3)
        pdf.multi_cell(W - 3, 4.5, "-  " + it.replace("`", ""), markdown=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)


def table(rows, widths, size=8, bold_row=None, caption=None):
    if caption:
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(0, 5, caption, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", size)
    head = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=NAVY)
    with pdf.table(col_widths=widths, text_align=("LEFT",) + ("CENTER",) * (len(widths) - 1),
                   line_height=4.6, headings_style=head, borders_layout="HORIZONTAL_LINES") as t:
        for i, r in enumerate(rows):
            row = t.row()
            for c in r:
                row.cell(str(c), style=FontFace(emphasis="BOLD") if (bold_row is not None and i == bold_row) else None)
    pdf.ln(2)


def fig(name, width, caption=None):
    w, h = Image.open(FIG / name).size
    height = width * h / w
    if pdf.get_y() + height + (6 if caption else 0) > pdf.h - 15:
        pdf.add_page()
    pdf.image(str(FIG / name), x=(pdf.w - width) / 2, w=width)
    if caption:
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(*GREY)
        pdf.multi_cell(0, 4, caption, align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
    pdf.ln(1.5)


def fig_pair(a, b, width, caption):
    ha = width * Image.open(FIG / a).size[1] / Image.open(FIG / a).size[0]
    hb = width * Image.open(FIG / b).size[1] / Image.open(FIG / b).size[0]
    if pdf.get_y() + max(ha, hb) + 6 > pdf.h - 15:
        pdf.add_page()
    y, gap = pdf.get_y(), 4
    x0 = (pdf.w - 2 * width - gap) / 2
    pdf.image(str(FIG / a), x=x0, y=y, w=width)
    pdf.image(str(FIG / b), x=x0 + width + gap, y=y, w=width)
    pdf.set_y(y + max(ha, hb) + 1)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 4, caption, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(1.5)


# ------------------------------------------------------------------ title ------------
pdf.set_font("Helvetica", "B", 17)
pdf.set_text_color(*NAVY)
pdf.multi_cell(0, 8, "Credit Risk Scoring & Probability of Default Calibration", new_x="LMARGIN", new_y="NEXT")
pdf.set_font("Helvetica", "", 9.5)
pdf.set_text_color(*GREY)
pdf.cell(0, 5, f"ESILV A4 - LAB 5  |  Group Solo  |  Author: Mehdi Tazi  |  {date.today():%B %d, %Y}",
         new_x="LMARGIN", new_y="NEXT")
pdf.set_text_color(0, 0, 0)

# ------------------------------------------------------------------ 1. context -------
h1("1. Context & Problem Statement")
tx = TEST[f"{SEL}_calibrated_{METH}"]
para(f"A lender must decide which of {E['n_rows']:,} applicants to accept. Ranking applicants is not enough: the "
     "expected profit of a loan depends on the __level__ of its probability of default (PD), so the PD must be "
     "**calibrated**. The task has three steps: (i) estimate PD with a regularised logistic-regression baseline and "
     "three tree ensembles, (ii) calibrate the probabilities (Platt vs isotonic), and (iii) choose the acceptance "
     f"cut-off that maximises expected net profit while the default rate of accepted loans stays below "
     f"{pct(BIZ['max_default_rate'], 1)}. Data: Kaggle __Give Me Some Credit__ ({E['n_features']} features, binary target "
     f"`SeriousDlqin2yrs`, default rate {pct(E['default_rate'])}).")
h2("Headline results (Test set, scored once)")
TP_ = TPROFIT
g_cal = TP_["baseline_LogReg_L2_calibrated"]["profit_per_applicant"] - TP_["baseline_LogReg_L2"]["profit_per_applicant"]
g_fe = TP_["LogReg_L2_enriched_calibrated"]["profit_per_applicant"] - TP_["baseline_LogReg_L2_calibrated"]["profit_per_applicant"]
g_mod = TP_["final_calibrated"]["profit_per_applicant"] - TP_["LogReg_L2_enriched_calibrated"]["profit_per_applicant"]
bullets([
    f"Ranking: {SEL} reaches ROC-AUC **{f4(tx['roc_auc'])}** (Gini {f4(tx['gini'])}, KS {f4(tx['ks'])}) vs "
    f"{f4(TEST['baseline_LogReg_L2']['roc_auc'])} for the raw logistic baseline and "
    f"{f4(TEST['LogReg_L2_enriched_raw']['roc_auc'])} for the logistic regression on engineered features.",
    f"Calibration: class-weighted {SEL} has a Brier score of {f4(TEST[SEL + '_raw']['brier'])}; after {METH} calibration "
    f"it falls to **{f4(tx['brier'])}** (baseline: {f4(TEST['baseline_LogReg_L2']['brier'])}).",
    f"Decision: accepting {pct(TPROFIT['final_calibrated']['accept_rate'], 1)} of applicants yields "
    f"**{money(TPROFIT['final_calibrated']['profit_per_applicant'])}** profit per applicant vs "
    f"{money(TPROFIT['accept_all']['profit_per_applicant'])} when accepting everyone (illustrative economics, Section 5).",
    f"Where the gain comes from: versus the raw baseline ({money(TP_['baseline_LogReg_L2']['profit_per_applicant'])} per applicant), "
    f"calibration adds **{money(g_cal)}**, feature engineering **{money(g_fe)}** and the switch to {SEL} only **{money(g_mod)}**.",
])

# ------------------------------------------------------------------ 2. data ----------
h1("2. Dataset & Leakage-Free Preprocessing")
para("The file is loaded with `index_col=0` so the row-id column is not used as a feature. The data is split "
     "**before any learned transformation** with a stratified 60/20/20 split (`random_state=42`). Train fits the models; "
     "Validation compares models, fits the calibrators and chooses the cut-off; Test is scored once at the very end.")
sp = E["split"]
table([["Split", "Rows", "Default rate"]] +
      [[k.capitalize(), f"{v['n']:,}", pct(v["default_rate"], 3)] for k, v in sp.items()],
      (40, 40, 40), caption="Table 1 - Stratified split (identical default rates, no overlapping index).")
bullets([
    "**Row-wise rules (no learned statistic, safe before the split):** `age == 0` -> NaN; codes 96/98 in the three "
    "late-payment counters -> NaN plus a binary flag `LateCodeFlag`.",
    "**Learned on Train only** (`CreditPreprocessor` inside a scikit-learn Pipeline): median imputation, missing-value "
    f"indicators for `MonthlyIncome` and `NumberOfDependents`, `DebtRatio` capped at the Train 99th percentile "
    f"({E['train_debt_ratio_p99']:,.0f}); `StandardScaler` for the logistic baseline.",
    "**Feature engineering (enriched models, also learned on Train only):** `RevolvingUtilization` winsorised at its Train p99; "
    "`TotalPastDue` (30-59d + 60-89d + 90d+ late counts); `SeriousLateRatio` (90d+ share of all late counts, 0 if none); "
    "`IncomePerDependent` = MonthlyIncome / (1 + NumberOfDependents), computed after imputation.",
    "No SMOTE: resampling distorts the prior default rate and therefore the probabilities we want to calibrate.",
])
a, dm = E["anomalies"], E["debt_ratio_vs_missing_income"]
h2("Data anomalies")
table([["Anomaly", "Count / rate", "Treatment"],
       ["age == 0", f"{a['age_equal_0']}", "set to NaN, median-imputed"],
       ["Codes 96/98 in late counters", f"{a['rows_with_any_late_code']} rows (same rows in all 3 columns)",
        "NaN + LateCodeFlag"],
       ["DebtRatio > 1", f"{a['debt_ratio_gt_1']:,}", "capped at Train p99"],
       ["DebtRatio > 100", f"{a['debt_ratio_gt_100']:,}", "capped at Train p99"],
       ["RevolvingUtilization > 1", f"{a['revolving_util_gt_1']:,} (max {a['revolving_util_max']:,.0f})", "raw baseline: kept; enriched: Train p99"],
       ["MonthlyIncome missing", pct(E["missing_rate_raw"]["MonthlyIncome"], 1), "median + indicator"],
       ["NumberOfDependents missing", pct(E["missing_rate_raw"]["NumberOfDependents"], 1), "median + indicator"]],
      (58, 62, 62), caption="Table 2 - Anomalies found in the raw file (descriptive counts, nothing learned).")
para(f"**The 96/98 rows.** Exactly {a['rows_with_any_late_code']} applicants carry the placeholder code 96 or 98, always in "
     f"all three late-payment columns at once, and {pct(a['default_rate_late_code_rows'], 1)} of them defaulted versus "
     f"{pct(E['default_rate'])} overall. These are not real counts of late payments, so the values are removed, but the "
     "flag keeps their strong signal available to the models. **DebtRatio.** "
     f"{pct(dm['share_debt_ratio_gt_1_when_income_missing'], 1)} of applicants with a missing income have DebtRatio > 1 "
     f"(median {dm['median_debt_ratio_when_income_missing']:,.0f}), against {pct(dm['share_debt_ratio_gt_1_when_income_observed'], 1)} "
     f"when income is observed (median {dm['median_debt_ratio_when_income_observed']:.2f}). This suggests that the ratio is "
     "not a true ratio when income is unknown, which is why we cap it and add a missing-income indicator "
     "(an inference from this pattern, not documented in the dataset).")
fig_pair("eda_late_code_flag.png", "eda_debt_ratio.png", 80,
         "Figure 1 - Default rate of rows with a 96/98 code (left); DebtRatio on a log scale with the Train p99 cap (right).")

# ------------------------------------------------------------------ 3. models --------
h1("3. Baseline & Model Comparison")
cv = M["baseline_cv_5fold_train"]
para("**Raw baseline:** median imputation + standardisation + L2 logistic regression (C=1) in one Pipeline, on the original "
     "features. **Enriched logistic regression:** the same model on the engineered features of Section 2. **Advanced "
     "models** (engineered features) (no grid search, fixed regularised settings, `n_jobs=-1`): Random Forest (300 trees, depth 10, min leaf 50, "
     "`class_weight='balanced'`), LightGBM (300 trees, lr 0.05, 31 leaves, min child 100, `class_weight='balanced'`), "
     f"XGBoost (300 trees, depth 4, lr 0.05, `scale_pos_weight` = {M['config']['scale_pos_weight_train']:.2f}). "
     "Class weighting helps ranking but inflates the predicted probabilities, which Section 4 repairs.")
K = ["roc_auc", "gini", "ks", "pr_auc", "brier", "log_loss"]
table([["Metric", "5-fold CV on Train (mean +/- std)"]] +
      [[k.replace("_", " ").upper() if k in ("roc_auc", "pr_auc", "ks") else k.replace("_", " ").title(),
        f"{cv[k]['mean']:.4f} +/- {cv[k]['std']:.4f}"] for k in K],
      (60, 70), caption="Table 3 - Baseline (logistic regression L2), stratified 5-fold CV on Train.")
rows = [["Model", "Train AUC", "Val AUC", "Gini", "KS", "PR-AUC", "Brier", "Log-loss"]]
for n in MODELS:
    v, tr = M["models"][n]["val_raw"], M["models"][n]["train_raw"]
    rows.append([NICE[n], f4(tr["roc_auc"]), f4(v["roc_auc"]), f4(v["gini"]), f4(v["ks"]), f4(v["pr_auc"]),
                 f4(v["brier"]), f4(v["log_loss"])])
table(rows, (38, 20, 20, 20, 20, 22, 20, 22), caption="Table 4 - Validation metrics before calibration.")
TREES = ["RandomForest", "LightGBM", "XGBoost"]
aucs = [M["models"][n]["val_raw"]["roc_auc"] for n in TREES]
gaps = {n: M["models"][n]["train_raw"]["roc_auc"] - M["models"][n]["val_raw"]["roc_auc"] for n in MODELS}
widest = max(gaps, key=gaps.get)
ab_lr, ab_x = M["ablation_logreg_ru_cap_only"]["val_raw"], M["ablation_xgboost_original_features"]["val_raw"]
v_raw, v_enr, v_x = (M["models"][n]["val_raw"] for n in ("LogReg_L2", "LogReg_L2_enriched", "XGBoost"))
rows = [["Validation, raw probabilities", "AUC", "Gini", "KS", "PR-AUC", "Brier"]]
for lab_, d_ in [("LogReg L2, original features (baseline)", v_raw), ("  + RevolvingUtilization winsorised only", ab_lr),
                 ("  + winsorised + 3 engineered features", v_enr), ("XGBoost, original features", ab_x),
                 ("XGBoost, engineered features", v_x)]:
    rows.append([lab_] + [f4(d_[k]) for k in ("roc_auc", "gini", "ks", "pr_auc", "brier")])
table(rows, (66, 22, 22, 22, 22, 22), size=7.8, caption="Table 5 - Feature-engineering ablation (same Train/Validation split).")
para(f"**Feature engineering matters mostly for the linear model.** Winsorising `RevolvingUtilization` alone lifts the logistic "
     f"AUC from {f4(v_raw['roc_auc'])} to {f4(ab_lr['roc_auc'])}; the three engineered features add only "
     f"{v_enr['roc_auc'] - ab_lr['roc_auc']:.4f} more. XGBoost is insensitive ({f4(ab_x['roc_auc'])} -> {f4(v_x['roc_auc'])}) because trees "
     f"ignore monotone rescaling. The AUC gap between the best tree model and the logistic regression therefore shrinks from "
     f"{v_x['roc_auc'] - v_raw['roc_auc']:.3f} to {v_x['roc_auc'] - v_enr['roc_auc']:.3f}. The three tree models are within "
     f"{max(aucs) - min(aucs):.4f} AUC of each other; {NICE.get(widest, widest)} has the largest Train/Validation AUC gap "
     f"({gaps[widest]:.3f}, mild overfitting). Brier and log-loss look poor for the tree models only because their "
     "probabilities are inflated (next section), not because they rank badly.")
fig("roc_curves.png", 78, "Figure 2 - ROC curves on Validation (dashed: selected model, out-of-fold calibrated).")

# ------------------------------------------------------------------ 4. calibration ---
h1("4. Probability Calibration Analysis")
mp = {n: M["models"][n]["val_raw"]["mean_pred"] for n in MODELS}
para(f"With `class_weight='balanced'` or `scale_pos_weight`, defaulters count about "
     f"{M['config']['scale_pos_weight_train']:.1f} times more than good borrowers during training. The average PD predicted "
     f"on Validation is therefore {pct(mp['RandomForest'], 1)} (RF), {pct(mp['LightGBM'], 1)} (LightGBM) and "
     f"{pct(mp['XGBoost'], 1)} (XGBoost), while the true default rate is {pct(E['split']['val']['default_rate'])}. "
     "Calibrators (Platt = sigmoid; isotonic) are fitted on Validation with the base model frozen "
     "(`FrozenEstimator`). To avoid grading a calibrator on its own training data, the comparison below uses "
     "**5-fold out-of-fold** predictions on Validation.")
rows = [["Model", "Brier raw", "Brier Platt", "Brier iso", "ECE raw", "ECE Platt", "ECE iso", "LL raw", "LL Platt", "LL iso"]]
for n in MODELS:
    e = M["models"][n]
    r, s, i = e["val_raw"], e["val_oof_sigmoid"], e["val_oof_isotonic"]
    rows.append([NICE[n], f4(r["brier"]), f4(s["brier"]), f4(i["brier"]), f4(r["ece"]), f4(s["ece"]), f4(i["ece"]),
                 f4(r["log_loss"]), f4(s["log_loss"]), f4(i["log_loss"])])
table(rows, (32, 16, 17, 16, 16, 17, 16, 16, 17, 16), size=7.3,
      caption="Table 6 - Brier score, ECE (10 equal-frequency bins) and log-loss (LL) on Validation, before/after calibration.")
fig("calibration_before_after.png", 150, "Figure 3 - Reliability diagrams on Validation (out-of-fold calibrated).")
iso_best = all(M["models"][n]["val_oof_isotonic"]["brier"] < min(M["models"][n]["val_oof_sigmoid"]["brier"], M["models"][n]["val_raw"]["brier"]) for n in MODELS)
platt_rank = all(M["models"][n]["val_oof_sigmoid"]["roc_auc"] > M["models"][n]["val_oof_isotonic"]["roc_auc"] and
                 M["models"][n]["val_oof_sigmoid"]["pr_auc"] > M["models"][n]["val_oof_isotonic"]["pr_auc"] for n in MODELS)
assert iso_best and platt_rank, "report wording assumes isotonic = best Brier and Platt = better ranking for every model"
para(f"Both calibrators remove almost all of the bias. Isotonic gives the lowest Brier score for every model, so the "
     f"selection rule (lowest out-of-fold Validation Brier, fixed in advance) picks **{SEL} + {METH}** "
     f"(Brier {f4(M['selection']['val_oof_brier'])}). For every model, Platt scaling keeps AUC and PR-AUC slightly higher "
     "than isotonic because it preserves the ordering exactly.")
rows = [["Model (Test, scored once)", "AUC", "Gini", "KS", "PR-AUC", "Brier", "Log-loss", "ECE"]]
for k, v in TEST.items():
    lab = {"baseline_LogReg_L2": "LogReg L2 raw baseline", "baseline_LogReg_L2_calibrated_isotonic": "LogReg L2 raw + isotonic",
           "LogReg_L2_enriched_raw": "LogReg L2 enriched", "LogReg_L2_enriched_calibrated_isotonic": "LogReg L2 enriched + isotonic",
           f"{SEL}_raw": f"{SEL} raw", f"{SEL}_calibrated_{METH}": f"{SEL} + {METH}"}[k]
    rows.append([lab] + [f4(v[x]) for x in ["roc_auc", "gini", "ks", "pr_auc", "brier", "log_loss", "ece"]])
table(rows, (50, 18, 18, 18, 18, 18, 20, 18), size=7.6, caption="Table 7 - Test-set confirmation (scored once).")

# ------------------------------------------------------------------ 5. profit --------
h1("5. Expected Profit Optimization & Sensitivity Analysis")
para("**Economic assumptions are illustrative and are not contained in the dataset.** "
     f"Loan size {money(BIZ['exposure_at_default'])}; LGD {pct(BIZ['lgd'], 0)} (loss per default {money(LOSS)}); "
     f"net margin {money(BIZ['revenue_if_repaid'])} per repaid loan. An applicant with PD p has expected profit "
     f"(1-p) x {money(BIZ['revenue_if_repaid'])} - p x {money(LOSS)}, which is positive below the break-even PD of "
     f"{pct(BV['break_even_pd'], 1)}. Applicants are accepted in increasing PD order; the cut-off maximises expected "
     f"profit on Validation subject to a mean PD of the accepted portfolio of at most {pct(BIZ['max_default_rate'], 1)}. "
     "A first attempt with a 5% cap never bound (the profit optimum already gives about 3% defaults), so the cap was set "
     "to 2.5%, a business choice validated by the author.")
fig("profit_vs_threshold.png", 118,
    f"Figure 4 - Expected profit and expected default rate of accepted loans vs cut-off (Validation, out-of-fold {METH}).")
lab = {"accept_all": "Accept everyone", "baseline_LogReg_L2": "LogReg L2 (raw PD)",
       "baseline_LogReg_L2_calibrated": "LogReg L2 raw + isotonic", "LogReg_L2_enriched_calibrated": "LogReg L2 enriched + isotonic",
       "final_raw_uncalibrated": f"{SEL} raw (uncalibrated)",
       "final_calibrated": f"{SEL} + {METH}"}
rows = [["Strategy (Test)", "Cut-off", "Accepted", "Default rate accepted", "Profit / applicant", "Total profit"]]
for k, name in lab.items():
    d = TPROFIT[k]
    rows.append([name, f"{d['threshold']:.4f}" if "threshold" in d else "-", pct(d["accept_rate"], 1),
                 pct(d["default_rate_accepted"]), money(d["profit_per_applicant"]), money(d["realized_profit"])])
table(rows, (54, 18, 22, 34, 27, 27), bold_row=len(rows) - 1, size=7.6,
      caption="Table 8 - Realised outcome on Test of cut-offs chosen on Validation (30,000 applicants).")
fc, fr = TPROFIT["final_calibrated"], TPROFIT["final_raw_uncalibrated"]
para(f"Using uncalibrated class-weighted scores in the profit rule is costly: because they overstate every PD, the cut-off "
     f"({fr['threshold']:.3f}) accepts only {pct(fr['accept_rate'], 1)} of applicants and earns "
     f"{money(fr['profit_per_applicant'])} per applicant. The calibrated model's expected profit "
     f"({money(fc['expected_profit_claimed'])}) is close to what was realised on Test ({money(fc['realized_profit'])}), "
     f"and its realised default rate among accepted loans is {pct(fc['default_rate_accepted'])} on Test "
     f"({pct(BV['final_calibrated_oof']['default_rate_accepted'])} on Validation). The {pct(BIZ['max_default_rate'], 1)} cap is applied to the "
     "expected (calibrated) PD of the accepted portfolio, so the realised rate can land slightly above it by sampling noise.")
sens06 = [r for r in M["sensitivity_val"] if abs(r["lgd"] - 0.60) < 1e-9]
lo, hi = min(sens06, key=lambda r: r["profit_per_applicant"]), max(sens06, key=lambda r: r["profit_per_applicant"])
sl = {r["max_default_rate"]: r for r in M["sensitivity_val"] if abs(r["lgd"] - 0.8) < 1e-9}
para(f"**Sensitivity (Validation).** At LGD 60%, profit per applicant ranges from {money(lo['profit_per_applicant'])} "
     f"(cap {pct(lo['max_default_rate'], 1)}) to {money(hi['profit_per_applicant'])} (cap {pct(hi['max_default_rate'], 1)} or looser): "
     "tightening the cap trades acceptance volume for portfolio quality, and the cap stops binding at about 3%. A higher LGD "
     f"lowers the cut-off and the profit (LGD 80%, cap 2.5%: {money(sl[0.025]['profit_per_applicant'])} per applicant).")
fig("profit_sensitivity.png", 150, "Figure 5 - Acceptance rate and realised profit per applicant over LGD x default-rate cap (Validation).")

# ------------------------------------------------------------------ 6. discussion -----
h1("6. Critical Discussion & Limitations")
ea = M["error_analysis_val"]
top = ea["features_ranked_by_abs_std_diff"][:3]
fmt = lambda c: f"{c} ({ea['features'][c]['fn_mean']:.2f} vs {ea['features'][c]['tn_mean']:.2f})"
bullets([
    f"**Where the gain comes from.** Versus the raw baseline, the final pipeline earns {money(g_cal + g_fe + g_mod)} more per applicant "
    f"on Test: {money(g_cal)} from calibrating the logistic regression, {money(g_fe)} from feature engineering and only "
    f"{money(g_mod)} from switching to {SEL}. Comparing {SEL} with the raw baseline alone would overstate the value of the complex model.",
    f"**Isotonic trade-off.** Isotonic wins on Brier/ECE but produces step functions with tied scores: on Test, PR-AUC drops from "
    f"{f4(TEST[SEL + '_raw']['pr_auc'])} to {f4(tx['pr_auc'])} and AUC from {f4(TEST[SEL + '_raw']['roc_auc'])} to {f4(tx['roc_auc'])}. "
    "If only ranking mattered, Platt scaling or the raw score would be preferable.",
    "**Test-set exposure.** The pipeline was executed nine times in total (command line and notebook) and Test metrics were displayed in "
    "several runs. The cap (5% -> 2.5%), the calibrated-baseline benchmark and the feature engineering were all introduced after "
    "Test numbers had been seen. No model, hyper-parameter or cut-off was selected on Test, but the protocol was weakened "
    "(details in ai_governance/AI_AUDIT.md).",
    "**Data drift.** One static snapshot with no date: no out-of-time validation. If the population shifts, calibration degrades "
    f"first; monitor ECE and mean PD and refit the calibrator. Isotonic relies on {E['split']['val']['n']:,} Validation rows "
    f"(about {round(E['split']['val']['n'] * E['split']['val']['default_rate']):,} defaults).",
    "**Economics and fairness.** Margin, LGD and exposure are assumptions, not data. Age is a feature (restricted in some "
    "jurisdictions) and no fairness analysis was done.",
])
h2("Interpretability and error analysis (Validation)")
fig("shap_summary.png", 112, "Figure 6 - SHAP summary of the XGBoost model on a stratified Validation sample of "
    f"{M['shap_xgboost']['n_sample']:,} applicants (log-odds of the raw model).")
para(f"At the retained cut-off ({ea['cutoff']:.3f}), {ea['n_accepted']:,} Validation applicants are accepted; "
     f"**{ea['n_false_negative']} are false negatives** (accepted but defaulted, {pct(ea['fn_rate_among_accepted'])} of accepted), "
     f"i.e. {pct(ea['share_of_all_defaulters_accepted'], 1)} of all defaulters slip through. Compared with true negatives, they have a higher "
     f"mean revolving utilisation and more past-due history, and are younger. Largest standardised gaps (false negatives vs true negatives): "
     f"{'; '.join(fmt(c) for c in top)}. Their mean calibrated PD ({pct(ea['mean_calibrated_pd_fn'])} vs {pct(ea['mean_calibrated_pd_tn'])}) "
     "shows the model does rank them as riskier, but not enough to cross the cut-off.")

pdf.output(str(OUT))
print(f"Wrote {OUT} ({pdf.page_no()} pages)")
assert pdf.page_no() <= 6, f"report has {pdf.page_no()} pages (max 6)"
