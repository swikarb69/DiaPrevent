# Stage 1: Build static SPA bundle with Node 20
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY index.html tsconfig.json tsconfig.app.json vite.config.ts tailwind.config.js postcss.config.js ./
COPY src ./src
RUN npm run build

# Stage 2: Serve static assets & reverse-proxy `/api/` and `/health/` with unprivileged nginx
FROM nginxinc/nginx-unprivileged:1.27-alpine

COPY nginx-security-headers.conf /etc/nginx/security-headers.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["wget", "-q", "--spider", "http://127.0.0.1:8080/health/live"]
