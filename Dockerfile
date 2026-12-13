# Lokale AI container image. For GPU data, run with the NVIDIA container runtime (--gpus all)
# so nvidia-smi is available. Without it the GPU plugin shows "no GPU data".
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LAI_DATA_DIR=/data LAI_PORT=8095
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY lokaleai ./lokaleai
RUN pip install --no-cache-dir . && useradd --system --home-dir /data lokaleai && mkdir -p /data && chown lokaleai /data
USER lokaleai
VOLUME ["/data"]
EXPOSE 8095 11435
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8095/healthz')"
CMD ["lokale-ai"]
