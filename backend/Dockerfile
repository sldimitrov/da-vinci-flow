# Backend image: Django served by gunicorn (spec 16 §5, §8).
# The same image will also run the worker and scheduler once they exist; only
# the command differs.
#
# Build (from the repository root):
#   docker build -t da-vinci-flow-api --build-arg GIT_SHA=$(git rev-parse HEAD) backend
#
# The image holds no configuration or secrets: pass them at runtime as
# environment variables (see backend/.env.example and docs/deployment/SERVER_SETUP.md).

# Pinned to an exact Python patch release; update deliberately (spec 16 §22).
ARG PYTHON_IMAGE=python:3.12.16-slim-trixie

# --- Stage 1: install the Python dependencies into a virtual environment -----
FROM ${PYTHON_IMAGE} AS deps

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copied on its own so the dependency layer is cached until requirements change.
COPY requirements.txt /tmp/requirements.txt
RUN pip install --require-virtualenv -r /tmp/requirements.txt

# --- Stage 2: runtime ----------------------------------------------------------
FROM ${PYTHON_IMAGE} AS runtime

ARG GIT_SHA=unknown
ARG BUILD_TIMESTAMP=unknown
LABEL org.opencontainers.image.title="da-vinci-flow-api" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_TIMESTAMP}"

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Unprivileged user that runs the application (spec 16 §8: non-root).
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=deps /opt/venv /opt/venv

WORKDIR /app
# Code stays owned by root, so the running process can't modify it.
COPY . .

# Collect the admin's static files into /app/staticfiles for WhiteNoise.
# Settings need a secret key and a database password to load; these are
# throwaway values that exist only during this build step (collectstatic
# doesn't touch the database) and are not stored in the image.
RUN DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')" \
    POSTGRES_PASSWORD=unused-at-build-time \
    python manage.py collectstatic --noinput --verbosity 0

USER app

EXPOSE 8000

# Liveness only; readiness (/health/ready, database) is checked by deploys.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "docker/healthcheck.py"]

# gunicorn reads gunicorn.conf.py from the working directory.
CMD ["gunicorn", "davinciflow.wsgi:application"]
