"""Version française de la présentation : slides/Presentation_Group_Solo_FR.pptx.

Même structure (12 slides), mêmes tableaux et mêmes figures que src/make_slides.py ; tous les chiffres sont lus dans
results/metrics.json et results/eda_stats.json. Les figures (en anglais) viennent de report/figures/.
Ce script n'est PAS inclus dans le zip Moodle.
Lancer :  python french/make_slides_fr.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data_prep import ROOT  # noqa: E402

FIG = ROOT / "report" / "figures"
OUT = ROOT / "slides" / "Presentation_Group_Solo_FR.pptx"
OUT.parent.mkdir(exist_ok=True)
M = json.loads((ROOT / "results" / "metrics.json").read_text())
E = json.loads((ROOT / "results" / "eda_stats.json").read_text())

NAVY, GREY, LIGHT = RGBColor(31, 78, 121), RGBColor(90, 90, 90), RGBColor(234, 240, 247)
WHITE, BLACK = RGBColor(255, 255, 255), RGBColor(30, 30, 30)
MODELS = ["LogReg_L2", "LogReg_L2_enriched", "RandomForest", "LightGBM", "XGBoost"]
NICE = {"LogReg_L2": "LogReg L2 (brute)", "LogReg_L2_enriched": "LogReg L2 enrichie", "RandomForest": "Random Forest",
        "LightGBM": "LightGBM", "XGBoost": "XGBoost"}
METH_FR = {"isotonic": "isotonique", "sigmoid": "Platt (sigmoïde)"}
BIZ = M["config"]["business_assumptions_ILLUSTRATIVE"]
LOSS = BIZ["exposure_at_default"] * BIZ["lgd"]
SEL, METH = M["selection"]["selected_model"], M["selection"]["selected_method"]
MF = METH_FR[METH]
TEST, TP, BV = M["test"]["metrics"], M["test"]["profit"], M["business_val"]
TX = TEST[f"{SEL}_calibrated_{METH}"]

# Mêmes chiffres que la version anglaise : format numérique conservé (point décimal, virgule des milliers).
pct = lambda v, d=2: f"{v * 100:.{d}f}%"
f4 = lambda v: f"{v:.4f}"
money = lambda v: f"{v:,.0f}"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
state = {"n": 0}


def new_slide(title: str, notes: str = ""):
    assert len(title) <= 62, f"titre trop long pour une ligne : {title}"
    s = prs.slides.add_slide(BLANK)
    state["n"] += 1
    bar = s.shapes.add_shape(1, 0, 0, SW, Inches(1.0))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.5), Inches(0.12), SW - Inches(1.0), Inches(0.76))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.text = title; p.font.size = Pt(26); p.font.bold = True; p.font.color.rgb = WHITE
    ft = s.shapes.add_textbox(Inches(0.5), Inches(7.08), SW - Inches(1.0), Inches(0.3))
    p = ft.text_frame.paragraphs[0]
    p.text = f"Calibration de la PD en risque de crédit  |  Groupe Solo  |  Mehdi Tazi        {state['n']}"
    p.font.size = Pt(10); p.font.color.rgb = GREY; p.alignment = PP_ALIGN.RIGHT
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def bullets(s, x, y, w, h, items, size=18, gap=8):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = "•  " + it
        r.font.size = Pt(size); r.font.color.rgb = BLACK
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


# 1 ----------------------------------------------------------------- titre
s = prs.slides.add_slide(BLANK); state["n"] += 1
bg = s.shapes.add_shape(1, 0, 0, SW, SH); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
tb = s.shapes.add_textbox(Inches(0.9), Inches(1.9), Inches(11.5), Inches(2.6))
tf = tb.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]; p.text = "Scoring du risque de crédit et calibration de la probabilité de défaut"
p.font.size = Pt(38); p.font.bold = True; p.font.color.rgb = WHITE
p = tf.add_paragraph(); p.text = "D'un score de classement à une PD calibrée, puis à un seuil d'acceptation qui maximise le profit"
p.font.size = Pt(20); p.font.color.rgb = RGBColor(200, 215, 235)
tb = s.shapes.add_textbox(Inches(0.9), Inches(5.6), Inches(11.5), Inches(1.0))
p = tb.text_frame.paragraphs[0]; p.text = "ESILV A4 - LAB 5  |  Groupe Solo  |  Mehdi Tazi  |  Version française"
p.font.size = Pt(16); p.font.color.rgb = WHITE

# 2 ----------------------------------------------------------------- problème
s = new_slide("Pourquoi calibrer les probabilités",
              "Une règle de profit utilise le niveau de la PD, pas seulement le classement. Un score bien classé mais gonflé fait accepter trop peu de clients.")
bullets(s, 0.7, 1.5, 7.3, 5.2, [
    f"Accepter ou refuser {E['n_rows']:,} candidats (Give Me Some Credit).",
    "Le profit d'un prêt dépend du niveau de la PD, pas seulement du classement.",
    "Objectif : une PD calibrée, puis un seuil optimal sous un plafond de défaut.",
    "Modèles : régression logistique (brute, enrichie) contre RF, LightGBM, XGBoost.",
], size=22, gap=18)
callout(s, 8.5, 1.5, 4.2, 1.3, f"{pct(E['default_rate'])} de défauts\n{E['n_rows']:,} candidats", 20)
callout(s, 8.5, 3.1, 4.2, 1.3, f"PD d'équilibre = {pct(BV['break_even_pd'], 1)}\n(économie illustrative)", 20)
callout(s, 8.5, 4.7, 4.2, 1.3, f"Plafond de défaut : {pct(BIZ['max_default_rate'], 1)}", 20)

# 3 ----------------------------------------------------------------- fuite
s = new_slide("Sans fuite : split d'abord, apprentissage sur Train seul",
              "Les règles ligne par ligne n'utilisent aucune statistique apprise, donc elles sont sûres avant le split. Les variables construites n'utilisent que des plafonds appris sur Train.")
sp = E["split"]
table(s, 0.6, 1.4, 5.2, [["Jeu", "Lignes", "Taux de défaut"]] +
      [[k.capitalize(), f"{v['n']:,}", pct(v["default_rate"], 3)] for k, v in sp.items()], size=16, row_h=0.5)
bullets(s, 0.6, 3.8, 5.4, 3.0, [
    "Split stratifié 60 / 20 / 20, random_state = 42.",
    "Train ajuste, Validation compare et calibre, Test est évalué une fois.",
], size=18, gap=10)
bullets(s, 6.4, 1.4, 6.5, 5.4, [
    "Règles avant le split : age == 0 et codes 96/98 -> NaN + indicateur.",
    "Appris sur Train seul : médianes, plafonds p99 (DebtRatio, RevolvingUtilization).",
    "Variables construites : TotalPastDue, SeriousLateRatio, IncomePerDependent.",
    "Tout est dans un Pipeline scikit-learn.",
    "Pas de SMOTE : il déforme les probabilités à calibrer.",
], size=19, gap=12)

# 4 ----------------------------------------------------------------- EDA
s = new_slide("EDA : retards = signal fort ; revenu souvent manquant",
              "Le nombre de retards a une relation monotone forte avec le défaut. Le revenu manque pour environ un candidat sur cinq.")
pic(s, "eda_late_payments.png", 0.4, 1.2, 12.5, 3.3)
pic(s, "eda_missing_values.png", 0.4, 4.55, 5.6, 2.4)
bullets(s, 6.3, 4.65, 6.6, 2.4, [
    f"MonthlyIncome manquant : {pct(E['missing_rate_raw']['MonthlyIncome'], 1)} ; NumberOfDependents : {pct(E['missing_rate_raw']['NumberOfDependents'], 1)}.",
    "Le taux de défaut grimpe nettement avec chaque retard supplémentaire.",
], size=16)

# 5 ----------------------------------------------------------------- anomalies
a, dm = E["anomalies"], E["debt_ratio_vs_missing_income"]
s = new_slide("Deux pièges dans les données : codes 96/98 et DebtRatio",
              "Les 269 lignes sont toujours les mêmes dans les trois colonnes de retard. Le motif du DebtRatio est une inférence, non documentée dans le jeu de données.")
pic(s, "eda_late_code_flag.png", 0.4, 1.2, 4.4, 3.6)
pic(s, "eda_debt_ratio.png", 4.9, 1.2, 4.9, 3.6)
bullets(s, 10.0, 1.3, 3.1, 3.6, [
    f"{a['rows_with_any_late_code']} lignes avec un code 96/98",
    f"{pct(a['default_rate_late_code_rows'], 1)} font défaut (contre {pct(E['default_rate'])})",
], size=15)
bullets(s, 0.6, 5.0, 12.2, 2.0, [
    "96/98 sont des codes de remplissage, pas des nombres : mis à NaN, et un indicateur garde le signal fort.",
    f"{pct(dm['share_debt_ratio_gt_1_when_income_missing'], 1)} des candidats sans revenu ont un DebtRatio > 1 (médiane {dm['median_debt_ratio_when_income_missing']:,.0f}) "
    f"contre {pct(dm['share_debt_ratio_gt_1_when_income_observed'], 1)} sinon : plafond p99 de Train + indicateur de revenu manquant.",
], size=16)

# 6 ----------------------------------------------------------------- variables + modèles
ab_lr, ab_x = M["ablation_logreg_ru_cap_only"]["val_raw"], M["ablation_xgboost_original_features"]["val_raw"]
v_raw, v_enr, v_x = (M["models"][n]["val_raw"] for n in ("LogReg_L2", "LogReg_L2_enriched", "XGBoost"))
s = new_slide("Le feature engineering aide la logistique, pas XGBoost",
              "Winsoriser RevolvingUtilization seule explique l'essentiel du gain de la logistique. Les arbres ignorent les changements d'échelle monotones.")
rows = [["Modèle (Validation)", "AUC Train", "AUC Val", "Gini", "KS", "PR-AUC", "Brier"]]
for n in MODELS:
    v, tr = M["models"][n]["val_raw"], M["models"][n]["train_raw"]
    rows.append([NICE[n], f4(tr["roc_auc"]), f4(v["roc_auc"]), f4(v["gini"]), f4(v["ks"]), f4(v["pr_auc"]), f4(v["brier"])])
table(s, 0.6, 1.3, 12.1, rows, col_w=[3.2, 1.5, 1.5, 1.4, 1.4, 1.5, 1.4], size=15, row_h=0.48)
bullets(s, 0.6, 4.45, 12.1, 2.5, [
    f"Winsoriser RevolvingUtilization seule : AUC logistique {f4(v_raw['roc_auc'])} -> {f4(ab_lr['roc_auc'])}.",
    f"Les 3 variables construites n'ajoutent que {v_enr['roc_auc'] - ab_lr['roc_auc']:.4f} (-> {f4(v_enr['roc_auc'])}).",
    f"XGBoost ne change pas : {f4(ab_x['roc_auc'])} -> {f4(v_x['roc_auc'])}.",
    f"Écart arbres contre logistique : {v_x['roc_auc'] - v_raw['roc_auc']:.3f} -> {v_x['roc_auc'] - v_enr['roc_auc']:.3f} d'AUC.",
], size=19, gap=8)

# 7 ----------------------------------------------------------------- ROC + SHAP
shap_top = list(M["shap_xgboost"]["mean_abs_shap"])[:3]
s = new_slide("Qualité du classement et facteurs clés (SHAP)",
              "Les valeurs SHAP portent sur un échantillon stratifié de 2,000 candidats de Validation, en log-odds du XGBoost brut avec poids de classes.")
pic(s, "roc_curves.png", 0.3, 1.2, 5.3, 5.7)
pic(s, "shap_summary.png", 5.7, 1.2, 7.3, 5.0)
bullets(s, 5.8, 6.25, 7.2, 0.8, [f"Principaux facteurs : {shap_top[0].replace('OfUnsecuredLines', '')}, {shap_top[1]}, {shap_top[2]}."], size=15, gap=0)

# 8 ----------------------------------------------------------------- calibration
mp = {n: M["models"][n]["val_raw"]["mean_pred"] for n in MODELS}
s = new_slide("Les poids de classes gonflent les PD ; la calibration corrige",
              "Les calibrateurs sont ajustés sur Validation avec le modèle de base figé. Les courbes sont hors-échantillon : un calibrateur n'est jamais évalué sur ses propres données.")
pic(s, "calibration_before_after.png", 0.3, 1.25, 8.3, 5.6)
bullets(s, 8.8, 1.5, 4.2, 5.3, [
    f"PD moyenne brute : XGBoost {pct(mp['XGBoost'], 0)} contre {pct(E['split']['val']['default_rate'], 1)} observé.",
    "Platt et isotonique sur un modèle figé.",
    "Évalué hors-échantillon sur Validation.",
    "Les deux se calent sur la diagonale.",
], size=19, gap=14)

# 9 ----------------------------------------------------------------- métriques de calibration
s = new_slide(f"L'isotonique gagne au Brier : {SEL} + {MF} retenu",
              "Règle de sélection fixée à l'avance : Brier hors-échantillon le plus bas sur Validation parmi les variantes calibrées.")
rows = [["Validation", "Brier brut", "Platt", "Isotonique", "ECE brut", "Platt", "Isotonique"]]
for n in MODELS:
    e = M["models"][n]
    rows.append([NICE[n], f4(e["val_raw"]["brier"]), f4(e["val_oof_sigmoid"]["brier"]), f4(e["val_oof_isotonic"]["brier"]),
                 f4(e["val_raw"]["ece"]), f4(e["val_oof_sigmoid"]["ece"]), f4(e["val_oof_isotonic"]["ece"])])
table(s, 0.6, 1.4, 12.1, rows, col_w=[3.2, 1.5, 1.4, 1.5, 1.5, 1.4, 1.5], size=15, row_h=0.5)
bullets(s, 0.6, 4.9, 12.1, 2.0, [
    f"Brier sur Test : {f4(TEST[SEL + '_raw']['brier'])} -> {f4(TX['brier'])} ; ECE {f4(TEST[SEL + '_raw']['ece'])} -> {f4(TX['ece'])}.",
    f"L'AUC sur Test bouge à peine : {f4(TEST[SEL + '_raw']['roc_auc'])} -> {f4(TX['roc_auc'])}.",
    f"Retenu : {SEL} + {MF} (Brier {f4(M['selection']['val_oof_brier'])}).",
], size=20, gap=12)

# 10 ---------------------------------------------------------------- profit
fc = TP["final_calibrated"]
s = new_slide("Seuil optimal du profit sous plafond de défaut",
              "Les hypothèses économiques sont illustratives et ne figurent pas dans le jeu de données. Les candidats sont acceptés par PD croissante.")
pic(s, "profit_vs_threshold.png", 0.3, 1.2, 7.9, 5.7)
bullets(s, 8.4, 1.4, 4.6, 5.4, [
    f"Prêt {money(BIZ['exposure_at_default'])}, LGD {pct(BIZ['lgd'], 0)} (perte {money(LOSS)}).",
    f"Marge {money(BIZ['revenue_if_repaid'])} par prêt remboursé.",
    f"Plafond de défaut des acceptés : {pct(BIZ['max_default_rate'], 1)}.",
    f"Seuil {BV['final_calibrated_oof']['threshold']:.3f} : {pct(BV['final_calibrated_oof']['accept_rate'], 1)} acceptés (Validation).",
], size=18, gap=14)

# 11 ---------------------------------------------------------------- sensibilité + test
s = new_slide("Sensibilité (Validation) et profit réalisé sur Test",
              "Profit par candidat, 30,000 candidats dans Test. Les seuils ont été choisis sur Validation.")
pic(s, "profit_sensitivity.png", 0.3, 1.15, 12.7, 2.5)
lab = {"accept_all": "Accepter tout le monde", "baseline_LogReg_L2": "LogReg L2 brute (PD brute)",
       "baseline_LogReg_L2_calibrated": "LogReg L2 brute + isotonique", "LogReg_L2_enriched_calibrated": "LogReg L2 enrichie + isotonique",
       "final_raw_uncalibrated": f"{SEL} brut", "final_calibrated": f"{SEL} + {MF}"}
rows = [["Stratégie (Test)", "Acceptés", "Défaut des acceptés", "Profit / candidat", "Profit total"]]
for k, name in lab.items():
    d = TP[k]
    rows.append([name, pct(d["accept_rate"], 1), pct(d["default_rate_accepted"]), money(d["profit_per_applicant"]), money(d["realized_profit"])])
table(s, 0.6, 3.8, 12.1, rows, col_w=[3.9, 1.5, 2.4, 2.1, 2.1], size=13, row_h=0.42, bold_last=True)

# 12 ---------------------------------------------------------------- discussion
b_raw, b_cal, b_enr = TP["baseline_LogReg_L2"], TP["baseline_LogReg_L2_calibrated"], TP["LogReg_L2_enriched_calibrated"]
g_cal = b_cal["profit_per_applicant"] - b_raw["profit_per_applicant"]
g_fe = b_enr["profit_per_applicant"] - b_cal["profit_per_applicant"]
g_mod = fc["profit_per_applicant"] - b_enr["profit_per_applicant"]
ea = M["error_analysis_val"]
s = new_slide("Discussion critique et limites",
              "À savoir expliquer : l'écart avec la baseline brute mélange les effets de la calibration, du feature engineering et du modèle.")
bullets(s, 0.7, 1.4, 12.0, 5.6, [
    f"Gain vs baseline brute : +{money(g_cal + g_fe + g_mod)} par candidat = {money(g_cal)} calibration + {money(g_fe)} variables + {money(g_mod)} {SEL}.",
    f"L'isotonique crée des ex aequo : PR-AUC sur Test {f4(TEST[SEL + '_raw']['pr_auc'])} -> {f4(TX['pr_auc'])}.",
    f"Erreurs : {ea['n_false_negative']} défaillants acceptés ({pct(ea['fn_rate_among_accepted'])}), plus d'utilisation et de retards, plus jeunes.",
    "Exposition de Test : 9 exécutions ; plafond, point de comparaison et variables ajoutés après avoir vu Test.",
    "Limites : instantané statique (dérive), économie supposée, pas d'analyse d'équité.",
], size=21, gap=16)

prs.save(str(OUT))

# --- contrôles de mise en page : aucune forme hors de la slide, estimation du débordement de texte ---
bad, over = [], []
for i, sl in enumerate(prs.slides, 1):
    for sh in sl.shapes:
        if sh.left < 0 or sh.top < 0 or sh.left + sh.width > SW + 10 or sh.top + sh.height > SH + 10:
            bad.append((i, round(sh.left / 914400, 2), round(sh.top / 914400, 2)))
        top = sh.top / 914400
        if sh.has_text_frame and sh.text_frame.text.strip() and i > 1 and 1.0 < top < 7.0 and sh.shape_type != 1:
            w, h = sh.width / 914400 - 0.2, 0.0
            for p in sh.text_frame.paragraphs:
                pt = ((p.runs[0].font.size if p.runs and p.runs[0].font.size else p.font.size) or Pt(18)).pt
                cpl = max(1, int(w * 72 / (pt * 0.52)))
                txt = "".join(r.text for r in p.runs) or p.text
                h += sum(max(1, math.ceil(len(t) / cpl)) for t in txt.split("\n")) * pt * 1.2 / 72 + (p.space_after.pt if p.space_after else 0) / 72
            if top + h + 0.1 > 7.0 or h > sh.height / 914400 + 0.4:
                over.append((i, round(top, 2), round(h, 2), sh.text_frame.text[:30]))
        if sh.has_table and top + sum(r.height for r in sh.table.rows) / 914400 > 7.0:
            over.append((i, "tableau trop bas"))
print(f"Écrit {OUT} ({len(prs.slides)} slides) ; formes hors slide : {bad or 'aucune'} ; débordement de texte estimé : {over or 'aucun'}")
assert len(prs.slides) == 12 and not bad and not over
