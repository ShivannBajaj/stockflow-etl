# StockFlow ETL

A containerized ETL pipeline that cleans historical stock price data and produces daily and monthly summaries.

DS 2022 | Fall 2026 | University of Virginia

## Data Source

The project uses the **S&P 500 Stocks dataset** (https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks) from Kaggle.

A small synthetic sample with the same column structure is included in `data/sample_prices.csv` for testing and reproducibility.

## Architecture

![StockFlow ETL architecture](assets/architecture.png)

- **Extract:** Read the CSV file and check the required columns.
- **Transform:** Convert data types, remove invalid records and duplicates, calculate price changes and create monthly summaries.
- **Load:** Save the processed data and execution metrics.

## Build and Run

Docker and Git are required.

```bash
git clone https://github.com/ShivannBajaj/stockflow-etl.git
cd stockflow-etl
docker build -t stockflow-etl:v1.0.0 .
mkdir -p output
```

Run the pipeline:

```bash
docker run --rm --network none -v "$PWD/data:/app/data:ro" -v "$PWD/output:/app/output" stockflow-etl:v1.0.0
```

No credentials, environment variables or local Python dependencies are required.

## Output

Results are saved in `output/` and remain available after the container exits.

- `cleaned_daily.csv`: Cleaned stock prices and percentage changes from the previous valid observation.
- `monthly_summary.csv`: First and last observed prices, percentage change, average volume and observation count for each stock and month.
- `run_metrics.json`: Record counts and execution time.

Expected sample outputs are included in `expected/`.

## Testing

```bash
docker run --rm stockflow-etl:v1.0.0 python -m pytest -v -p no:cacheprovider
```

All eight automated tests passed, and both generated sample CSV files matched the expected outputs.

## Execution Results

| Metric                   |   Sample | Original dataset |
| ------------------------ | -------: | ---------------: |
| Records read             |       10 |        1,891,536 |
| Records rejected         |        2 |        1,273,705 |
| Duplicates removed       |        1 |                0 |
| Daily records written    |        7 |          617,831 |
| Monthly records written  |        3 |           29,525 |
| Execution time (seconds) | 0.011608 |         7.906176 |

Execution evidence is included in `evidence/`.

## Running the Original Dataset

Download `sp500_stocks.csv` from Kaggle and place it in `private_data/`.

```bash
mkdir -p output/real_data
```

```bash
docker run --rm --network none -v "$PWD/private_data:/app/data:ro" -v "$PWD/output/real_data:/app/output" stockflow-etl:v1.0.0 python -m src.pipeline --input /app/data/sp500_stocks.csv --output /app/output
```

The original dataset and its processed outputs are not included in the repository.

## Credits

- Data: S&P 500 Stocks dataset by Andrew M. V. on Kaggle.
- Course references: DS 2022, Class 09 and Lab 09.
- AI assistance: Claude Code was used as a teaching assistant and to assist with code development, debugging, and documentation.
