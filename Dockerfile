FROM node:20-slim AS fe
WORKDIR /fe
COPY FE/package.json FE/package-lock.json ./
RUN npm ci
COPY FE/ ./
RUN npm run build

FROM python:3.12-slim
ENV TZ=Europe/Rome PYTHONUNBUFFERED=1 DB_URL=sqlite:////data/noteboard.db STATIC_DIR=/app/static
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ api/
COPY bot/ bot/
COPY --from=fe /fe/dist static/
CMD ["uvicorn", "main:app", "--app-dir", "api", "--host", "0.0.0.0", "--port", "8000"]
