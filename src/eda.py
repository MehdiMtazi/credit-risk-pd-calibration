"""Block 1: EDA, anomaly audit and 60/20/20 split check. Writes figures + results/eda_stats.json.

Target-related plots use the TRAIN split only, so no insight is drawn from Val/Test.
Anomaly counts (age==0, codes 96/98) are descriptive counts on the raw file.
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.ticker import FuncFormatter, MaxNLocator

from data_prep import (FLAG_LATE_CODE, LATE_CODES, LATE_COLS, ROOT, TARGET,
                       clean_deterministic, load_raw, split_60_20_20)

FIG = ROOT / "report" / "figures"
RES = ROOT / "results"
FIG.mkdir(parents=True, exist_ok=True)
RES.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid", context="notebook")
DPI = 200


def save(name: str) -> None:
    plt.tight_layout()
    plt.savefig(FIG / name, dpi=DPI)
    plt.close()


def main() -> dict:
    raw = load_raw()
    stats: dict = {"n_rows": int(len(raw)), "n_features": int(raw.shape[1] - 1),
                   "default_rate": float(raw[TARGET].mean())}

    # ---- anomaly audit on the raw file (descriptive counts, nothing learned) ----
    stats["anomalies"] = {
        "age_equal_0": int((raw["age"] == 0).sum()),
        "late_code_96_98_by_col": {c: int(raw[c].isin(LATE_CODES).sum()) for c in LATE_COLS},
        "rows_with_any_late_code": int(raw[LATE_COLS].isin(LATE_CODES).any(axis=1).sum()),
        "debt_ratio_gt_1": int((raw["DebtRatio"] > 1).sum()),
        "debt_ratio_gt_100": int((raw["DebtRatio"] > 100).sum()),
        "revolving_util_gt_1": int((raw["RevolvingUtilizationOfUnsecuredLines"] > 1).sum()),
        "revolving_util_gt_1000": int((raw["RevolvingUtilizationOfUnsecuredLines"] > 1000).sum()),
        "revolving_util_max": float(raw["RevolvingUtilizationOfUnsecuredLines"].max()),
        "default_rate_late_code_rows": float(
            raw.loc[raw[LATE_COLS].isin(LATE_CODES).any(axis=1), TARGET].mean()),
    }
    inc_missing = raw["MonthlyIncome"].isna()
    stats["debt_ratio_vs_missing_income"] = {
        "n_income_missing": int(inc_missing.sum()),
        "share_debt_ratio_gt_1_when_income_missing": float((raw.loc[inc_missing, "DebtRatio"] > 1).mean()),
        "share_debt_ratio_gt_1_when_income_observed": float((raw.loc[~inc_missing, "DebtRatio"] > 1).mean()),
        "median_debt_ratio_when_income_missing": float(raw.loc[inc_missing, "DebtRatio"].median()),
        "median_debt_ratio_when_income_observed": float(raw.loc[~inc_missing, "DebtRatio"].median()),
    }
    stats["missing_rate_raw"] = {c: float(v) for c, v in raw.isna().mean().items() if v > 0}

    # ---- deterministic cleaning, then split BEFORE any learned transformation ----
    clean = clean_deterministic(raw)
    X_tr, X_val, X_te, y_tr, y_val, y_te = split_60_20_20(clean)
    stats["split"] = {
        name: {"n": int(len(y)), "default_rate": float(y.mean())}
        for name, y in [("train", y_tr), ("val", y_val), ("test", y_te)]
    }
    assert len(set(X_tr.index) & set(X_val.index)) == 0
    assert len(set(X_tr.index) & set(X_te.index)) == 0
    assert len(set(X_val.index) & set(X_te.index)) == 0
    stats["train_missing_rate_after_rules"] = {
        c: float(v) for c, v in X_tr.isna().mean().items() if v > 0}
    stats["train_debt_ratio_p99"] = float(X_tr["DebtRatio"].quantile(0.99))

    train = X_tr.assign(**{TARGET: y_tr})

    # 1) target balance per split
    fig, ax = plt.subplots(figsize=(6, 3.8))
    rates = pd.Series({k: v["default_rate"] * 100 for k, v in stats["split"].items()})
    ax.bar(rates.index, rates.values, color=["#4C72B0", "#55A868", "#C44E52"])
    for i, v in enumerate(rates.values):
        ax.text(i, v + 0.1, f"{v:.2f}%", ha="center")
    ax.set(ylabel="Default rate (%)", title="Stratified split keeps the default rate stable")
    save("eda_split_default_rate.png")

    # 2) missing values (after deterministic rules, on Train)
    miss = (X_tr.isna().mean() * 100).loc[lambda s: s > 0].sort_values()
    fig, ax = plt.subplots(figsize=(7, 3.5))
    miss.plot.barh(ax=ax, color="#8172B2")
    ax.set(xlabel="% missing (Train)", title="Missing values after deterministic rules")
    save("eda_missing_values.png")

    # 3) age distribution + default rate by age band
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    sns.histplot(train["age"].dropna(), bins=40, ax=axes[0], color="#4C72B0")
    axes[0].set(title="Age distribution (Train)", xlabel="age")
    bands = pd.cut(train["age"], [0, 25, 35, 45, 55, 65, 120])
    (train.groupby(bands, observed=True)[TARGET].mean() * 100).plot.bar(ax=axes[1], color="#C44E52")
    axes[1].set(title="Default rate by age band", ylabel="Default rate (%)", xlabel="")
    save("eda_age.png")

    # 4) DebtRatio (log) with the p99 cap used by the preprocessor
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.histplot(np.log10(train["DebtRatio"].clip(lower=1e-4)), bins=60, ax=ax, color="#55A868")
    ax.axvline(np.log10(stats["train_debt_ratio_p99"]), color="red", ls="--",
               label=f"Train p99 = {stats['train_debt_ratio_p99']:.0f}")
    ax.set(title="DebtRatio (log10) and cap", xlabel="log10(DebtRatio)")
    ax.legend()
    save("eda_debt_ratio.png")

    # 5) MonthlyIncome (log)
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.histplot(np.log10(train["MonthlyIncome"].dropna().clip(lower=1)), bins=60, ax=ax, color="#CCB974")
    ax.set(title="MonthlyIncome (log10, observed values)", xlabel="log10(MonthlyIncome)")
    save("eda_monthly_income.png")

    # 6) default rate vs late-payment counts (capped at 6 for readability)
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.8), sharey=True)
    titles = {"NumberOfTime30-59DaysPastDueNotWorse": "30-59 days past due",
              "NumberOfTimes90DaysLate": "90+ days late",
              "NumberOfTime60-89DaysPastDueNotWorse": "60-89 days past due"}
    for ax, col in zip(axes, LATE_COLS):
        grp = train[col].clip(upper=6).dropna().astype(int)
        rate = train.loc[grp.index, TARGET].groupby(grp).mean() * 100
        ax.bar(rate.index, rate.values, color="#C44E52")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))  # integer ticks only
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: "6+" if round(v) == 6 else str(int(round(v)))))
        ax.set(title=titles[col], xlabel="late-payment count (6+ = 6 or more)")
    axes[0].set_ylabel("Default rate (%)")
    save("eda_late_payments.png")

    # 7) 96/98 placeholder rows are not ordinary delinquencies
    fig, ax = plt.subplots(figsize=(5, 3.8))
    flag_rate = train.groupby(FLAG_LATE_CODE)[TARGET].mean() * 100
    flag_rate.index = ["no 96/98 code", "has 96/98 code"]
    flag_rate.plot.bar(ax=ax, color=["#4C72B0", "#C44E52"])
    ax.set(ylabel="Default rate (%)", title="Default rate of rows flagged with code 96/98")
    plt.xticks(rotation=0)
    save("eda_late_code_flag.png")

    # 8) correlation heatmap (Train, after rules, pairwise)
    fig, ax = plt.subplots(figsize=(9, 7))
    corr = train.corr(numeric_only=True)
    sns.heatmap(corr, cmap="coolwarm", center=0, annot=True, fmt=".2f", annot_kws={"size": 6}, ax=ax)
    ax.set_title("Correlation matrix (Train)")
    save("eda_correlation.png")

    with open(RES / "eda_stats.json", "w") as f:
        json.dump(stats, f, indent=2)
    return stats


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
