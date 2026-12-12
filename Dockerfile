FROM node:24-bookworm-slim AS ui
WORKDIR /build
COPY package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY src ./src
COPY index.html vite.config.mjs tsconfig.json ./
RUN npm run build

FROM python:3.14-slim
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY app.py contracts.py contributions.py local_db.py research.py storage.py security.py community.py ./
COPY migrations ./migrations
COPY --from=ui /build/dist ./dist
USER 10001
CMD ["sh","-c","exec python -m uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log"]
