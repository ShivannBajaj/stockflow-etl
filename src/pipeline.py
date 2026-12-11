import argparse
import json
import time
from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = ["Date", "Symbol", "Adj Close", "Volume"]


def extract(input_path):
    """Read the CSV and check the required columns."""
    data = pd.read_csv(input_path, dtype=str)

    for column in REQUIRED_COLUMNS:
        if column not in data.columns:
            raise ValueError(f"Missing required column: {column}")

    return data[REQUIRED_COLUMNS].copy()


def transform(data):
    """Clean the data and calculate daily and monthly changes."""
    records_read = len(data)

    daily = data.rename(columns={
        "Date": "date",
        "Symbol": "symbol",
        "Adj Close": "adj_close",
        "Volume": "volume"
    }).copy()

    # Convert columns to the correct data types.
    daily["date"] = pd.to_datetime(
        daily["date"], format="%Y-%m-%d", errors="coerce"
    )
    daily["symbol"] = daily["symbol"].str.strip().str.upper()
    daily["adj_close"] = pd.to_numeric(
        daily["adj_close"], errors="coerce"
    )
    daily["volume"] = pd.to_numeric(
        daily["volume"], errors="coerce"
    )

    # Remove missing and invalid records.
    daily = daily.replace(
        [float("inf"), float("-inf")], float("nan")
    )
    daily = daily.dropna()

    daily = daily[
        (daily["symbol"] != "")
        & (daily["adj_close"] > 0)
        & (daily["volume"] >= 0)
        & (daily["volume"] % 1 == 0)
    ].copy()

    records_rejected = records_read - len(daily)

    # Remove duplicate records.
    before = len(daily)
    daily = daily.drop_duplicates()
    duplicates_removed = before - len(daily)

    if daily.duplicated(["symbol", "date"]).any():
        raise ValueError("Conflicting records for the same stock and date")

    if daily.empty:
        raise ValueError("No valid records remain")

    daily["volume"] = daily["volume"].astype(int)

    # Sort observations and calculate price changes.
    daily = daily.sort_values(["symbol", "date"])
    daily["daily_change_pct"] = (
        daily.groupby("symbol")["adj_close"].pct_change() * 100
    )

    # Create monthly summaries.
    daily["month"] = daily["date"].dt.strftime("%Y-%m")

    monthly = daily.groupby(
        ["symbol", "month"], as_index=False
    ).agg(
        first_price=("adj_close", "first"),
        last_price=("adj_close", "last"),
        avg_volume=("volume", "mean"),
        observations=("adj_close", "count")
    )

    monthly["price_change_pct"] = (
        (monthly["last_price"] / monthly["first_price"] - 1) * 100
    )

    monthly = monthly[[
        "symbol", "month", "first_price", "last_price",
        "price_change_pct", "avg_volume", "observations"
    ]]

    daily = daily.drop(columns=["month"])

    metrics = {
        "records_read": records_read,
        "records_rejected": records_rejected,
        "duplicates_removed": duplicates_removed,
        "daily_records_written": len(daily),
        "monthly_records_written": len(monthly)
    }

    return daily, monthly, metrics


def load(daily, monthly, output_dir):
    """Save the cleaned data and monthly summaries."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    daily = daily.copy()
    monthly = monthly.copy()

    daily["adj_close"] = daily["adj_close"].map("{:.4f}".format)

    daily["daily_change_pct"] = (
        daily["daily_change_pct"].map("{:.2f}".format)
    )
    daily["daily_change_pct"] = daily["daily_change_pct"].replace("nan", "")

    for column in ["first_price", "last_price"]:
        monthly[column] = monthly[column].map("{:.4f}".format)

    for column in ["price_change_pct", "avg_volume"]:
        monthly[column] = monthly[column].map("{:.2f}".format)

    daily.to_csv(
        output_dir / "cleaned_daily.csv",
        index=False,
        date_format="%Y-%m-%d"
    )

    monthly.to_csv(
        output_dir / "monthly_summary.csv", index=False
    )


def run_pipeline(input_path, output_dir):
    """Run the three ETL stages and save execution metrics."""
    start = time.perf_counter()

    data = extract(input_path)
    daily, monthly, metrics = transform(data)
    load(daily, monthly, output_dir)

    metrics["elapsed_seconds"] = round(time.perf_counter() - start, 6)

    with open(Path(output_dir) / "run_metrics.json", "w") as file:
        json.dump(metrics, file, indent=2)
        file.write("\n")

    print(json.dumps(metrics, indent=2))

    return metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/sample_prices.csv")
    parser.add_argument("--output", default="output")

    args = parser.parse_args()
    run_pipeline(args.input, args.output)


if __name__ == "__main__":
    main()