# AI Audit

Errors, limitations and methodological risks detected while an AI coding assistant (Claude Code) helped build this
project, and what was done about each. The audit does **not** claim the work is error-free: six items are documented in
detail, followed by smaller observations. It was updated after the feature-engineering revision (Entry 9 of `PROMPT_LOG.md`).

| # | Item | Type | Status |
|---|------|------|--------|
| 1 | Truncated chart title and decimal x ticks | AI coding error | Fixed |
| 2 | `libomp` workaround for LightGBM / XGBoost | Environment limitation | Worked around, not portable |
| 3 | Repeated visibility of Test metrics | Methodological risk | Mitigated, not removable |
| 4 | Model gain vs calibration gain vs feature-engineering gain | Interpretation risk | Corrected in the analysis |
| 5 | Score ties created by isotonic calibration | Methodological trade-off | Disclosed |
| 6 | Baseline handicapped by un-winsorised `RevolvingUtilization` | Methodological flaw | Measured and corrected in the enriched models |

---

## 1. Truncated chart title and decimal x ticks (AI coding error)
- **What happened:** in the late-payment figure, the middle panel was titled "s90DaysLate". The code built titles with `col.replace("NumberOfTime", "").replace("NumberOfTimes", "")`; the first replacement already changed `NumberOfTimes90DaysLate` into `s90DaysLate`, so the second one never matched. In the same figure the x ticks read `0.0, 1.0, ...` instead of integers, because grouping on a column that contains NaN turns the index into floats.
- **How it was found:** by opening the generated PNG, not by any error message - the script ran without problems. The tick problem was first reported as a cosmetic leftover, then fixed on request.
- **Fix:** explicit title dictionary; the bars are now drawn on a numeric axis with `MaxNLocator(integer=True)` and a formatter that labels the last bin "6+" (counts are clipped at 6). Checked on the regenerated figure.
- **Lesson:** generated figures must be looked at, not only produced. A first attempt to combine `MaxNLocator` with pandas' categorical bar axis would have mislabelled the ticks (fixed locator vs formatter), which is why the plot was switched to `ax.bar`.

## 2. `libomp` workaround for LightGBM and XGBoost (environment limitation)
- **What happened:** `import lightgbm` and `import xgboost` failed on macOS with `Library not loaded: @rpath/libomp.dylib`; Homebrew is not installed, so `brew install libomp` was not possible.
- **Workaround:** copy the `libomp.dylib` shipped inside the scikit-learn wheel into `lightgbm/lib/` and `xgboost/lib/`, add an `@loader_path` rpath with `install_name_tool`, and re-sign the libraries ad hoc with `codesign`. Both libraries then fit correctly (smoke test) and the full pipeline runs.
- **Risk:** the patch lives only in the local, git-ignored `.venv`. `requirements.txt` pins versions but cannot encode it. On another Mac, `pip install -r requirements.txt` may fail to load LightGBM/XGBoost until `libomp` is installed (for example `brew install libomp`). Results are not affected, only portability.

## 3. Repeated visibility of Test metrics (methodological risk)
- **What happened:** the rule was "Test is evaluated once". The code respects it - Test is only touched inside `evaluate_test_once`, with models and cut-offs fixed beforehand - but the full pipeline was **executed nine times**: six command-line runs (four in the first revision, two in the feature-engineering revision) plus three notebook executions. Test metrics were displayed to the assistant in four of the six command-line runs (runs 2, 3, 4 and 6); runs 1 and 5 only printed Train/Validation lines.
- **Decisions taken after seeing Test numbers:**
  1. The default-rate cap was lowered from 5% to 2.5%, because Validation showed it never bound (the profit optimum already gives about 3% defaults). Test results were printed in the same view.
  2. A "LogReg L2 + isotonic" benchmark was added to the Test comparison, to get a fair comparison with the calibrated XGBoost.
  3. The feature-engineering revision (winsorised `RevolvingUtilization`, three business features, enriched logistic regression as an extra Test benchmark) was requested after the first Test results had been seen.
- **What did not happen:** no model, hyper-parameter, calibration method or cut-off was chosen using Test. All cut-offs come from Validation; the random seeds are fixed, so repeated runs give identical numbers.
- **Residual risk:** Test is no longer a pristine hold-out. The honest reading is "Test numbers are indicative, with a mild optimism risk on the three decisions above". A rigorous claim would need fresh or out-of-time data.

