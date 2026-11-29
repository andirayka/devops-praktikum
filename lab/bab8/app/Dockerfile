# syntax=docker/dockerfile:1

FROM python:3.11.18-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

COPY app/requirements.txt ./requirements.txt

# Venv tanpa pip/setuptools: aplikasi tidak memerlukannya saat runtime, dan salinan
# vendor setuptools (jaraco.context, wheel) memicu temuan HIGH pada gate Trivy.
RUN python -m venv --without-pip /opt/venv \
    && pip --python /opt/venv/bin/python install --no-cache-dir --requirement requirements.txt


FROM python:3.11.18-slim AS runtime

ARG APP_UID=10001
ARG APP_GID=10001

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid "${APP_GID}" appgroup \
    && useradd \
        --uid "${APP_UID}" \
        --gid "${APP_GID}" \
        --no-create-home \
        --shell /usr/sbin/nologin \
        appuser

# Remediasi gate Trivy: naikkan libzstd1 ke rilis patch Debian (CVE-2026-124851) dan
# hapus setuptools bawaan base image yang membawa jaraco.context/wheel rentan.
RUN apt-get update \
    && apt-get install --no-install-recommends --only-upgrade --yes libzstd1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall --yes setuptools

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=10001:10001 app/app.py ./app.py

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]

CMD ["gunicorn", "--bind=0.0.0.0:8080", "--workers=2", "--threads=2", "--worker-tmp-dir=/tmp", "--access-logfile=-", "--error-logfile=-", "app:app"]
