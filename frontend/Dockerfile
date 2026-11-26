# Frontend image: the Next.js user interface (spec 16 §5, §8).
#
# Build (from the repository root):
#   docker build -t da-vinci-flow-web --build-arg GIT_SHA=$(git rev-parse HEAD) frontend
#
# Build arguments are baked into the image (Next.js reads them at build time):
#   APP_ENV      development | staging | production (default production;
#                staging shows a banner, non-production shows the build status)
#   BACKEND_URL  where /api/* is forwarded if a request reaches Next.js instead
#                of Caddy (default: the `api` service on the Docker network)

# Pinned to an exact Node and Alpine release; update deliberately (spec 16 §22).
ARG NODE_IMAGE=node:22.23.5-alpine3.24

# --- Stage 1: install dependencies exactly as locked ------------------------
FROM ${NODE_IMAGE} AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# --- Stage 2: build ----------------------------------------------------------
FROM ${NODE_IMAGE} AS build
WORKDIR /app

ARG APP_ENV=production
ARG BACKEND_URL=http://api:8000
ENV NEXT_PUBLIC_APP_ENV=${APP_ENV} \
    BACKEND_URL=${BACKEND_URL} \
    NEXT_TELEMETRY_DISABLED=1

COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# --- Stage 3: runtime (only the standalone server and its static files) ------
FROM ${NODE_IMAGE} AS runtime

ARG GIT_SHA=unknown
ARG BUILD_TIMESTAMP=unknown
LABEL org.opencontainers.image.title="da-vinci-flow-web" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_TIMESTAMP}"

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000

WORKDIR /app
# Files stay owned by root, so the running process can't modify them.
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
COPY docker/healthcheck.mjs ./docker/healthcheck.mjs

# The unprivileged user that comes with the Node image (spec 16 §8: non-root).
USER node

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["node", "docker/healthcheck.mjs"]

CMD ["node", "server.js"]
