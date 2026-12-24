# The console is built first; the running image holds Python and the finished pages only.
FROM node:22-slim AS console
WORKDIR /console
COPY console/package.json console/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY console/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY evals/results.json evals/ablation.json evals/samples.jsonl evals/
COPY --from=console /console/dist console/dist
CMD ["python", "-m", "app.main"]
