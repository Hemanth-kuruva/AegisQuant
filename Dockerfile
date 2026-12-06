FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY scripts/ ./scripts/
COPY benchmarks/ ./benchmarks/
COPY tests/ ./tests/
COPY data/ ./data/
COPY reports/ ./reports/

EXPOSE 8000

CMD ["sh", "-c", "python scripts/run_evaluation.py && uvicorn src.main:app --host 0.0.0.0 --port 8000"]
