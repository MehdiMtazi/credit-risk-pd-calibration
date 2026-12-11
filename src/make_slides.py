"""Build slides/Presentation_Group_Solo.pptx from results/metrics.json and results/eda_stats.json.

All numbers come from the two JSON files; figures come from report/figures/.
Run:  python src/make_slides.py
"""
from __future__ import annotations

import json

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from data_prep import ROOT

FIG = ROOT / "report" / "figures"
OUT = ROOT / "slides" / "Presentation_Group_Solo.pptx"
OUT.parent.mkdir(exist_ok=True)
M = json.loads((ROOT / "results" / "metrics.json").read_text())
E = json.loads((ROOT / "results" / "eda_stats.json").read_text())

NAVY, RED, GREY, LIGHT = RGBColor(31, 78, 121), RGBColor(196, 78, 82), RGBColor(90, 90, 90), RGBColor(234, 240, 247)
WHITE, BLACK = RGBColor(255, 255, 255), RGBColor(30, 30, 30)
MODELS = ["LogReg_L2", "RandomForest", "LightGBM", "XGBoost"]
NICE = {"LogReg_L2": "LogReg L2", "RandomForest": "Random Forest", "LightGBM": "LightGBM", "XGBoost": "XGBoost"}
BIZ = M["config"]["business_assumptions_ILLUSTRATIVE"]
LOSS = BIZ["exposure_at_default"] * BIZ["lgd"]
SEL, METH = M["selection"]["selected_model"], M["selection"]["selected_method"]
TEST, TP, BV = M["test"]["metrics"], M["test"]["profit"], M["business_val"]
TX = TEST[f"{SEL}_calibrated_{METH}"]

pct = lambda v, d=2: f"{v * 100:.{d}f}%"
f4 = lambda v: f"{v:.4f}"
money = lambda v: f"{v:,.0f}"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
state = {"n": 0}


def new_slide(title: str, notes: str = ""):
    s = prs.slides.add_slide(BLANK)
    state["n"] += 1
    bar = s.shapes.add_shape(1, 0, 0, SW, Inches(1.0))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.5), Inches(0.12), SW - Inches(1.0), Inches(0.76))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.text = title; p.font.size = Pt(26); p.font.bold = True; p.font.color.rgb = WHITE
    ft = s.shapes.add_textbox(Inches(0.5), Inches(7.08), SW - Inches(1.0), Inches(0.3))
    p = ft.text_frame.paragraphs[0]
    p.text = f"Credit Risk PD Calibration  |  Group Solo  |  Mehdi Tazi        {state['n']}"
    p.font.size = Pt(10); p.font.color.rgb = GREY; p.alignment = PP_ALIGN.RIGHT
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def bullets(s, x, y, w, h, items, size=18, gap=8):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        bold = it.startswith("**")
        txt = it.strip("*") if bold else it
        r = p.add_run(); r.text = ("" if bold else "•  ") + txt
        r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = NAVY if bold else BLACK
        p.space_after = Pt(gap)
    return tb


def table(s, x, y, w, rows, col_w=None, size=12, row_h=0.36, bold_last=False):
    shp = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    t = shp.table
    if col_w:
        tot = sum(col_w)
        for i, c in enumerate(col_w):
            t.columns[i].width = Emu(int(Inches(w) * c / tot))
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.text = str(val)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            p = cell.text_frame.paragraphs[0]
            p.font.size = Pt(size)
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = NAVY; p.font.color.rgb = WHITE; p.font.bold = True
            else:
                cell.fill.fore_color.rgb = LIGHT if r % 2 == 0 else WHITE
                p.font.color.rgb = BLACK
                p.font.bold = bold_last and r == len(rows) - 1
    return shp


def pic(s, name, x, y, w, h):
    """Place a figure inside the box (x, y, w, h) in inches, keeping its aspect ratio."""
    iw, ih = Image.open(FIG / name).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    s.shapes.add_picture(str(FIG / name), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))


