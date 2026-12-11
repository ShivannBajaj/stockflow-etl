# StockFlow ETL - Pipeline Design

**Overview**

This project converts raw historical stock price data into a cleaner format for analysis.

The pipeline is based on the S&P 500 Stocks dataset from Kaggle. A small synthetic dataset with the same structure is included so anyone can run the project without downloading the original data.

**Extract**

Read the input CSV and check that the required columns (Date, Symbol, Adj Close, and Volume) are present.

**Transform**

- Standardize dates, symbols and numeric values.
- Filter out missing or invalid records.
- Remove identical duplicates and flag conflicting records.
- Calculate percentage price changes between observations.
- Summarize each stock's performance by month.

**Load**

Save the cleaned daily data and monthly summaries as CSV files. Record execution metrics, including the number of records read, rejected, removed as duplicates and written, along with the elapsed time.

**Execution**

The pipeline runs inside a Docker container with a read-only input directory and a writable output directory. Results remain available on the host after the container exits.

The plan is to publish a versioned image to GitHub Container Registry and run it locally and on AWS EC2.

**Testing**

Use fixed sample data and manually calculated expected results to test each stage of the pipeline, including its handling of missing, invalid and duplicate records.
