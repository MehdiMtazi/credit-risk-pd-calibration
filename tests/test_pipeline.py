"""Fast leakage and sanity tests for the data pipeline.  Run:  python -m pytest -q

The first three tests use the real dataset (data/cs-training.csv) and are skipped if it is absent;
the fourth uses a tiny hand-made frame to check the engineered-feature formulas.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data_prep import (CAP_COL, LATE_COLS, RU_COL, CreditPreprocessor, clean_deterministic,  # noqa: E402
                       load_raw, split_60_20_20)


@pytest.fixture(scope="module")
def data():
    try:
        raw = load_raw()
    except FileNotFoundError:
        pytest.skip("data/cs-training.csv not found")
    clean = clean_deterministic(raw)
    X_tr, X_val, X_te, y_tr, y_val, y_te = split_60_20_20(clean)
    return {"clean": clean, "X": (X_tr, X_val, X_te), "y": (y_tr, y_val, y_te)}


def test_splits_do_not_overlap_and_are_stratified(data):
    X_tr, X_val, X_te = data["X"]
    y_tr, y_val, y_te = data["y"]
    assert not set(X_tr.index) & set(X_val.index)
    assert not set(X_tr.index) & set(X_te.index)
    assert not set(X_val.index) & set(X_te.index)
    assert len(X_tr) + len(X_val) + len(X_te) == len(data["clean"])
    assert (len(X_tr), len(X_val), len(X_te)) == (90_000, 30_000, 30_000)
    overall = data["clean"]["SeriousDlqin2yrs"].mean()
    for y in (y_tr, y_val, y_te):
        assert abs(y.mean() - overall) < 5e-4  # stratified: same default rate in every split


def test_p99_caps_are_learned_on_train_only(data):
    X_tr, X_val, X_te = data["X"]
    prep = CreditPreprocessor(enrich=True).fit(X_tr)
    assert prep.debt_cap_ == X_tr[CAP_COL].quantile(0.99)
    assert prep.ru_cap_ == X_tr[RU_COL].quantile(0.99)
    full = pd.concat(data["X"])  # what a leaky implementation would have used
    assert prep.debt_cap_ != full[CAP_COL].quantile(0.99)
    assert prep.ru_cap_ != full[RU_COL].quantile(0.99)
    caps = (prep.debt_cap_, prep.ru_cap_, prep.medians_.copy())
    out_val, out_te = prep.transform(X_val), prep.transform(X_te)
    assert (prep.debt_cap_, prep.ru_cap_) == caps[:2]        # transform() never re-learns
    pd.testing.assert_series_equal(prep.medians_, caps[2])
    assert out_val[RU_COL].max() <= prep.ru_cap_ and out_te[CAP_COL].max() <= prep.debt_cap_


@pytest.mark.parametrize("enrich", [False, True])
def test_no_nan_or_inf_after_preprocessing(data, enrich):
    X_tr, X_val, X_te = data["X"]
    prep = CreditPreprocessor(enrich=enrich).fit(X_tr)
    for X in (X_tr, X_val, X_te):
        out = prep.transform(X)
        assert not out.isna().any().any()
        assert np.isfinite(out.to_numpy(dtype=float)).all()
        assert list(out.columns) == list(prep.get_feature_names_out())
    if enrich:
        assert {"TotalPastDue", "SeriousLateRatio", "IncomePerDependent"} <= set(prep.transform(X_val).columns)


def test_engineered_feature_formulas_on_a_small_frame():
    l30, l90, l60 = LATE_COLS[0], LATE_COLS[1], LATE_COLS[2]
    X = pd.DataFrame({
        RU_COL: [0.5, 0.1, 0.2, 9.0], CAP_COL: [0.3, 0.2, 0.4, 0.5], "age": [40, 50, 30, 60],
        l30: [1, 0, 0, 2], l60: [1, 0, 0, 1], l90: [2, 0, 0, 0], "LateCodeFlag": [0, 0, 0, 0],
        "MonthlyIncome": [3000.0, 4000.0, np.nan, 6000.0], "NumberOfDependents": [2.0, 0.0, np.nan, 1.0],
        "NumberOfOpenCreditLinesAndLoans": [3, 4, 5, 6], "NumberRealEstateLoansOrLines": [0, 1, 0, 1]})
    prep = CreditPreprocessor(enrich=True).fit(X)
    out = prep.transform(X)
    assert out["TotalPastDue"].tolist() == [4, 0, 0, 3]
    assert out["SeriousLateRatio"].tolist() == [0.5, 0.0, 0.0, 0.0]          # 0 when there is no late payment
    assert out["IncomePerDependent"].iloc[0] == 1000.0                        # 3000 / (1 + 2)
    med_inc, med_dep = X["MonthlyIncome"].median(), X["NumberOfDependents"].median()
    assert out["IncomePerDependent"].iloc[2] == pytest.approx(med_inc / (1 + med_dep))  # computed after imputation
    assert out[RU_COL].max() <= prep.ru_cap_ < 9.0                            # the outlier is winsorised
