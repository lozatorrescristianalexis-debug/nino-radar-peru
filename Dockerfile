FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY models ./models
COPY reports ./reports
COPY data ./data
COPY web ./web
COPY configs ./configs

COPY pyproject.toml README.md ./
RUN python -m pip install --no-cache-dir -e .

EXPOSE 8000

CMD ["sh", "-c", "uvicorn nino_radar.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
