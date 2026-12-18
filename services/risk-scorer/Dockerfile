ARG TARGETPLATFORM=linux/arm64
FROM --platform=${TARGETPLATFORM} python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
RUN useradd -r -u 10001 appuser && chown -R appuser:appuser /app
USER 10001
EXPOSE 8082
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8082"]
