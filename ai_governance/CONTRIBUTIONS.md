# Contributions

**Project:** Credit Risk Scoring & Probability of Default Calibration (ESILV A4 - LAB 5)
**Group:** Solo - the project was carried out individually by **Mehdi Tazi**.

All four modules of the pipeline are attributed to Mehdi Tazi. An AI coding assistant (Claude Code) was used to
draft and run code under constraints written by the author; the prompts are logged in `PROMPT_LOG.md` and the
problems found along the way are documented in `AI_AUDIT.md`.

| # | Module | Scope | Main files | Owner |
|---|--------|-------|------------|-------|
| 1 | Data & EDA | Loading with `index_col=0`, anomaly audit (`age == 0`, codes 96/98, `DebtRatio`, missing values), stratified 60/20/20 split, EDA figures | `src/data_prep.py`, `src/eda.py`, `results/eda_stats.json` | Mehdi Tazi |
| 2 | Preprocessing & Baseline | Row-wise rules, leakage-free `CreditPreprocessor` fitted on Train only, L2 logistic-regression baseline, 5-fold stratified CV | `src/data_prep.py` (`CreditPreprocessor`, raw and enriched), `src/pipeline.py` (baseline, `cv_baseline`), `tests/test_pipeline.py` | Mehdi Tazi |
| 3 | Advanced Models & Calibration | Random Forest, LightGBM, XGBoost with class weighting; Platt vs isotonic calibration with `FrozenEstimator`; out-of-fold comparison on Validation; model selection, SHAP interpretability, false-negative analysis | `src/pipeline.py` (`make_models`, `calibrate_oof`, selection), `src/explain.py` (SHAP, error analysis) | Mehdi Tazi |
| 4 | Business Decision & Reporting | Profit-optimal cut-off under a default-rate cap, sensitivity analysis, single Test evaluation, notebook, PDF report, slides, governance files, Moodle packaging | `src/pipeline.py` (`optimize_cutoff`, `evaluate_test_once`), `notebooks/`, `src/make_report.py`, `src/make_slides.py`, `ai_governance/`, `build_submission.py` | Mehdi Tazi |

## Responsibilities that stay with the author
- Choice of the economic assumptions (loan 10,000, LGD 60%, margin 1,000, default-rate cap 2.5%): validated by the author, illustrative only.
- Acceptance of every figure and table in the report and slides, which are generated from `results/metrics.json` and `results/eda_stats.json`.
- Oral defence of the leakage controls, the calibration method and the cut-off optimisation.
