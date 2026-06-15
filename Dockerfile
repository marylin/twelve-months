# Twelve Months (soap build) - runtime image for Azure Container Apps or self-host.
# FastAPI + the multi-agent engine. Art is generated at runtime via Vertex Imagen using a service-account
# key passed in the GCP_SA_KEY env (no gcloud in the container). Bring your own Azure OpenAI keys.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt

COPY src ./src
COPY web ./web
COPY data ./data

EXPOSE 8000
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
