"""Data loading, deterministic cleaning, stratified split and leakage-safe preprocessing.

Leakage policy
--------------
* Row-wise deterministic rules (age == 0 -> NaN, codes 96/98 -> NaN + flag) use no
  statistic learned from the data, so they are safe to apply BEFORE the split.
* Everything that LEARNS a statistic (medians, 99th percentile cap, scaling) lives in
  `CreditPreprocessor` / a sklearn Pipeline and is fitted on the TRAIN split only.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.model_selection import train_test_split

RANDOM_STATE = 42
TARGET = "SeriousDlqin2yrs"
ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "cs-training.csv"

# Late-payment counters in which 96 / 98 are placeholder codes, not real counts.
LATE_COLS = [
    "NumberOfTime30-59DaysPastDueNotWorse",
    "NumberOfTimes90DaysLate",
    "NumberOfTime60-89DaysPastDueNotWorse",
]
LATE_CODES = (96, 98)
FLAG_LATE_CODE = "LateCodeFlag"
MISSING_FLAG_COLS = ["MonthlyIncome", "NumberOfDependents"]
CAP_COL = "DebtRatio"
CAP_QUANTILE = 0.99


def load_raw(path: Path = DATA_PATH) -> pd.DataFrame:
    """Load the Kaggle CSV. index_col=0 drops the 'Unnamed: 0' row-id column."""
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found. Place the Kaggle 'Give Me Some Credit' file at: {path}"
        )
    return pd.read_csv(path, index_col=0)


def clean_deterministic(df: pd.DataFrame) -> pd.DataFrame:
    """Row-wise rules with no learned statistic (leakage-free before the split)."""
    out = df.copy()
    out.loc[out["age"] == 0, "age"] = np.nan
    flag = np.zeros(len(out), dtype=int)
    for col in LATE_COLS:
        is_code = out[col].isin(LATE_CODES)
        flag |= is_code.to_numpy().astype(int)
        out.loc[is_code, col] = np.nan
    out[FLAG_LATE_CODE] = flag
    return out


def split_60_20_20(df: pd.DataFrame):
    """Stratified 60/20/20 split -> (X_train, X_val, X_test, y_train, y_val, y_test)."""
    X, y = df.drop(columns=TARGET), df[TARGET]
    X_tr, X_tmp, y_tr, y_tmp = train_test_split(
        X, y, test_size=0.40, stratify=y, random_state=RANDOM_STATE
    )
    X_val, X_te, y_val, y_te = train_test_split(
        X_tmp, y_tmp, test_size=0.50, stratify=y_tmp, random_state=RANDOM_STATE
    )
    return X_tr, X_val, X_te, y_tr, y_val, y_te


class CreditPreprocessor(BaseEstimator, TransformerMixin):
    """Learned preprocessing, fitted on TRAIN only:
    median imputation, missing-value indicators, DebtRatio capping at the train p99.
    Scaling is a separate StandardScaler step in the Pipeline (needed by LogReg only).
    """

    def fit(self, X: pd.DataFrame, y=None):
        self.columns_ = list(X.columns)
        self.medians_ = X.median(numeric_only=True)
        self.debt_cap_ = float(X[CAP_COL].quantile(CAP_QUANTILE))
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        out = X.copy()
        for col in MISSING_FLAG_COLS:  # age==0 is too rare for an indicator
            out[f"{col}_missing"] = out[col].isna().astype(int)
        out[CAP_COL] = out[CAP_COL].clip(upper=self.debt_cap_)
        out = out.fillna(self.medians_)
        return out

    def get_feature_names_out(self, input_features=None):
        return np.array(self.columns_ + [f"{c}_missing" for c in MISSING_FLAG_COLS])
