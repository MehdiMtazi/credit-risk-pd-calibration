"""Version française du rapport : report/Report_Group_Solo_FR.pdf.

Même logique que src/make_report.py : tous les chiffres sont lus dans results/metrics.json et
results/eda_stats.json (rien n'est saisi à la main), et les mêmes figures (en anglais) de
report/figures/ sont réutilisées. Ce script n'est PAS inclus dans le zip Moodle.
Lancer :  python french/make_report_fr.py
Remarque : les polices de base de fpdf2 ne gèrent que le latin-1 ; le texte évite donc « œ » et les guillemets typographiques.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data_prep import ROOT  # noqa: E402

FIG = ROOT / "report" / "figures"
OUT = ROOT / "report" / "Report_Group_Solo_FR.pdf"
M = json.loads((ROOT / "results" / "metrics.json").read_text())
E = json.loads((ROOT / "results" / "eda_stats.json").read_text())

NAVY, GREY = (31, 78, 121), (90, 90, 90)
MODELS = ["LogReg_L2", "LogReg_L2_enriched", "RandomForest", "LightGBM", "XGBoost"]
NICE = {"LogReg_L2": "LogReg L2 (brute)", "LogReg_L2_enriched": "LogReg L2 enrichie", "RandomForest": "Random Forest",
        "LightGBM": "LightGBM", "XGBoost": "XGBoost"}
METH_FR = {"isotonic": "isotonique", "sigmoid": "Platt (sigmoïde)"}
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
BIZ = M["config"]["business_assumptions_ILLUSTRATIVE"]
LOSS = BIZ["exposure_at_default"] * BIZ["lgd"]
SEL, METH = M["selection"]["selected_model"], M["selection"]["selected_method"]
MF = METH_FR[METH]
TEST, TPROFIT = M["test"]["metrics"], M["test"]["profit"]
BV = M["business_val"]

# Mêmes chiffres que la version anglaise : on garde le format numérique (point décimal, virgule des milliers).
pct = lambda v, d=2: f"{v * 100:.{d}f}%"
f4 = lambda v: f"{v:.4f}"
money = lambda v: f"{v:,.0f}"


class Report(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*GREY)
        self.cell(0, 6, f"Calibration de la PD en risque de crédit - Groupe Solo - page {self.page_no()}/{{nb}}", align="C")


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


# ------------------------------------------------------------------ titre ------------
today = date.today()
pdf.set_font("Helvetica", "B", 17)
pdf.set_text_color(*NAVY)
pdf.multi_cell(0, 8, "Scoring du risque de crédit et calibration de la probabilité de défaut", new_x="LMARGIN", new_y="NEXT")
pdf.set_font("Helvetica", "", 9.5)
pdf.set_text_color(*GREY)
pdf.cell(0, 5, f"ESILV A4 - LAB 5  |  Groupe Solo  |  Auteur : Mehdi Tazi  |  {today.day} {MONTHS[today.month - 1]} {today.year}"
         "  |  Version française (aide à l'oral)", new_x="LMARGIN", new_y="NEXT")
pdf.set_text_color(0, 0, 0)

# ------------------------------------------------------------------ 1. contexte ------
h1("1. Contexte et problématique")
tx = TEST[f"{SEL}_calibrated_{METH}"]
para(f"Un prêteur doit décider lesquels de ses {E['n_rows']:,} candidats accepter. Classer les candidats ne suffit pas : le "
     "profit attendu d'un prêt dépend du __niveau__ de sa probabilité de défaut (PD), donc la PD doit être "
     "**calibrée**. La tâche comporte trois étapes : (i) estimer la PD avec une baseline de régression logistique régularisée et "
     "trois ensembles d'arbres, (ii) calibrer les probabilités (Platt contre isotonique), et (iii) choisir le seuil "
     "d'acceptation qui maximise le profit net attendu tout en gardant le taux de défaut des prêts acceptés sous "
     f"{pct(BIZ['max_default_rate'], 1)}. Données : Kaggle __Give Me Some Credit__ ({E['n_features']} variables, cible binaire "
     f"`SeriousDlqin2yrs`, taux de défaut {pct(E['default_rate'])}).")
h2("Résultats clés (jeu de Test, évalué une seule fois)")
TP_ = TPROFIT
g_cal = TP_["baseline_LogReg_L2_calibrated"]["profit_per_applicant"] - TP_["baseline_LogReg_L2"]["profit_per_applicant"]
g_fe = TP_["LogReg_L2_enriched_calibrated"]["profit_per_applicant"] - TP_["baseline_LogReg_L2_calibrated"]["profit_per_applicant"]
g_mod = TP_["final_calibrated"]["profit_per_applicant"] - TP_["LogReg_L2_enriched_calibrated"]["profit_per_applicant"]
bullets([
    f"Classement : {SEL} atteint un ROC-AUC de **{f4(tx['roc_auc'])}** (Gini {f4(tx['gini'])}, KS {f4(tx['ks'])}) contre "
    f"{f4(TEST['baseline_LogReg_L2']['roc_auc'])} pour la baseline logistique brute et "
    f"{f4(TEST['LogReg_L2_enriched_raw']['roc_auc'])} pour la régression logistique sur variables construites.",
    f"Calibration : {SEL} avec poids de classes a un score de Brier de {f4(TEST[SEL + '_raw']['brier'])} ; après calibration "
    f"{MF}, il tombe à **{f4(tx['brier'])}** (baseline : {f4(TEST['baseline_LogReg_L2']['brier'])}).",
    f"Décision : accepter {pct(TPROFIT['final_calibrated']['accept_rate'], 1)} des candidats rapporte "
    f"**{money(TPROFIT['final_calibrated']['profit_per_applicant'])}** de profit par candidat contre "
    f"{money(TPROFIT['accept_all']['profit_per_applicant'])} si l'on accepte tout le monde (économie illustrative, section 5).",
    f"D'où vient le gain : par rapport à la baseline brute ({money(TP_['baseline_LogReg_L2']['profit_per_applicant'])} par candidat), "
    f"la calibration ajoute **{money(g_cal)}**, le feature engineering **{money(g_fe)}** et le passage à {SEL} seulement **{money(g_mod)}**.",
])

# ------------------------------------------------------------------ 2. données -------
h1("2. Données et prétraitement sans fuite")
para("Le fichier est chargé avec `index_col=0` pour que la colonne d'identifiant de ligne ne serve pas de variable. Les données sont "
     "découpées **avant toute transformation apprise** par un split stratifié 60/20/20 (`random_state=42`). Train ajuste les modèles ; "
     "Validation compare les modèles, ajuste les calibrateurs et choisit le seuil ; Test n'est évalué qu'une seule fois, à la toute fin.")
sp = E["split"]
table([["Jeu", "Lignes", "Taux de défaut"]] +
      [[k.capitalize(), f"{v['n']:,}", pct(v["default_rate"], 3)] for k, v in sp.items()],
      (40, 40, 40), caption="Tableau 1 - Split stratifié (taux de défaut identiques, aucun index en commun).")
bullets([
    "**Règles ligne par ligne (aucune statistique apprise, sûres avant le split) :** `age == 0` -> NaN ; codes 96/98 dans les trois "
    "compteurs de retard -> NaN plus un indicateur binaire `LateCodeFlag`.",
    "**Appris sur Train uniquement** (`CreditPreprocessor` dans un Pipeline scikit-learn) : imputation par la médiane, indicateurs "
    f"de valeurs manquantes pour `MonthlyIncome` et `NumberOfDependents`, `DebtRatio` plafonné au 99e percentile de Train "
    f"({E['train_debt_ratio_p99']:,.0f}) ; `StandardScaler` pour la baseline logistique.",
    "**Feature engineering (modèles enrichis, également appris sur Train uniquement) :** `RevolvingUtilization` winsorisée à son p99 de Train ; "
    "`TotalPastDue` (retards 30-59j + 60-89j + 90j+) ; `SeriousLateRatio` (part des retards 90j+ dans le total des retards, 0 s'il n'y en a pas) ; "
    "`IncomePerDependent` = MonthlyIncome / (1 + NumberOfDependents), calculé après imputation.",
    "Pas de SMOTE : le rééchantillonnage déforme le taux de défaut a priori, donc les probabilités que l'on veut calibrer.",
])
a, dm = E["anomalies"], E["debt_ratio_vs_missing_income"]
h2("Anomalies des données")
table([["Anomalie", "Nombre / taux", "Traitement"],
       ["age == 0", f"{a['age_equal_0']}", "mis à NaN, imputé à la médiane"],
       ["Codes 96/98 dans les compteurs de retard", f"{a['rows_with_any_late_code']} lignes (mêmes lignes dans les 3 colonnes)",
        "NaN + LateCodeFlag"],
       ["DebtRatio > 1", f"{a['debt_ratio_gt_1']:,}", "plafonné au p99 de Train"],
       ["DebtRatio > 100", f"{a['debt_ratio_gt_100']:,}", "plafonné au p99 de Train"],
       ["RevolvingUtilization > 1", f"{a['revolving_util_gt_1']:,} (max {a['revolving_util_max']:,.0f})",
        "baseline brute : conservée ; enrichie : p99 de Train"],
       ["MonthlyIncome manquant", pct(E["missing_rate_raw"]["MonthlyIncome"], 1), "médiane + indicateur"],
       ["NumberOfDependents manquant", pct(E["missing_rate_raw"]["NumberOfDependents"], 1), "médiane + indicateur"]],
      (58, 62, 62), caption="Tableau 2 - Anomalies du fichier brut (comptages descriptifs, rien n'est appris).")
para(f"**Les lignes 96/98.** Exactement {a['rows_with_any_late_code']} candidats portent le code de remplissage 96 ou 98, toujours dans "
     f"les trois colonnes de retard à la fois, et {pct(a['default_rate_late_code_rows'], 1)} d'entre eux ont fait défaut contre "
     f"{pct(E['default_rate'])} au global. Ce ne sont pas de vrais nombres de retards : les valeurs sont donc retirées, mais "
     "l'indicateur conserve leur fort signal pour les modèles. **DebtRatio.** "
     f"{pct(dm['share_debt_ratio_gt_1_when_income_missing'], 1)} des candidats sans revenu renseigné ont un DebtRatio > 1 "
     f"(médiane {dm['median_debt_ratio_when_income_missing']:,.0f}), contre {pct(dm['share_debt_ratio_gt_1_when_income_observed'], 1)} "
     f"quand le revenu est observé (médiane {dm['median_debt_ratio_when_income_observed']:.2f}). Cela suggère que ce ratio n'en est "
     "pas vraiment un quand le revenu est inconnu, d'où le plafonnement et l'indicateur de revenu manquant "
     "(une inférence tirée de ce motif, non documentée dans le jeu de données).")
fig_pair("eda_late_code_flag.png", "eda_debt_ratio.png", 80,
         "Figure 1 - Taux de défaut des lignes avec un code 96/98 (gauche) ; DebtRatio en échelle log avec le plafond p99 de Train (droite).")

# ------------------------------------------------------------------ 3. modèles -------
h1("3. Baseline et comparaison des modèles")
cv = M["baseline_cv_5fold_train"]
para("**Baseline brute :** imputation par la médiane + standardisation + régression logistique L2 (C=1) dans un seul Pipeline, sur les "
     "variables d'origine. **Régression logistique enrichie :** le même modèle sur les variables construites de la section 2. **Modèles "
     "avancés** (variables construites) (pas de grid search, réglages fixes et régularisés, `n_jobs=-1`) : Random Forest (300 arbres, profondeur 10, "
     "feuille min 50, `class_weight='balanced'`), LightGBM (300 arbres, lr 0.05, 31 feuilles, min child 100, `class_weight='balanced'`), "
     f"XGBoost (300 arbres, profondeur 4, lr 0.05, `scale_pos_weight` = {M['config']['scale_pos_weight_train']:.2f}). "
     "Pondérer les classes aide le classement mais gonfle les probabilités prédites, ce que la section 4 corrige.")
K = ["roc_auc", "gini", "ks", "pr_auc", "brier", "log_loss"]
KFR = {"roc_auc": "ROC AUC", "gini": "Gini", "ks": "KS", "pr_auc": "PR AUC", "brier": "Brier", "log_loss": "Log-loss"}
table([["Métrique", "CV 5 plis sur Train (moyenne +/- écart-type)"]] +
      [[KFR[k], f"{cv[k]['mean']:.4f} +/- {cv[k]['std']:.4f}"] for k in K],
      (60, 70), caption="Tableau 3 - Baseline (régression logistique L2), CV stratifiée à 5 plis sur Train.")
rows = [["Modèle", "AUC Train", "AUC Val", "Gini", "KS", "PR-AUC", "Brier", "Log-loss"]]
for n in MODELS:
    v, tr = M["models"][n]["val_raw"], M["models"][n]["train_raw"]
    rows.append([NICE[n], f4(tr["roc_auc"]), f4(v["roc_auc"]), f4(v["gini"]), f4(v["ks"]), f4(v["pr_auc"]),
                 f4(v["brier"]), f4(v["log_loss"])])
table(rows, (38, 20, 20, 20, 20, 22, 20, 22), caption="Tableau 4 - Métriques sur Validation avant calibration.")
TREES = ["RandomForest", "LightGBM", "XGBoost"]
aucs = [M["models"][n]["val_raw"]["roc_auc"] for n in TREES]
gaps = {n: M["models"][n]["train_raw"]["roc_auc"] - M["models"][n]["val_raw"]["roc_auc"] for n in MODELS}
widest = max(gaps, key=gaps.get)
ab_lr, ab_x = M["ablation_logreg_ru_cap_only"]["val_raw"], M["ablation_xgboost_original_features"]["val_raw"]
v_raw, v_enr, v_x = (M["models"][n]["val_raw"] for n in ("LogReg_L2", "LogReg_L2_enriched", "XGBoost"))
rows = [["Validation, probabilités brutes", "AUC", "Gini", "KS", "PR-AUC", "Brier"]]
for lab_, d_ in [("LogReg L2, variables d'origine (baseline)", v_raw), ("  + RevolvingUtilization winsorisée seule", ab_lr),
                 ("  + winsorisée + 3 variables construites", v_enr), ("XGBoost, variables d'origine", ab_x),
                 ("XGBoost, variables construites", v_x)]:
    rows.append([lab_] + [f4(d_[k]) for k in ("roc_auc", "gini", "ks", "pr_auc", "brier")])
table(rows, (66, 22, 22, 22, 22, 22), size=7.8, caption="Tableau 5 - Ablation du feature engineering (même split Train/Validation).")
para(f"**Le feature engineering compte surtout pour le modèle linéaire.** Winsoriser `RevolvingUtilization` seule fait passer l'AUC "
     f"logistique de {f4(v_raw['roc_auc'])} à {f4(ab_lr['roc_auc'])} ; les trois variables construites n'ajoutent que "
     f"{v_enr['roc_auc'] - ab_lr['roc_auc']:.4f} de plus. XGBoost est insensible ({f4(ab_x['roc_auc'])} -> {f4(v_x['roc_auc'])}) car les arbres "
     f"ignorent les changements d'échelle monotones. L'écart d'AUC entre le meilleur modèle d'arbres et la régression logistique "
     f"se réduit donc de {v_x['roc_auc'] - v_raw['roc_auc']:.3f} à {v_x['roc_auc'] - v_enr['roc_auc']:.3f}. Les trois modèles d'arbres sont à "
     f"{max(aucs) - min(aucs):.4f} d'AUC les uns des autres ; {NICE.get(widest, widest)} a le plus grand écart d'AUC entre Train et Validation "
     f"({gaps[widest]:.3f}, léger surapprentissage). Le Brier et la log-loss paraissent mauvais pour les arbres uniquement parce que leurs "
     "probabilités sont gonflées (section suivante), pas parce qu'ils classent mal.")
fig("roc_curves.png", 78, "Figure 2 - Courbes ROC sur Validation (pointillé : modèle retenu, calibré hors-échantillon).")

# ------------------------------------------------------------------ 4. calibration ---
h1("4. Analyse de la calibration des probabilités")
mp = {n: M["models"][n]["val_raw"]["mean_pred"] for n in MODELS}
para(f"Avec `class_weight='balanced'` ou `scale_pos_weight`, les défaillants comptent environ "
     f"{M['config']['scale_pos_weight_train']:.1f} fois plus que les bons emprunteurs pendant l'entraînement. La PD moyenne prédite "
     f"sur Validation est donc de {pct(mp['RandomForest'], 1)} (RF), {pct(mp['LightGBM'], 1)} (LightGBM) et "
     f"{pct(mp['XGBoost'], 1)} (XGBoost), alors que le vrai taux de défaut est de {pct(E['split']['val']['default_rate'])}. "
     "Les calibrateurs (Platt = sigmoïde ; isotonique) sont ajustés sur Validation avec le modèle de base figé "
     "(`FrozenEstimator`). Pour ne pas évaluer un calibrateur sur ses propres données d'ajustement, la comparaison ci-dessous utilise des "
     "prédictions **hors-échantillon à 5 plis** sur Validation.")
rows = [["Modèle", "Brier brut", "Brier Platt", "Brier iso", "ECE brut", "ECE Platt", "ECE iso", "LL brut", "LL Platt", "LL iso"]]
for n in MODELS:
    e = M["models"][n]
    r, s, i = e["val_raw"], e["val_oof_sigmoid"], e["val_oof_isotonic"]
    rows.append([NICE[n], f4(r["brier"]), f4(s["brier"]), f4(i["brier"]), f4(r["ece"]), f4(s["ece"]), f4(i["ece"]),
                 f4(r["log_loss"]), f4(s["log_loss"]), f4(i["log_loss"])])
table(rows, (32, 16, 17, 16, 16, 17, 16, 16, 17, 16), size=7.3,
      caption="Tableau 6 - Brier, ECE (10 classes d'effectifs égaux) et log-loss (LL) sur Validation, avant/après calibration.")
fig("calibration_before_after.png", 150, "Figure 3 - Diagrammes de fiabilité sur Validation (calibration hors-échantillon).")
iso_best = all(M["models"][n]["val_oof_isotonic"]["brier"] < min(M["models"][n]["val_oof_sigmoid"]["brier"], M["models"][n]["val_raw"]["brier"]) for n in MODELS)
platt_rank = all(M["models"][n]["val_oof_sigmoid"]["roc_auc"] > M["models"][n]["val_oof_isotonic"]["roc_auc"] and
                 M["models"][n]["val_oof_sigmoid"]["pr_auc"] > M["models"][n]["val_oof_isotonic"]["pr_auc"] for n in MODELS)
assert iso_best and platt_rank, "le texte suppose : isotonique = meilleur Brier et Platt = meilleur classement pour chaque modèle"
para(f"Les deux calibrateurs suppriment presque tout le biais. L'isotonique donne le Brier le plus bas pour chaque modèle, donc la "
     f"règle de sélection (Brier hors-échantillon le plus bas sur Validation, fixée à l'avance) retient **{SEL} + {MF}** "
     f"(Brier {f4(M['selection']['val_oof_brier'])}). Pour chaque modèle, Platt conserve une AUC et une PR-AUC un peu plus élevées "
     "que l'isotonique, car il préserve exactement l'ordre des scores.")
rows = [["Modèle (Test, évalué une fois)", "AUC", "Gini", "KS", "PR-AUC", "Brier", "Log-loss", "ECE"]]
for k, v in TEST.items():
    lab = {"baseline_LogReg_L2": "LogReg L2 baseline brute", "baseline_LogReg_L2_calibrated_isotonic": "LogReg L2 brute + isotonique",
           "LogReg_L2_enriched_raw": "LogReg L2 enrichie", "LogReg_L2_enriched_calibrated_isotonic": "LogReg L2 enrichie + isotonique",
           f"{SEL}_raw": f"{SEL} brut", f"{SEL}_calibrated_{METH}": f"{SEL} + {MF}"}[k]
    rows.append([lab] + [f4(v[x]) for x in ["roc_auc", "gini", "ks", "pr_auc", "brier", "log_loss", "ece"]])
table(rows, (50, 18, 18, 18, 18, 18, 20, 18), size=7.6, caption="Tableau 7 - Confirmation sur le jeu de Test (évalué une seule fois).")

# ------------------------------------------------------------------ 5. profit --------
h1("5. Optimisation du profit attendu et analyse de sensibilité")
para("**Les hypothèses économiques sont illustratives et ne figurent pas dans le jeu de données.** "
     f"Montant du prêt {money(BIZ['exposure_at_default'])} ; LGD {pct(BIZ['lgd'], 0)} (perte par défaut {money(LOSS)}) ; "
     f"marge nette {money(BIZ['revenue_if_repaid'])} par prêt remboursé. Un candidat de PD p a un profit attendu de "
     f"(1-p) x {money(BIZ['revenue_if_repaid'])} - p x {money(LOSS)}, positif sous la PD d'équilibre de "
     f"{pct(BV['break_even_pd'], 1)}. Les candidats sont acceptés par PD croissante ; le seuil maximise le profit attendu "
     f"sur Validation sous la contrainte d'une PD moyenne du portefeuille accepté d'au plus {pct(BIZ['max_default_rate'], 1)}. "
     "Un premier essai avec un plafond de 5 % ne jouait jamais (l'optimum de profit donne déjà environ 3 % de défauts) ; le plafond a donc "
     "été fixé à 2.5 %, un choix métier validé par l'auteur.")
fig("profit_vs_threshold.png", 118,
    f"Figure 4 - Profit attendu et taux de défaut attendu des prêts acceptés selon le seuil (Validation, {MF} hors-échantillon).")
lab = {"accept_all": "Accepter tout le monde", "baseline_LogReg_L2": "LogReg L2 (PD brute)",
       "baseline_LogReg_L2_calibrated": "LogReg L2 brute + isotonique", "LogReg_L2_enriched_calibrated": "LogReg L2 enrichie + isotonique",
       "final_raw_uncalibrated": f"{SEL} brut (non calibré)",
       "final_calibrated": f"{SEL} + {MF}"}
rows = [["Stratégie (Test)", "Seuil", "Acceptés", "Taux de défaut des acceptés", "Profit / candidat", "Profit total"]]
for k, name in lab.items():
    d = TPROFIT[k]
    rows.append([name, f"{d['threshold']:.4f}" if "threshold" in d else "-", pct(d["accept_rate"], 1),
                 pct(d["default_rate_accepted"]), money(d["profit_per_applicant"]), money(d["realized_profit"])])
table(rows, (54, 18, 22, 34, 27, 27), bold_row=len(rows) - 1, size=7.6,
      caption="Tableau 8 - Résultat réalisé sur Test des seuils choisis sur Validation (30,000 candidats).")
fc, fr = TPROFIT["final_calibrated"], TPROFIT["final_raw_uncalibrated"]
para(f"Utiliser des scores pondérés non calibrés dans la règle de profit coûte cher : comme ils surestiment toutes les PD, le seuil "
     f"({fr['threshold']:.3f}) n'accepte que {pct(fr['accept_rate'], 1)} des candidats et rapporte "
     f"{money(fr['profit_per_applicant'])} par candidat. Le profit attendu du modèle calibré "
     f"({money(fc['expected_profit_claimed'])}) est proche de ce qui est réalisé sur Test ({money(fc['realized_profit'])}), "
     f"et son taux de défaut réalisé parmi les prêts acceptés est de {pct(fc['default_rate_accepted'])} sur Test "
     f"({pct(BV['final_calibrated_oof']['default_rate_accepted'])} sur Validation). Le plafond de {pct(BIZ['max_default_rate'], 1)} s'applique à la "
     "PD attendue (calibrée) du portefeuille accepté, donc le taux réalisé peut se retrouver un peu au-dessus par bruit d'échantillonnage.")
sens06 = [r for r in M["sensitivity_val"] if abs(r["lgd"] - 0.60) < 1e-9]
lo, hi = min(sens06, key=lambda r: r["profit_per_applicant"]), max(sens06, key=lambda r: r["profit_per_applicant"])
sl = {r["max_default_rate"]: r for r in M["sensitivity_val"] if abs(r["lgd"] - 0.8) < 1e-9}
para(f"**Sensibilité (Validation).** Avec une LGD de 60 %, le profit par candidat va de {money(lo['profit_per_applicant'])} "
     f"(plafond {pct(lo['max_default_rate'], 1)}) à {money(hi['profit_per_applicant'])} (plafond {pct(hi['max_default_rate'], 1)} ou plus large) : "
     "resserrer le plafond échange du volume d'acceptation contre de la qualité de portefeuille, et le plafond cesse de jouer vers 3 %. Une LGD plus élevée "
     f"abaisse le seuil et le profit (LGD 80 %, plafond 2.5 % : {money(sl[0.025]['profit_per_applicant'])} par candidat).")
fig("profit_sensitivity.png", 150, "Figure 5 - Taux d'acceptation et profit réalisé par candidat selon LGD x plafond de taux de défaut (Validation).")

# ------------------------------------------------------------------ 6. discussion -----
h1("6. Discussion critique et limites")
ea = M["error_analysis_val"]
top = ea["features_ranked_by_abs_std_diff"][:3]
fmt = lambda c: f"{c} ({ea['features'][c]['fn_mean']:.2f} contre {ea['features'][c]['tn_mean']:.2f})"
bullets([
    f"**D'où vient le gain.** Par rapport à la baseline brute, le pipeline final gagne {money(g_cal + g_fe + g_mod)} de plus par candidat "
    f"sur Test : {money(g_cal)} grâce à la calibration de la régression logistique, {money(g_fe)} grâce au feature engineering et seulement "
    f"{money(g_mod)} grâce au passage à {SEL}. Comparer {SEL} à la seule baseline brute surestimerait la valeur du modèle complexe.",
    f"**Compromis de l'isotonique.** L'isotonique gagne sur le Brier et l'ECE mais produit des fonctions en escalier avec des scores ex aequo : sur Test, la PR-AUC passe de "
    f"{f4(TEST[SEL + '_raw']['pr_auc'])} à {f4(tx['pr_auc'])} et l'AUC de {f4(TEST[SEL + '_raw']['roc_auc'])} à {f4(tx['roc_auc'])}. "
    "Si seul le classement comptait, Platt ou le score brut seraient préférables.",
    "**Exposition du jeu de Test.** Le pipeline a été exécuté neuf fois au total (ligne de commande et notebook) et les métriques Test ont été affichées dans "
    "plusieurs exécutions. Le plafond (5 % -> 2.5 %), la baseline calibrée comme point de comparaison et le feature engineering ont tous été introduits après avoir vu "
    "des chiffres Test. Aucun modèle, hyperparamètre ou seuil n'a été choisi sur Test, mais le protocole a été affaibli "
    "(détails dans ai_governance/AI_AUDIT.md).",
    "**Dérive des données.** Un seul instantané sans date : pas de validation hors période. Si la population change, la calibration se dégrade "
    f"en premier ; surveiller l'ECE et la PD moyenne, et réajuster le calibrateur. L'isotonique repose sur {E['split']['val']['n']:,} lignes de Validation "
    f"(environ {round(E['split']['val']['n'] * E['split']['val']['default_rate']):,} défauts).",
    "**Économie et équité.** La marge, la LGD et l'exposition sont des hypothèses, pas des données. L'âge est une variable (restreinte dans certaines "
    "juridictions) et aucune analyse d'équité n'a été faite.",
])
h2("Interprétabilité et analyse d'erreurs (Validation)")
fig("shap_summary.png", 112, "Figure 6 - Résumé SHAP du modèle XGBoost sur un échantillon stratifié de Validation de "
    f"{M['shap_xgboost']['n_sample']:,} candidats (log-odds du modèle brut).")
para(f"Au seuil retenu ({ea['cutoff']:.3f}), {ea['n_accepted']:,} candidats de Validation sont acceptés ; "
     f"**{ea['n_false_negative']} sont des faux négatifs** (acceptés mais en défaut, {pct(ea['fn_rate_among_accepted'])} des acceptés), "
     f"soit {pct(ea['share_of_all_defaulters_accepted'], 1)} de tous les défaillants qui passent entre les mailles. Comparés aux vrais négatifs, ils ont une "
     f"utilisation moyenne du crédit renouvelable plus élevée, plus d'historique de retards, et sont plus jeunes. Plus grands écarts standardisés (faux négatifs contre vrais négatifs) : "
     f"{' ; '.join(fmt(c) for c in top)}. Leur PD calibrée moyenne ({pct(ea['mean_calibrated_pd_fn'])} contre {pct(ea['mean_calibrated_pd_tn'])}) "
     "montre que le modèle les classe bien comme plus risqués, mais pas assez pour franchir le seuil.")

pdf.output(str(OUT))
print(f"Écrit {OUT} ({pdf.page_no()} pages)")
assert pdf.page_no() <= 6, f"le rapport fait {pdf.page_no()} pages (max 6)"
