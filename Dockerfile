# ==========================================
#                Builder
# ==========================================
FROM python:3.14-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ==========================================
#                  Runner
# ==========================================
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN useradd --create-home botuser
RUN mkdir /app && chown botuser:botuser /app
WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=botuser:botuser . .

USER botuser

CMD ["python", "saka.py"]
