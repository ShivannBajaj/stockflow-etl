import argparse
import json
import time
from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = ["Date", "Symbol", "Adj Close", "Volume"]


def extract(input_path):
    """Read the CSV and check for required columns."""
    data = pd.read_csv(
        input_path, dtype="string", keep_default_na=False
    )

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in data.columns
    ]

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    return data[REQUIRED_COLUMNS].copy()


def transform(data):
    """Clean daily observations and create monthly summaries."""
    records_read = len(data)

    daily = data.rename(columns={
        "Date": "date",
        "Symbol": "symbol",
        "Adj Close": "adj_close",
        "Volume": "volume"
    }).copy()

    # Standardize dates, symbols and numeric values.
    dates = daily["date"].str.strip()

    daily["date"] = pd.to_datetime(
        dates.where(
            dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}")
        ),
        format="%Y-%m-%d",
        errors="coerce"
    )

    daily["symbol"] = daily["symbol"].str.strip().str.upper()

    for col in ["adj_close", "volume"]:
        daily[col] = pd.to_numeric(
            daily[col], errors="coerce"
        ).astype("float64")

    # Reject invalid or incomplete observations.
    valid = (
        daily["date"].notna()
        & daily["symbol"].notna()
        & daily["symbol"].ne("")
        & daily["adj_close"].gt(0)
        & daily["adj_close"].lt(float("inf"))
        & daily["volume"].between(0, 2**53 - 1)
        & daily["volume"].mod(1).eq(0)
    )

    daily = daily.loc[valid].copy()
    records_rejected = records_read - len(daily)

    daily["volume"] = daily["volume"].astype("int64")

    # Remove identical observations.
    before_duplicates = len(daily)
    daily = daily.drop_duplicates()
    duplicates_removed = before_duplicates - len(daily)

    if daily.duplicated(subset=["symbol", "date"]).any():
        raise ValueError(
            "Conflicting records for the same symbol and date"
        )

    if daily.empty:
        raise ValueError(
            "No valid observations remain after cleaning"
        )

    daily = daily.sort_values(
        ["symbol", "date"]
    ).reset_index(drop=True)

    # Calculate price changes separately for each stock.
    daily["daily_change_pct"] = (
        daily.groupby("symbol")["adj_close"]
        .pct_change(fill_method=None) * 100
    )

    # Group observations by stock and calendar month.
    monthly = (
        daily.assign(
            month=daily["date"].dt.strftime("%Y-%m")
        )
        .groupby(["symbol", "month"], as_index=False)
        .agg(
            first_price=("adj_close", "first"),
            last_price=("adj_close", "last"),
            avg_volume=("volume", "mean"),
            observations=("adj_close", "size")
        )
    )

    monthly["price_change_pct"] = (
        monthly["last_price"] / monthly["first_price"] - 1
    ) * 100

    monthly = monthly[[
        "symbol", "month", "first_price", "last_price",
        "price_change_pct", "avg_volume", "observations"
    ]]

    metrics = {
        "records_read": records_read,
        "records_rejected": records_rejected,
        "duplicates_removed": duplicates_removed,
        "daily_records_written": len(daily),
        "monthly_records_written": len(monthly)
    }

    return daily, monthly, metrics


def load(daily, monthly, output_dir):
    """Save the processed data as CSV files."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    daily_output = daily.copy()
    monthly_output = monthly.copy()

    daily_output["date"] = (
        daily_output["date"].dt.strftime("%Y-%m-%d")
    )

    daily_output["adj_close"] = daily_output["adj_close"].map(
        lambda value: f"{value:.4f}"
    )

    daily_output["daily_change_pct"] = (
        daily_output["daily_change_pct"].map(
            lambda value: "" if pd.isna(value) else f"{value:.2f}"
        )
    )

    for col in ["first_price", "last_price"]:
        monthly_output[col] = monthly_output[col].map(
            lambda value: f"{value:.4f}"
        )

    for col in ["price_change_pct", "avg_volume"]:
        monthly_output[col] = monthly_output[col].map(
            lambda value: f"{value:.2f}"
        )

    daily_output.to_csv(
        output_dir / "cleaned_daily.csv",
        index=False
    )

    monthly_output.to_csv(
        output_dir / "monthly_summary.csv",
        index=False
    )


def run_pipeline(input_path, output_dir):
    """Run the pipeline and record execution metrics."""
    start = time.perf_counter()

    data = extract(input_path)
    daily, monthly, metrics = transform(data)
    load(daily, monthly, output_dir)

    metrics["elapsed_seconds"] = round(
        time.perf_counter() - start, 6
    )

    metrics_path = Path(output_dir) / "run_metrics.json"

    with metrics_path.open("w") as file:
        json.dump(metrics, file, indent=2)
        file.write("\n")

    print(json.dumps(metrics, indent=2))

    return metrics


def main():
    parser = argparse.ArgumentParser(
        description="Clean and summarize historical stock price data."
    )

    parser.add_argument(
        "--input",
        default="data/sample_prices.csv",
        help="Path to the input CSV"
    )

    parser.add_argument(
        "--output",
        default="output",
        help="Directory for the generated results"
    )

    args = parser.parse_args()
    run_pipeline(args.input, args.output)


if __name__ == "__main__":
    main()