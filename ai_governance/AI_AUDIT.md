# AI Audit

Errors, limitations and methodological risks detected while an AI coding assistant (Claude Code) helped build this
project, and what was done about each. The audit does **not** claim the work is error-free: six items are documented in
detail, followed by smaller observations.

| # | Item | Type | Status |
|---|------|------|--------|
| 1 | Truncated chart title | AI coding error | Fixed (one cosmetic leftover) |
| 2 | `libomp` workaround for LightGBM / XGBoost | Environment limitation | Worked around, not portable |
| 3 | Repeated visibility of Test metrics | Methodological risk | Mitigated, not removable |
| 4 | Model gain vs calibration gain | Interpretation risk | Corrected in the analysis |
| 5 | Score ties created by isotonic calibration | Methodological trade-off | Disclosed |
| 6 | Baseline sensitivity to extreme `RevolvingUtilization` | Methodological limitation | Disclosed, not fixed |

---

## 1. Truncated chart title (AI coding error)
- **What happened:** in the late-payment figure, the middle panel was titled "s90DaysLate". The code built titles with `col.replace("NumberOfTime", "").replace("NumberOfTimes", "")`; the first replacement already changed `NumberOfTimes90DaysLate` into `s90DaysLate`, so the second one never matched.
- **How it was found:** by opening the generated PNG, not by any error message - the script ran without problems.
- **Fix:** explicit title dictionary ("30-59 days past due", "90+ days late", "60-89 days past due").
- **Residual issue:** the x tick labels still show `0.0, 1.0, ...` instead of integers because the grouped index becomes float after dropping NaN. Cosmetic only; not fixed.
- **Lesson:** generated figures must be looked at, not only produced.

## 2. `libomp` workaround for LightGBM and XGBoost (environment limitation)
- **What happened:** `import lightgbm` and `import xgboost` failed on macOS with `Library not loaded: @rpath/libomp.dylib`; Homebrew is not installed, so `brew install libomp` was not possible.
- **Workaround:** copy the `libomp.dylib` shipped inside the scikit-learn wheel into `lightgbm/lib/` and `xgboost/lib/`, add an `@loader_path` rpath with `install_name_tool`, and re-sign the libraries ad hoc with `codesign`. Both libraries then fit correctly (smoke test) and the full pipeline runs.
- **Risk:** the patch lives only in the local, git-ignored `.venv`. `requirements.txt` pins versions but cannot encode it. On another Mac, `pip install -r requirements.txt` may fail to load LightGBM/XGBoost until `libomp` is installed (for example `brew install libomp`). Results are not affected, only portability.

## 3. Repeated visibility of Test metrics (methodological risk)
- **What happened:** the rule was "Test is evaluated once". The code respects it - Test is only touched inside `evaluate_test_once`, with a model and cut-offs fixed beforehand - but the pipeline was **run four times from the command line plus once through the notebook**. Test metrics were displayed in three of the command-line runs (runs 2, 3 and 4); run 1 only printed Train/Validation lines.
- **Decisions taken after seeing those outputs:**
  1. The default-rate cap was lowered from 5% to 2.5%, because Validation showed it never bound (the profit optimum already gives about 3% defaults). Test results were printed in the same view.
  2. A "LogReg L2 + isotonic" benchmark was added to the Test comparison, to get a fair comparison with the calibrated XGBoost.
- **What did not happen:** no model, hyper-parameter, calibration method or cut-off was chosen using Test. All cut-offs come from Validation; the random seeds are fixed, so repeated runs give identical numbers.
- **Residual risk:** Test is no longer a pristine hold-out. The honest reading is "Test numbers are indicative, with a mild optimism risk on the two decisions above". A rigorous claim would need fresh or out-of-time data.

## 4. Model gain vs calibration gain (interpretation risk)
- **What happened:** the first business comparison put the calibrated XGBoost (682 profit per applicant on Test) against the raw logistic regression (341), which suggests that the complex model doubles profit.
- **How it was found:** the raw logistic cut-off accepted only 38.2% of applicants because its low-PD probabilities are overstated. Adding a calibrated logistic regression (604) separated the two effects.
- **Corrected reading:** of the 341 gain over the raw baseline, 263 come from calibrating the logistic regression and only 78 from switching to XGBoost. The report and slides state this split explicitly.
- **Residual risk:** the 78 figure depends on the illustrative economics and on a single split.

## 5. Score ties created by isotonic calibration (methodological trade-off)
- **What happened:** isotonic regression gives the lowest Brier score for every model, so it was selected by the rule fixed in advance. But it outputs a step function, which creates tied scores.
- **Measured cost on Test (XGBoost):** PR-AUC 0.4041 -> 0.3843, ROC-AUC 0.8661 -> 0.8649, KS 0.5744 -> 0.5705. On Validation (out-of-fold) Platt scaling keeps AUC and PR-AUC slightly higher than isotonic for the logistic regression.
- **Decision:** keep isotonic because the profit rule depends on the PD level (Brier 0.1399 -> 0.0490, ECE 0.2478 -> 0.0060 on Test), and disclose the ranking cost. If ranking were the only goal, Platt or the raw score would be preferable.
- **Residual risk:** isotonic is fitted on 30,000 Validation rows with about 2,005 defaults and can overfit in sparse high-PD regions.

## 6. Baseline sensitivity to extreme `RevolvingUtilization` (methodological limitation)
- **What happened:** `RevolvingUtilization` ranges up to 50,708; 3,321 rows exceed 1 and 172 exceed 1,000, while the 99th percentile is only about 1.09. After standardisation these outliers have very large leverage in a linear model. The variable was not winsorised, because the specification only required capping `DebtRatio`.
- **Effect:** the logistic baseline (Validation AUC 0.8207) is probably handicapped compared with tree models, which are insensitive to monotone scale. Part of the tree-model advantage may therefore come from this preprocessing choice rather than from the model class. This was not quantified: no winsorised baseline was run.
- **Decision:** disclosed in the report; the baseline was left as specified.

---

## Additional observations
- **Spurious numpy warnings.** `RuntimeWarning: divide by zero / overflow / invalid value in matmul` appeared during Platt scaling (numpy 2.0.x with Apple Accelerate). Checked that `matmul`, `einsum` and a long-double sum return the same value, then filtered exactly those messages in `src/pipeline.py`. Residual risk: the filter would also hide a real overflow of the same type.
- **Illustrative economics.** The dataset has no loan amount or margin. Loan 10,000, LGD 60%, margin 1,000 and the 2.5% cap are assumptions validated by the author; every profit figure scales with them.
- **`DebtRatio` explanation is an inference.** 93.9% of missing-income applicants have `DebtRatio > 1` (median 1,159) versus 6.0% (median 0.30) when income is observed. This suggests that the variable is not a true ratio when income is unknown, but the dataset does not document it.
- **Claims measured late.** Two statements first made from memory (maximum of `RevolvingUtilization`, link between missing income and `DebtRatio`) were verified on the data and added to `results/eda_stats.json` before being used in the report.
- **No fairness or drift analysis.** Age is a feature (may be restricted in some jurisdictions) and the dataset is a single static snapshot without dates.
