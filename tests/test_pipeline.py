import json
from pathlib import Path

import pandas as pd

from src.pipeline import extract, transform, load, run_pipeline


SAMPLE = Path("data/sample_prices.csv")
EXPECTED = Path("expected")


def test_extract():
    data = extract(SAMPLE)

    assert len(data) == 10
    assert list(data.columns) == [
        "Date", "Symbol", "Adj Close", "Volume"
    ]
    assert data.iloc[0]["Symbol"] == "DEMO_A"


def test_invalid_records():
    daily, monthly, metrics = transform(extract(SAMPLE))

    assert metrics["records_rejected"] == 2
    assert daily["adj_close"].notna().all()
    assert (daily["adj_close"] > 0).all()
    assert (daily["volume"] >= 0).all()

    stock_b = daily[daily["symbol"] == "DEMO_B"]
    assert len(stock_b) == 2


def test_duplicates():
    daily, monthly, metrics = transform(extract(SAMPLE))

    assert metrics["duplicates_removed"] == 1
    assert len(daily) == 7
    assert not daily.duplicated(["symbol", "date"]).any()


def test_daily_changes():
    daily, monthly, metrics = transform(extract(SAMPLE))

    stock_a = daily[daily["symbol"] == "DEMO_A"]
    stock_b = daily[daily["symbol"] == "DEMO_B"]

    changes_a = stock_a["daily_change_pct"].round(2).tolist()
    changes_b = stock_b["daily_change_pct"].round(2).tolist()

    assert pd.isna(changes_a[0])
    assert pd.isna(changes_b[0])

    assert changes_a[1:] == [5.0, 5.0, 10.0, 10.0]
    assert changes_b[1:] == [-5.0]


def test_monthly_summary():
    daily, monthly, metrics = transform(extract(SAMPLE))

    assert len(monthly) == 3

    january = monthly[
        (monthly["symbol"] == "DEMO_A")
        & (monthly["month"] == "2025-01")
    ].iloc[0]

    assert january["first_price"] == 100
    assert january["last_price"] == 110.25
    assert round(january["price_change_pct"], 2) == 10.25
    assert january["avg_volume"] == 2000
    assert january["observations"] == 3


def test_load(tmp_path):
    daily, monthly, metrics = transform(extract(SAMPLE))

    load(daily, monthly, tmp_path)

    assert (tmp_path / "cleaned_daily.csv").exists()
    assert (tmp_path / "monthly_summary.csv").exists()

    saved = pd.read_csv(tmp_path / "cleaned_daily.csv")

    assert len(saved) == 7
    assert saved.iloc[0]["symbol"] == "DEMO_A"
    assert saved.iloc[0]["adj_close"] == 100

    assert list(saved.columns) == [
        "date", "symbol", "adj_close",
        "volume", "daily_change_pct"
    ]


def test_complete_pipeline(tmp_path):
    run_pipeline(SAMPLE, tmp_path)

    for filename in ["cleaned_daily.csv", "monthly_summary.csv"]:
        actual = (tmp_path / filename).read_text()
        expected = (EXPECTED / filename).read_text()

        assert actual == expected


def test_metrics(tmp_path):
    metrics = run_pipeline(SAMPLE, tmp_path)

    assert metrics["records_read"] == 10
    assert metrics["records_rejected"] == 2
    assert metrics["duplicates_removed"] == 1
    assert metrics["daily_records_written"] == 7
    assert metrics["monthly_records_written"] == 3
    assert metrics["elapsed_seconds"] >= 0

    with open(tmp_path / "run_metrics.json") as file:
        saved = json.load(file)

    assert saved == metrics