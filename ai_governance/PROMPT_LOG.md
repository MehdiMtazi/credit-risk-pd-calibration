# Prompt Log

Nine structured entries covering the constraints imposed on the AI assistant (Claude Code) and what came out of each step.
Prompts are summarised, not quoted verbatim. Language rule used throughout: explanations in French in the chat, every
artefact (code, comments, figures, report, slides, markdown) in English.

---

### Entry 1 - Project framing and hard constraints (Block 1)
- **Prompt:** Defined the project (credit risk PD calibration on Kaggle *Give Me Some Credit*), the metrics (ROC-AUC, Gini, KS, PR-AUC, Brier, log-loss, expected profit) and a 60-minute, 3-block plan with a checkpoint and an explicit "OK" before each block.
- **Constraint imposed:** never generate synthetic data; if `data/cs-training.csv` is missing, stop and say where to place it.
- **Outcome:** the assistant found the real CSV in the Downloads folder, verified 150,000 rows, 10 features and a 6.684% default rate, and only then copied it to `data/`.

### Entry 2 - Anti-leakage requirements (Block 1)
- **Prompt:** Stratified 60/20/20 split **before** any imputation, capping or scaling; every learned transformation inside a scikit-learn Pipeline fitted on Train only; Validation for model comparison, calibration and cut-off; Test evaluated once.
- **Outcome:** `src/data_prep.py` applies only row-wise deterministic rules before the split; `CreditPreprocessor` learns medians and the `DebtRatio` 99th percentile on Train only. Checked: no shared index between splits, no NaN left after preprocessing.

### Entry 3 - Data quality rules (Block 1)
- **Prompt:** Load with `index_col=0`; `age == 0` -> NaN; codes 96 and 98 in the late-payment counters -> NaN plus binary flags; cap `DebtRatio` at the Train p99.
- **Outcome:** 1 row with `age == 0` and 269 rows with 96/98 codes (54.6% default rate on those rows) were found; a `LateCodeFlag` column keeps that signal. A follow-up check showed that 93.9% of missing-income applicants have `DebtRatio > 1`.

### Entry 4 - Reproducibility and speed (Block 1)
- **Prompt:** `random_state=42` everywhere, relative paths with `pathlib`, pinned `requirements.txt`, no slow grid search (5-fold CV on the baseline, fixed regularised hyper-parameters for the tree models).
- **Outcome:** virtual environment created, versions pinned from the installed packages; the full pipeline runs in about 10 seconds on CPU.

### Entry 5 - Review checkpoint protocol (Block 1)
- **Prompt:** After each block: summarise with real numbers, list 2-3 risks of the implementation, provide ready-to-paste log entries, then wait for "OK".
- **Outcome:** Block 1 reviewed. A truncated chart title and the missing `libomp` library were identified and later documented in `AI_AUDIT.md`.

### Entry 6 - Block 2 specification (Block 2)
- **Prompt:** L2 logistic-regression baseline (median imputation + scaling in a Pipeline, 5-fold CV), Random Forest / LightGBM / XGBoost with class weighting, no SMOTE, Platt vs isotonic calibration before/after, profit-based cut-off under a default-rate cap with sensitivity analysis, all metrics exported to `results/metrics.json`, all curves saved in `report/figures/`.
- **Outcome:** `src/pipeline.py` implemented; every figure and metric is produced by the script. Selection rule fixed in advance: lowest out-of-fold Validation Brier among calibrated variants -> XGBoost + isotonic.

### Entry 7 - Calibration API constraint (Block 2)
- **Prompt:** With scikit-learn 1.6.1 use `FrozenEstimator` (or `cv=5` on Train) instead of `cv="prefit"` to avoid deprecation warnings.
- **Outcome:** `FrozenEstimator` used. Calibration quality is measured on 5-fold out-of-fold predictions of Validation so a calibrator never scores the data it was fitted on. The author then validated the Block 2 results and the economic assumptions (loan 10,000, LGD 60%, margin 1,000, cap 2.5%).

### Entry 8 - Final deliverables (Block 3)
- **Prompt:** Generate in English, by script and strictly from `results/metrics.json` and `results/eda_stats.json`: a 5-6 page PDF report with the required section structure, a 10-12 slide PowerPoint deck, `CONTRIBUTIONS.md` (all four modules to Mehdi Tazi), this prompt log (entries 1-8), `AI_AUDIT.md` with six named errors/limitations, and `build_submission.py` producing `Group_Solo_DS_Project.zip` with only the required tree and no `data/`.
- **Outcome:** `src/make_report.py` (5 pages), `src/make_slides.py` (12 slides), the three governance files and the packaging script were produced and checked: the zip content is listed and compared with the required tree by the script itself. During this step the assistant also measured two figures it had previously stated from memory (maximum of `RevolvingUtilization`, share of `DebtRatio > 1` when income is missing) and stored them in `results/eda_stats.json` so the report reads them from data.

### Entry 9 - Quality revision: feature engineering, SHAP, error analysis, tests (post-Block 3)
- **Prompt:** Within 25 minutes, without data leakage: (1) winsorise `RevolvingUtilization` at the Train p99 and add `TotalPastDue`, `SeriousLateRatio`, `IncomePerDependent` in `CreditPreprocessor`, then compare the raw baseline with an enriched logistic regression and the tree models; (2) SHAP (`TreeExplainer`) on a stratified Validation sample of 2,000 for XGBoost, plus a false-negative vs true-negative comparison at the retained cut-off, exported to `results/metrics.json`; (3) integer x ticks with `MaxNLocator(integer=True)`, updated PDF (5-6 pages) and slides (11-12, no overflow, 4-5 short bullets on the dense slides); (4) 3-4 `pytest` tests (no index overlap, p99 learned on Train only, no NaN), updated governance files, regenerated zip including `tests/`, clean commit and push without data, `.venv/` or zip.
- **Constraints imposed:** same leakage rules as before; the raw baseline must stay in every comparison; Test still scored once in code.
- **Outcome:** `CreditPreprocessor(enrich=...)`, `src/explain.py`, `tests/test_pipeline.py` (4 test functions, 5 cases) added. Measured: winsorising `RevolvingUtilization` alone lifts the logistic Validation AUC from 0.8207 to 0.8541, the three features add 0.0031, XGBoost is unchanged (0.8657 -> 0.8660). Two ablations (logistic with the cap only, XGBoost on original features) were added so the explanation is measured, not assumed. The profit gain over the raw baseline is split into calibration (+263), feature engineering (+60) and model (+24) per applicant. `AI_AUDIT.md` was updated (items 1, 3, 4, 5, 6).
