# Web UI (Next.js standalone server). Build context: apps/web.
#   docker build --build-arg NEXT_PUBLIC_API_URL=http://localhost:8000 -t rlgym-web apps/web
# NEXT_PUBLIC_API_URL is where *browsers* reach the API; it is compiled into the bundle.
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
COPY scripts ./scripts
# postinstall copies the Monaco editor's static files to public/monaco (served by this app, not a CDN)
RUN npm ci --no-audit --no-fund

FROM node:22-alpine AS build
WORKDIR /app
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
COPY --from=deps /app/public/monaco ./public/monaco
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -g 10001 rlgym && adduser -u 10001 -G rlgym -D rlgym
COPY --from=build --chown=rlgym:rlgym /app/.next/standalone ./
COPY --from=build --chown=rlgym:rlgym /app/.next/static ./.next/static
COPY --from=build --chown=rlgym:rlgym /app/public ./public
USER rlgym
EXPOSE 3000
CMD ["node", "server.js"]