## 4. Model gain vs calibration gain vs feature-engineering gain (interpretation risk)
- **What happened:** the first business comparison put the calibrated XGBoost against the raw logistic regression, which suggests that the complex model doubles profit.
- **How it was found:** the raw logistic cut-off accepted only 38.2% of applicants because its low-PD probabilities are overstated. Adding a calibrated logistic regression, then an enriched one, separated the effects.
- **Corrected reading (profit per applicant, Test):** raw baseline 341 -> calibrated 604 (**+263 calibration**) -> enriched and calibrated 664 (**+60 feature engineering**) -> XGBoost calibrated 688 (**+24 model**). Total +347. The report, slides and notebook state this split explicitly.
- **Residual risk:** the split depends on the illustrative economics, on one split of the data, and on the order of the steps (effects are not additive in general).

## 5. Score ties created by isotonic calibration (methodological trade-off)
- **What happened:** isotonic regression gives the lowest Brier score for every model, so it was selected by the rule fixed in advance. But it outputs a step function, which creates tied scores.
- **Measured cost on Test (XGBoost):** PR-AUC 0.4057 -> 0.3947, ROC-AUC 0.8670 -> 0.8665, KS 0.5813 -> 0.5798. On Validation (out-of-fold) Platt scaling keeps AUC and PR-AUC slightly higher than isotonic for every model (checked by an assertion in the report script).
- **Decision:** keep isotonic because the profit rule depends on the PD level (Brier 0.1396 -> 0.0489, ECE 0.2458 -> 0.0047 on Test), and disclose the ranking cost. If ranking were the only goal, Platt or the raw score would be preferable.
- **Residual risk:** isotonic is fitted on 30,000 Validation rows with about 2,005 defaults and can overfit in sparse high-PD regions.

## 6. Baseline handicapped by un-winsorised `RevolvingUtilization` (methodological flaw, now measured)
- **What happened:** `RevolvingUtilization` ranges up to 50,708; 3,321 rows exceed 1 and 172 exceed 1,000, while the 99th percentile is only about 1.09. The initial baseline did not winsorise it (the specification only required capping `DebtRatio`), so after standardisation a few outliers had very large leverage in the linear model.
- **Measured effect (Validation AUC, same split):** raw baseline 0.8207 -> winsorising `RevolvingUtilization` alone 0.8541 (**+0.0334**) -> plus the three engineered features 0.8572 (only **+0.0031** more). On Test the raw baseline scores 0.8168 and the enriched logistic regression 0.8564. XGBoost is insensitive (0.8657 -> 0.8660).
- **Consequence:** the AUC gap between the best tree model and the logistic regression shrinks from 0.045 to 0.009. Most of the apparent "tree-model advantage" in the first revision came from a preprocessing weakness of the baseline, not from the model class. The original baseline is kept in all tables as the "raw baseline" so the comparison stays visible.
- **Correction:** `CreditPreprocessor(enrich=True)` winsorises at the Train p99 (learned in `fit`, checked by `tests/test_pipeline.py`).
- **Residual risk:** the p99 level was not tuned; `IncomePerDependent` is not capped and `MonthlyIncome` is itself heavy-tailed.

---

## Additional observations
- **Spurious numpy warnings.** `RuntimeWarning: divide by zero / overflow / invalid value in matmul` appeared during Platt scaling (numpy 2.0.x with Apple Accelerate). Checked that `matmul`, `einsum` and a long-double sum return the same value, then filtered exactly those messages in `src/pipeline.py`. Residual risk: the filter would also hide a real overflow of the same type.
- **Illustrative economics.** The dataset has no loan amount or margin. Loan 10,000, LGD 60%, margin 1,000 and the 2.5% cap are assumptions validated by the author; every profit figure scales with them.
- **The cap applies to expected PD, not to realised defaults.** The accepted portfolio has a mean calibrated PD of at most 2.5% on Validation; its realised default rate is 2.59% on Validation and 2.69% on Test. The earlier report sentence "under the cap" was corrected to say so.
- **`DebtRatio` explanation is an inference.** 93.9% of missing-income applicants have `DebtRatio > 1` (median 1,159) versus 6.0% (median 0.30) when income is observed. This suggests that the variable is not a true ratio when income is unknown, but the dataset does not document it.
- **SHAP caveats.** Values are computed on a stratified Validation sample of 2,000 applicants (134 defaults) and explain the raw class-weighted XGBoost in log-odds, not the calibrated PD. `TotalPastDue` and the three late-payment counters are strongly related, so attribution is shared among them.
- **Error analysis is descriptive.** The false-negative vs true-negative comparison (652 vs 24,548 accepted applicants on Validation) shows associations (higher utilisation and past-due history, younger age), not causes.
- **Claims measured late.** Two statements first made from memory (maximum of `RevolvingUtilization`, link between missing income and `DebtRatio`) were verified on the data and added to `results/eda_stats.json` before being used in the report.
- **No fairness or drift analysis.** Age is a feature (may be restricted in some jurisdictions) and the dataset is a single static snapshot without dates.