def callout(s, x, y, w, h, text, size=16):
    box = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid(); box.fill.fore_color.rgb = LIGHT; box.line.color.rgb = NAVY
    tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.15)
    p = tf.paragraphs[0]; p.text = text; p.font.size = Pt(size); p.font.color.rgb = NAVY; p.font.bold = True
    p.alignment = PP_ALIGN.CENTER


# 1 ----------------------------------------------------------------- title
s = prs.slides.add_slide(BLANK); state["n"] += 1
bg = s.shapes.add_shape(1, 0, 0, SW, SH); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
tb = s.shapes.add_textbox(Inches(0.9), Inches(2.1), Inches(11.5), Inches(2.2))
tf = tb.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; p.text = "Credit Risk Scoring & Probability of Default Calibration"
p.font.size = Pt(40); p.font.bold = True; p.font.color.rgb = WHITE
p = tf.add_paragraph(); p.text = "From a ranking score to a calibrated PD, and a profit-optimal acceptance cut-off"
p.font.size = Pt(20); p.font.color.rgb = RGBColor(200, 215, 235)
tb = s.shapes.add_textbox(Inches(0.9), Inches(5.6), Inches(11.5), Inches(1.0))
p = tb.text_frame.paragraphs[0]; p.text = "ESILV A4 - LAB 5  |  Group Solo  |  Mehdi Tazi"
p.font.size = Pt(16); p.font.color.rgb = WHITE

# 2 ----------------------------------------------------------------- problem
s = new_slide("Why calibrated probabilities matter",
              "A profit rule uses the level of the PD, not just the ranking. A well-ranked but inflated score accepts too few clients.")
bullets(s, 0.6, 1.3, 7.4, 5.5, [
    "**The decision",
    f"Accept or reject {E['n_rows']:,} applicants (Kaggle Give Me Some Credit).",
    f"Expected profit of a loan = (1 - PD) x {money(BIZ['revenue_if_repaid'])} - PD x {money(LOSS)}.",
    "**So what we need",
    "A PD that is right in level, not just in rank order.",
    "A cut-off that maximises expected profit under a default-rate cap.",
    "**Approach",
    "L2 logistic baseline vs Random Forest, LightGBM, XGBoost; Platt vs isotonic calibration; profit-optimal cut-off.",
], size=18)
callout(s, 8.5, 1.5, 4.2, 1.3, f"{pct(E['default_rate'])} default rate\n{E['n_rows']:,} applicants, {E['n_features']} features", 18)
callout(s, 8.5, 3.1, 4.2, 1.3, f"Break-even PD = {pct(BV['break_even_pd'], 1)}\n(illustrative economics)", 18)
callout(s, 8.5, 4.7, 4.2, 1.3, f"Cap on accepted default rate: {pct(BIZ['max_default_rate'], 1)}", 18)

# 3 ----------------------------------------------------------------- leakage
s = new_slide("Leakage-free design: split first, learn on Train only",
              "Row-wise rules use no statistic learned from data, so they are safe before the split.")
sp = E["split"]
table(s, 0.6, 1.4, 5.2, [["Split", "Rows", "Default rate"]] +
      [[k.capitalize(), f"{v['n']:,}", pct(v["default_rate"], 3)] for k, v in sp.items()], size=16, row_h=0.5)
bullets(s, 0.6, 3.7, 5.4, 3.2, [
    "Stratified 60 / 20 / 20, random_state = 42.",
    "Train: fit models. Validation: compare, calibrate, choose cut-off.",
    "Test: scored once, at the end.",
], size=16)
bullets(s, 6.4, 1.3, 6.5, 5.6, [
    "**Row-wise rules (before the split)",
    "age == 0 -> NaN",
    "Codes 96 / 98 in late counters -> NaN + LateCodeFlag",
    "**Learned on Train only (sklearn Pipeline)",
    "Median imputation + missing-value indicators",
    f"DebtRatio capped at Train p99 ({E['train_debt_ratio_p99']:,.0f})",
    "StandardScaler (baseline only)",
    "**Deliberately avoided",
    "SMOTE: it distorts the prior default rate, hence the probabilities",
], size=17, gap=6)

