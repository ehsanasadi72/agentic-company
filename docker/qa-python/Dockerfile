# Build while online, *before* running any untrusted tests offline.
FROM public.ecr.aws/docker/library/python:3.12.16-alpine3.23@sha256:9a7b46da82fe49a9118e0aa7e35ac3b831aa53ad4f4ebf3e16654732bc958a62
RUN apk upgrade --no-cache \
    && pip install --no-cache-dir 'pytest==8.3.4'
USER 65534:65534
WORKDIR /src
ENTRYPOINT []
