# Web API image for Cloud Run (docs/web_app/SCOPE.md W0/W4).
# Build from the repository root:  docker build -f api/Dockerfile -t control-tower-api .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
# Only the engine, the synthetic demo inputs and the API. No DataCo data, no dashboard/ code:
# the user guide Markdown is the one dashboard/ resource the API reads (W3, read-only).
COPY src/ src/
COPY examples/ examples/
COPY dashboard/user_guide/locales/ dashboard/user_guide/locales/
COPY api/ api/
ARG APP_GIT_COMMIT=unknown
ENV APP_GIT_COMMIT=${APP_GIT_COMMIT} WEB_COOKIE_SECURE=1
RUN useradd --create-home appuser
USER appuser
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers"]
