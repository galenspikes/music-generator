# Stage 1: build the Vite frontend
FROM node:20-slim AS frontend-build
WORKDIR /build
COPY webapp/frontend/package*.json ./
RUN npm ci
COPY webapp/shared/ ../shared/
COPY webapp/frontend/ ./
RUN npm run build

# Stage 1b: build the standalone Chord Recipes instrument (separate PWA scope,
# mounted by the backend at /chords — see webapp/backend/app.py).
FROM node:20-slim AS chords-frontend-build
WORKDIR /build
COPY webapp/chords-frontend/package*.json ./
RUN npm ci
COPY webapp/shared/ ../shared/
COPY webapp/chords-frontend/ ./
RUN npm run build

# Stage 2: Python API server
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=frontend-build /build/dist webapp/frontend/dist
COPY --from=chords-frontend-build /build/dist webapp/chords-frontend/dist

# Self-hosted server build (UI + API on one port). The public deploy is the
# serverless browser build on GitHub Pages; see webapp/README.md.
EXPOSE 7860
ENV PYTHONPATH=/app
WORKDIR /app/webapp/backend
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
