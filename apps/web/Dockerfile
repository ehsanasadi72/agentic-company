ARG NODE_IMAGE=public.ecr.aws/docker/library/node:22.23.5-alpine3.25@sha256:4e5e4d771c83a7427bf92fa7706b43a3bb0e0374ff2583319a4af2e46e05e694
ARG NGINX_IMAGE=public.ecr.aws/docker/library/alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2
FROM ${NODE_IMAGE} AS dependencies
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM dependencies AS build
COPY . .
ARG AGENTIC_COMPANY_REVISION=unreleased
ENV VITE_AGENTIC_COMPANY_REVISION=${AGENTIC_COMPANY_REVISION}
RUN npm run build

FROM ${NGINX_IMAGE} AS server
ARG AGENTIC_COMPANY_REVISION=unreleased
COPY LICENSE NOTICE /usr/share/licenses/agentic-company/
LABEL org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.revision="${AGENTIC_COMPANY_REVISION}"
USER root
RUN apk upgrade --no-cache && apk add --no-cache 'nginx~1.28'
USER 101
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf
COPY proxy.conf /etc/nginx/proxy.conf
EXPOSE 8080
ENTRYPOINT []
CMD ["nginx", "-g", "daemon off;"]

FROM dependencies AS development
COPY . .
ARG AGENTIC_COMPANY_REVISION=unreleased
LABEL org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.revision="${AGENTIC_COMPANY_REVISION}"
ENV VITE_AGENTIC_COMPANY_REVISION=${AGENTIC_COMPANY_REVISION}
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