# 4 ----------------------------------------------------------------- EDA
s = new_slide("EDA: delinquency history drives default; income is often missing",
              "Late-payment counts show a strong monotone relationship with default. Income is missing for about one applicant in five.")
pic(s, "eda_late_payments.png", 0.4, 1.2, 12.5, 3.3)
pic(s, "eda_missing_values.png", 0.4, 4.55, 5.6, 2.4)
bullets(s, 6.3, 4.65, 6.6, 2.4, [
    f"MonthlyIncome missing: {pct(E['missing_rate_raw']['MonthlyIncome'], 1)}; NumberOfDependents: {pct(E['missing_rate_raw']['NumberOfDependents'], 1)}.",
    "Default rate climbs steeply with each late-payment count.",
], size=16)

# 5 ----------------------------------------------------------------- anomalies
a, dm = E["anomalies"], E["debt_ratio_vs_missing_income"]
s = new_slide("Two traps in the data: 96/98 codes and DebtRatio",
              "The 269 rows are always the same rows in all three late columns. The DebtRatio pattern is an inference, not documented in the dataset.")
pic(s, "eda_late_code_flag.png", 0.4, 1.2, 4.4, 3.6)
pic(s, "eda_debt_ratio.png", 4.9, 1.2, 4.9, 3.6)
bullets(s, 10.0, 1.3, 3.1, 3.6, [
    f"{a['rows_with_any_late_code']} rows carry code 96/98",
    f"{pct(a['default_rate_late_code_rows'], 1)} of them default (vs {pct(E['default_rate'])})",
], size=15)
bullets(s, 0.6, 5.0, 12.2, 2.0, [
    "96/98 are placeholders, not counts: set to NaN, and a flag keeps the strong signal.",
    f"{pct(dm['share_debt_ratio_gt_1_when_income_missing'], 1)} of missing-income applicants have DebtRatio > 1 (median {dm['median_debt_ratio_when_income_missing']:,.0f}) "
    f"vs {pct(dm['share_debt_ratio_gt_1_when_income_observed'], 1)} otherwise: capped at Train p99 + missing-income indicator.",
], size=16)

# 6 ----------------------------------------------------------------- models
cv = M["baseline_cv_5fold_train"]
s = new_slide("Baseline vs advanced models on Validation (before calibration)",
              "Class-weighted tree models rank better but their Brier and log-loss look bad because the probabilities are inflated.")
rows = [["Model", "Train AUC", "Val AUC", "Gini", "KS", "PR-AUC", "Brier", "Log-loss"]]
for n in MODELS:
    v, tr = M["models"][n]["val_raw"], M["models"][n]["train_raw"]
    rows.append([NICE[n], f4(tr["roc_auc"]), f4(v["roc_auc"]), f4(v["gini"]), f4(v["ks"]), f4(v["pr_auc"]), f4(v["brier"]), f4(v["log_loss"])])
table(s, 0.6, 1.4, 12.1, rows, col_w=[2.6, 1.4, 1.4, 1.3, 1.3, 1.4, 1.3, 1.4], size=15, row_h=0.5)
bullets(s, 0.6, 4.2, 12.1, 2.7, [
    f"Baseline 5-fold CV on Train: AUC {cv['roc_auc']['mean']:.4f} +/- {cv['roc_auc']['std']:.4f}, Gini {cv['gini']['mean']:.4f}, KS {cv['ks']['mean']:.4f}.",
    f"Tree models gain about {M['models']['XGBoost']['val_raw']['roc_auc'] - M['models']['LogReg_L2']['val_raw']['roc_auc']:.3f} AUC over the baseline.",
    f"Brier / log-loss are poor only because class weighting inflates PDs (mean predicted PD about {pct(M['models']['XGBoost']['val_raw']['mean_pred'], 0)} vs {pct(E['split']['val']['default_rate'], 1)} observed).",
    "Fixed regularised hyper-parameters, no grid search (full run in about 10 seconds).",
], size=17)

