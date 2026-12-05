FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    VERITABANI=/app/data/kampus.db \
    TIMEZONE=Europe/Istanbul

WORKDIR /app

RUN addgroup --system uygulama \
    && adduser --system --ingroup uygulama uygulama \
    && mkdir -p /app/data \
    && chown -R uygulama:uygulama /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY --chown=uygulama:uygulama . .

USER uygulama
EXPOSE 5000

CMD ["waitress-serve", "--host=0.0.0.0", "--port=5000", "--call", "app:create_app"]
