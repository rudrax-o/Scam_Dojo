
# Build React + Vite frontend
FROM node:20-alpine AS frontend

WORKDIR /src

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build


# Build Python + FastAPI application
FROM python:3.12-slim

WORKDIR /app

COPY server/requirements.txt server/requirements.txt

RUN pip install --no-cache-dir -r server/requirements.txt

COPY server server
COPY content content
COPY Scam_Dojo.html Scam_Dojo.html

# Copy the compiled frontend
COPY --from=frontend /src/dist /app/web/dist

ENV SCAM_DOJO_HTML=/app/Scam_Dojo.html
ENV SCAM_DOJO_WEB_DIST=/app/web/dist
ENV PYTHONUNBUFFERED=1

EXPOSE 10000

CMD ["sh", "-c", "uvicorn app:app --app-dir server --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers"]