# 7 ----------------------------------------------------------------- ROC + importance
s = new_slide("Ranking quality and what drives it",
              "Permutation importance is computed on Validation with the base model; revolving utilisation and late-payment history dominate.")
pic(s, "roc_curves.png", 0.4, 1.2, 6.2, 5.7)
pic(s, "feature_importance.png", 6.7, 1.2, 6.2, 4.4)
bullets(s, 6.8, 5.7, 6.1, 1.3, ["Top drivers: revolving utilisation, then 90+ and 30-59 day late counts."], size=15)

# 8 ----------------------------------------------------------------- calibration
mp = {n: M["models"][n]["val_raw"]["mean_pred"] for n in MODELS}
s = new_slide("Class weighting inflates PDs; calibration repairs them",
              "Calibrators are fitted on Validation with the base model frozen. The curves shown are out-of-fold so a calibrator never scores its own training data.")
pic(s, "calibration_before_after.png", 0.3, 1.15, 7.4, 5.85)
bullets(s, 7.9, 1.4, 5.1, 5.5, [
    f"Raw mean predicted PD: RF {pct(mp['RandomForest'], 1)}, LightGBM {pct(mp['LightGBM'], 1)}, XGBoost {pct(mp['XGBoost'], 1)} vs {pct(E['split']['val']['default_rate'])} observed.",
    "Platt (sigmoid) and isotonic, both on a frozen model (FrozenEstimator).",
    "Evaluated out-of-fold on Validation (5 folds).",
    "Both calibrators bring the curves onto the diagonal.",
], size=17)

# 9 ----------------------------------------------------------------- calibration metrics
s = new_slide(f"Isotonic wins on Brier: {SEL} + {METH} selected",
              "Selection rule fixed in advance: lowest out-of-fold Validation Brier among calibrated variants.")
rows = [["Model", "Brier raw", "Platt", "Isotonic", "ECE raw", "Platt", "Isotonic"]]
for n in MODELS:
    e = M["models"][n]
    rows.append([NICE[n], f4(e["val_raw"]["brier"]), f4(e["val_oof_sigmoid"]["brier"]), f4(e["val_oof_isotonic"]["brier"]),
                 f4(e["val_raw"]["ece"]), f4(e["val_oof_sigmoid"]["ece"]), f4(e["val_oof_isotonic"]["ece"])])
table(s, 0.6, 1.3, 12.1, rows, size=14, row_h=0.46)
rows = [["Test (scored once)", "AUC", "Gini", "KS", "PR-AUC", "Brier", "Log-loss"]]
labs = {"baseline_LogReg_L2": "LogReg L2 baseline", "baseline_LogReg_L2_calibrated_isotonic": "LogReg L2 + isotonic",
        f"{SEL}_raw": f"{SEL} raw", f"{SEL}_calibrated_{METH}": f"{SEL} + {METH}"}
for k, name in labs.items():
    v = TEST[k]
    rows.append([name] + [f4(v[x]) for x in ["roc_auc", "gini", "ks", "pr_auc", "brier", "log_loss"]])
table(s, 0.6, 3.9, 12.1, rows, col_w=[3.2, 1.4, 1.4, 1.4, 1.4, 1.4, 1.5], size=14, row_h=0.46, bold_last=True)
bullets(s, 0.6, 6.3, 12.1, 0.7, [f"On Test, calibration cuts the Brier score from {f4(TEST[SEL + '_raw']['brier'])} to {f4(TX['brier'])} with almost no loss in AUC."], size=15)

# 10 ---------------------------------------------------------------- profit
fc = TP["final_calibrated"]
s = new_slide("Profit-optimal cut-off under a default-rate cap",
              "Economic assumptions are illustrative and not part of the dataset. Applicants are accepted in increasing PD order.")
