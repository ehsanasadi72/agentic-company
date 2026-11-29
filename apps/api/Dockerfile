ARG PYTHON_IMAGE=public.ecr.aws/docker/library/python:3.12.16-alpine3.23@sha256:9a7b46da82fe49a9118e0aa7e35ac3b831aa53ad4f4ebf3e16654732bc958a62
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# The API and worker use the same package; only the worker mounts repository data
# and private Git credentials. Never run Git as root.
RUN if [ -f /etc/alpine-release ]; then \
        apk upgrade --no-cache \
        && apk add --no-cache git openssh-client ca-certificates \
        && addgroup -g 10001 agentic_company \
        && adduser -D -u 10001 -G agentic_company -s /sbin/nologin agentic_company; \
    else \
        apt-get update && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y \
        && apt-get install -y --no-install-recommends git openssh-client ca-certificates \
        && rm -rf /var/lib/apt/lists/* \
        && useradd -m -u 10001 -s /usr/sbin/nologin agentic_company; \
    fi
WORKDIR /app
COPY pyproject.toml LICENSE NOTICE ./
COPY LICENSE NOTICE /usr/share/licenses/agentic-company/
COPY agentic_company ./agentic_company
COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
RUN pip install --timeout 120 --retries 2 --no-cache-dir . \
    && chmod 755 /app/agentic_company/git_askpass.py \
    && mkdir -p /var/lib/agentic_company \
    && chown agentic_company:agentic_company /var/lib/agentic_company
ARG AGENTIC_COMPANY_REVISION=unreleased
LABEL org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.revision="${AGENTIC_COMPANY_REVISION}"
USER agentic_company
EXPOSE 8000

FROM base AS test
USER root
RUN pip install --no-cache-dir '.[dev]'
COPY tests /opt/agentic_company/apps/api/tests
COPY examples /opt/agentic_company/apps/api/examples
COPY agentic_company /opt/agentic_company/apps/api/agentic_company
COPY migrations /opt/agentic_company/apps/api/migrations
COPY alembic.ini /opt/agentic_company/apps/api/alembic.ini
WORKDIR /opt/agentic_company/apps/api
USER agentic_company
CMD ["pytest", "-q"]

FROM base AS runtime
USER root
RUN python -m pip uninstall -y pip
USER agentic_company
CMD ["uvicorn", "agentic_company.main:app", "--host", "0.0.0.0", "--port", "8000"]
