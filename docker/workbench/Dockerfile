# Supply an operator-reviewed Python base by registry digest.
ARG BASE_IMAGE
FROM ${BASE_IMAGE} AS terminal
COPY --chmod=0444 scripts/workbench_payload.py /opt/agentic_company/workbench_payload.py
RUN mkdir -p /output
LABEL org.agentic_company.sandbox.profile="workbench-terminal-v1"
USER 65534:65534
WORKDIR /input
ENTRYPOINT ["/usr/local/bin/python", "-IB", "/opt/agentic_company/workbench_payload.py"]

FROM terminal AS outline
LABEL org.agentic_company.sandbox.profile="workbench-outline-v1"

FROM terminal AS export
LABEL org.agentic_company.sandbox.profile="workbench-export-v1"

FROM terminal AS browser
ARG CHROMIUM_VERSION
USER root
RUN test -n "${CHROMIUM_VERSION}" \
    && apt-get update \
    && apt-get install -y --no-install-recommends "chromium=${CHROMIUM_VERSION}" fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
ENV XDG_CONFIG_HOME=/tmp/chromium-config XDG_CACHE_HOME=/tmp/chromium-cache
LABEL org.agentic_company.sandbox.profile="workbench-browser-v1"
USER 65534:65534
