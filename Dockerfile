FROM python:3.13-slim

LABEL org.opencontainers.image.title="StockFlow ETL"
LABEL org.opencontainers.image.description="Containerized stock price data pipeline"
LABEL org.opencontainers.image.source="https://github.com/ShivannBajaj/stockflow-etl"

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY data/sample_prices.csv ./data/sample_prices.csv
COPY expected/ ./expected/
COPY tests/ ./tests/

RUN useradd --create-home app && \
    mkdir -p /app/output && \
    chown app:app /app/output

USER app

CMD ["python", "-m", "src.pipeline"]
