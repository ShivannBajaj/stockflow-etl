import json
from pathlib import Path

import pandas as pd
import pytest

from src.pipeline import extract, transform, load, run_pipeline


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample_prices.csv"
EXPECTED = ROOT / "expected"


@pytest.fixture
def raw_data():
    return extract(SAMPLE)


@pytest.fixture
def transformed_data(raw_data):
    return transform(raw_data)


def test_extract_known_input():
    data = extract(SAMPLE)

    assert len(data) == 10

    assert list(data.columns) == [
        "Date", "Symbol", "Adj Close", "Volume"
    ]

    assert data.iloc[0].to_dict() == {
        "Date": "2025-01-03",
        "Symbol": "DEMO_A",
        "Adj Close": "105",
        "Volume": "2000"
    }


def test_extract_missing_column(tmp_path):
    input_file = tmp_path / "invalid.csv"
    input_file.write_text(
        "Date,Symbol,Volume\n2025-01-02,DEMO_A,1000\n"
    )

    with pytest.raises(ValueError, match="Missing required columns"):
        extract(input_file)


def test_standardize_data_types(transformed_data):
    daily, _, _ = transformed_data

    assert pd.api.types.is_datetime64_any_dtype(daily["date"])
    assert pd.api.types.is_float_dtype(daily["adj_close"])
    assert pd.api.types.is_integer_dtype(daily["volume"])

    assert set(daily["symbol"]) == {"DEMO_A", "DEMO_B"}


def test_missing_and_invalid_records(transformed_data):
    daily, _, metrics = transformed_data

    assert metrics["records_rejected"] == 2
    assert daily["adj_close"].notna().all()
    assert (daily["adj_close"] > 0).all()
    assert (daily["volume"] >= 0).all()

    rejected_dates = ["2025-01-06", "2025-01-07"]

    stock_b = daily[daily["symbol"] == "DEMO_B"]

    assert not stock_b["date"].dt.strftime(
        "%Y-%m-%d"
    ).isin(rejected_dates).any()


def test_remove_duplicates(transformed_data):
    daily, _, metrics = transformed_data

    assert metrics["duplicates_removed"] == 1
    assert len(daily) == 7
    assert not daily.duplicated(
        subset=["symbol", "date"]
    ).any()


def test_conflicting_duplicates(raw_data):
    conflicting = raw_data.iloc[[0]].copy()
    conflicting["Adj Close"] = "999"

    data = pd.concat(
        [raw_data, conflicting], ignore_index=True
    )

    with pytest.raises(ValueError, match="Conflicting records"):
        transform(data)


def test_daily_price_changes(transformed_data):
    daily, _, _ = transformed_data

    stock_a = daily[daily["symbol"] == "DEMO_A"]
    changes = stock_a["daily_change_pct"].tolist()

    assert pd.isna(changes[0])
    assert changes[1:] == pytest.approx(
        [5.0, 5.0, 10.0, 10.0]
    )


def test_price_changes_by_stock(transformed_data):
    daily, _, _ = transformed_data

    stock_b = daily[daily["symbol"] == "DEMO_B"]
    changes = stock_b["daily_change_pct"].tolist()

    assert pd.isna(changes[0])
    assert changes[1] == pytest.approx(-5.0)


def test_monthly_summary(transformed_data):
    _, monthly, _ = transformed_data

    assert len(monthly) == 3

    january_a = monthly[
        (monthly["symbol"] == "DEMO_A")
        & (monthly["month"] == "2025-01")
    ].iloc[0]

    assert january_a["first_price"] == pytest.approx(100)
    assert january_a["last_price"] == pytest.approx(110.25)
    assert january_a["price_change_pct"] == pytest.approx(10.25)
    assert january_a["avg_volume"] == pytest.approx(2000)
    assert january_a["observations"] == 3


def test_load_output(transformed_data, tmp_path):
    daily, monthly, _ = transformed_data

    load(daily, monthly, tmp_path)

    daily_file = tmp_path / "cleaned_daily.csv"
    monthly_file = tmp_path / "monthly_summary.csv"

    assert daily_file.is_file()
    assert monthly_file.is_file()

    saved = pd.read_csv(daily_file)

    assert list(saved.columns) == [
        "date", "symbol", "adj_close",
        "volume", "daily_change_pct"
    ]

    assert len(saved) == 7
    assert saved.iloc[0]["adj_close"] == pytest.approx(100)
    assert saved.iloc[0]["symbol"] == "DEMO_A"


def test_complete_pipeline(tmp_path):
    run_pipeline(SAMPLE, tmp_path)

    for filename in [
        "cleaned_daily.csv",
        "monthly_summary.csv"
    ]:
        actual = (tmp_path / filename).read_text()
        expected = (EXPECTED / filename).read_text()

        assert actual == expected


def test_execution_metrics(tmp_path):
    metrics = run_pipeline(SAMPLE, tmp_path)

    assert metrics["records_read"] == 10
    assert metrics["records_rejected"] == 2
    assert metrics["duplicates_removed"] == 1
    assert metrics["daily_records_written"] == 7
    assert metrics["monthly_records_written"] == 3
    assert metrics["elapsed_seconds"] >= 0

    assert metrics["records_read"] == (
        metrics["records_rejected"]
        + metrics["duplicates_removed"]
        + metrics["daily_records_written"]
    )

    saved = json.loads(
        (tmp_path / "run_metrics.json").read_text()
    )

    assert saved == metrics