# Credit Risk Scoring & Probability of Default Calibration

ESILV A4 - LAB 5 (Group Solo). Estimates a calibrated probability of default on the Kaggle
*Give Me Some Credit* data, then picks the acceptance cut-off that maximises expected net profit
under a default-rate cap.

## 1. Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On macOS, LightGBM and XGBoost need the OpenMP library (`brew install libomp`).

## 2. Data

The dataset is not versioned. Download `cs-training.csv` from the Kaggle competition
[Give Me Some Credit](https://www.kaggle.com/c/GiveMeSomeCredit/data) and place it at:

```
data/cs-training.csv
```

Expected: 150,000 rows, 10 features + `SeriousDlqin2yrs`, default rate about 6.68%.
The code never generates synthetic data and stops with an error if the file is missing.

## 3. Run

```bash
python src/pipeline.py        # models, calibration, cut-off, single Test evaluation (about 10 s)
python src/eda.py             # EDA figures and results/eda_stats.json
python src/make_report.py     # report/Report_Group_Solo.pdf
python src/make_slides.py     # slides/Presentation_Group_Solo.pptx
python build_submission.py    # Group_Solo_DS_Project.zip for Moodle
python -m pytest -q           # leakage and sanity tests (needs data/cs-training.csv)
```

`src/pipeline.py` writes `results/metrics.json` and the figures in `report/figures/`.
The report and slides read only `results/metrics.json` and `results/eda_stats.json`.
Run `src/eda.py` and `src/pipeline.py` before `make_report.py` and `make_slides.py`.
The notebook `notebooks/credit_risk_pd_pipeline.ipynb` runs the whole analysis top to bottom.

## Layout

| Path | Content |
|---|---|
| `src/` | data preparation, EDA, pipeline, SHAP/error analysis, report and slide generators |
| `tests/` | pytest checks: no split overlap, Train-only p99, no NaN, feature formulas |
| `notebooks/` | executed analysis notebook |
| `results/` | `metrics.json`, `eda_stats.json` |
| `report/`, `slides/` | PDF report, figures, PowerPoint |
| `ai_governance/` | contributions, prompt log, AI audit |

## Notes
- Split 60/20/20 stratified, `random_state=42`, done before any learned transformation; Test is scored once.
- The profit figures rest on illustrative assumptions (loan 10,000, LGD 60%, margin 1,000, cap 2.5%), not on data.