pic(s, "profit_vs_threshold.png", 0.3, 1.2, 7.9, 5.7)
bullets(s, 8.4, 1.3, 4.6, 5.6, [
    "**Illustrative assumptions",
    f"Loan {money(BIZ['exposure_at_default'])}, LGD {pct(BIZ['lgd'], 0)} (loss {money(LOSS)})",
    f"Margin {money(BIZ['revenue_if_repaid'])} per repaid loan",
    f"Cap on accepted default rate: {pct(BIZ['max_default_rate'], 1)}",
    "**Result (Validation)",
    f"Cut-off {BV['final_calibrated_oof']['threshold']:.3f} -> accept {pct(BV['final_calibrated_oof']['accept_rate'], 1)}",
    "A 5% cap never bound, so it was tightened to 2.5%.",
], size=16, gap=6)

# 11 ---------------------------------------------------------------- sensitivity + test
s = new_slide("Sensitivity (Validation) and realised profit on Test",
              "Profit per applicant, 30,000 applicants in Test. Cut-offs were chosen on Validation.")
pic(s, "profit_sensitivity.png", 0.3, 1.15, 12.7, 2.6)
lab = {"accept_all": "Accept everyone", "baseline_LogReg_L2": "LogReg L2 (raw PD)", "baseline_LogReg_L2_calibrated": "LogReg L2 + isotonic",
       "final_raw_uncalibrated": f"{SEL} raw", "final_calibrated": f"{SEL} + {METH}"}
rows = [["Strategy (Test)", "Accepted", "Default rate accepted", "Profit / applicant", "Total profit"]]
for k, name in lab.items():
    d = TP[k]
    rows.append([name, pct(d["accept_rate"], 1), pct(d["default_rate_accepted"]), money(d["profit_per_applicant"]), money(d["realized_profit"])])
table(s, 0.6, 3.9, 12.1, rows, col_w=[3.4, 1.6, 2.4, 2.0, 2.0], size=14, row_h=0.46, bold_last=True)

# 12 ---------------------------------------------------------------- discussion
b_raw, b_cal = TP["baseline_LogReg_L2"], TP["baseline_LogReg_L2_calibrated"]
s = new_slide("Critical discussion and limitations",
              "Be ready to explain: the gap to the raw baseline mixes a model effect and a calibration effect.")
bullets(s, 0.6, 1.25, 12.2, 5.8, [
    f"**Model vs calibration: vs the raw baseline we gain {money(fc['profit_per_applicant'] - b_raw['profit_per_applicant'])} per applicant; "
    f"{money(b_cal['profit_per_applicant'] - b_raw['profit_per_applicant'])} comes from calibration alone, {money(fc['profit_per_applicant'] - b_cal['profit_per_applicant'])} from {SEL}.",
    f"Isotonic trade-off: ties in scores lower PR-AUC on Test ({f4(TEST[SEL + '_raw']['pr_auc'])} -> {f4(TX['pr_auc'])}) and slightly AUC.",
    "Test exposure: 4 CLI runs + 1 notebook run; Test shown in 3 of them; the cap and one benchmark were added afterwards (see AI_AUDIT).",
    "Data drift: static snapshot, no out-of-time validation; monitor ECE and mean PD, recalibrate on recent data.",
    "Economics are assumptions; age is used as a feature (may be restricted); no fairness analysis.",
    "RevolvingUtilization is not winsorised, which probably handicaps the logistic baseline.",
], size=17, gap=9)

prs.save(str(OUT))

# --- layout sanity check: every shape must lie inside the slide ---
bad = []
for i, sl in enumerate(prs.slides, 1):
    for sh in sl.shapes:
        if sh.left < 0 or sh.top < 0 or sh.left + sh.width > SW + 10 or sh.top + sh.height > SH + 10:
            bad.append((i, sh.shape_type, round(sh.left / 914400, 2), round(sh.top / 914400, 2)))
print(f"Wrote {OUT} ({len(prs.slides)} slides); shapes outside the slide: {bad or 'none'}")
assert 10 <= len(prs.slides) <= 12 and not bad
