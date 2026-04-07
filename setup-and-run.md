# Setup and Run Guide

## 1. Overview

This repository contains a full stack AI Agent system with these main parts:

- Backend API: FastAPI service on port 8000
- Frontend: Vue app served by Nginx on port 3000
- PostgreSQL: user and personalization data on port 5432
- Redis: cache and SearXNG dependency on port 6379
- Elasticsearch: long-term memory store on port 9200
- SearXNG: search meta-engine on port 8080
- Qdrant: vector store on port 6333
- Neo4j: graph database on ports 7474 and 7687
- Graph RAG API: document indexing and query service on port 8001
- Graph RAG MCP server: MCP endpoint on port 8766

The recommended way to run the project is Docker Compose.

## 2. Prerequisites

Install these tools first:

- Docker Desktop for macOS
- Docker Compose plugin

Check that Docker is available:

```bash
docker --version
docker compose version
```

## 3. Environment Configuration

The Docker setup reads configuration from the root `.env` file.

Create the runtime env file from the example:

```bash
cp env.example .env
```

Minimum required variables in `.env`:

```env
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_ENDPOINT=
AZURE_OPENAI_API_VERSION=2025-01-01-preview
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o

GOOGLE_CLIENT_ID=
```

Recommended Google variables if you want to use Google Drive Picker in the Settings screen:

```env
GOOGLE_PROJECT_ID=
GOOGLE_API_KEY=
GOOGLE_DRIVE_SCOPE=https://www.googleapis.com/auth/drive.readonly
```

Notes:

- `GOOGLE_CLIENT_ID` is required for Google login.
- `GOOGLE_PROJECT_ID` and `GOOGLE_API_KEY` are required for selecting Google Drive folders from the frontend.
- PostgreSQL, Qdrant, and Neo4j connection values are already prefilled in `env.example` for local Docker Compose usage.
- The root Docker Compose file overrides internal container URLs for Elasticsearch and SearXNG automatically.

## 4. Run the Full Project

From the repository root, start everything with:

```bash
docker compose up --build
```

Run in detached mode if you want the stack in background:

```bash
docker compose up -d --build
```

Stop the stack:

```bash
docker compose down
```

Stop and remove volumes as well:

```bash
docker compose down -v
```

## 5. Service Endpoints

After the stack starts, these endpoints should be available:

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Backend Swagger docs: http://localhost:8000/docs
- SearXNG: http://localhost:8080
- Elasticsearch: http://localhost:9200
- Graph RAG API: http://localhost:8001
- Graph RAG health check: http://localhost:8001/health
- Neo4j Browser: http://localhost:7474
- Qdrant: http://localhost:6333

Default local credentials from Compose:

- PostgreSQL database: `ai_agent`
- PostgreSQL user: `postgres`
- PostgreSQL password: `123456`
- Neo4j user: `neo4j`
- Neo4j password: `neo4jpassword`

## 6. First Startup Checklist

When the stack is up, verify in this order:

1. Open the frontend at http://localhost:3000
2. Confirm the backend docs load at http://localhost:8000/docs
3. Confirm Elasticsearch responds at http://localhost:9200
4. Confirm SearXNG responds at http://localhost:8080
5. Confirm Graph RAG health returns a response at http://localhost:8001/health
6. Open Neo4j Browser at http://localhost:7474 and log in
7. Try Google login from the frontend

Expected behavior:

- Login success stores the user in the `ai_agent` table in PostgreSQL
- Chat uses the backend WebSocket endpoint at `/ws/{user_id}/{conversation_id}`
- Search tool requests are routed through SearXNG
- Long-term memory is stored in Elasticsearch
- Document sync and Graph RAG flows depend on Azure OpenAI and Google Drive credentials being valid

## 7. Common Commands

View running containers:

```bash
docker compose ps
```

View logs for all services:

```bash
docker compose logs -f
```

View backend logs only:

```bash
docker compose logs -f agent
```

View frontend logs only:

```bash
docker compose logs -f frontend
```

View Graph RAG logs only:

```bash
docker compose logs -f graph-rag
```

Rebuild a single service:

```bash
docker compose build agent
docker compose up -d agent
```

## 8. Troubleshooting

### Frontend opens but Google login button does not work

Check these values in `.env`:

- `GOOGLE_CLIENT_ID`

If the Settings page must open Google Drive Picker, also check:

- `GOOGLE_PROJECT_ID`
- `GOOGLE_API_KEY`
- `GOOGLE_DRIVE_SCOPE`

Then rebuild the frontend because Vite variables are baked at build time:

```bash
docker compose build frontend
docker compose up -d frontend
```

### Backend starts but chat or document processing fails

Check Azure OpenAI variables in `.env`:

- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_ENDPOINT`
- `AZURE_OPENAI_API_VERSION`
- `AZURE_OPENAI_DEPLOYMENT_NAME`

The backend and Graph RAG services both depend on these values.

### Graph RAG health is error or indexing fails

Check that these services are up:

- `qdrant`
- `neo4j`
- `graph-rag`

Then inspect logs:

```bash
docker compose logs -f qdrant neo4j graph-rag
```

### Search or long-term memory features fail

Check that these services are up:

- `redis`
- `searxng`
- `elasticsearch`

Then inspect logs:

```bash
docker compose logs -f redis searxng elasticsearch agent
```

### Port already in use

Check whether these ports are occupied on your machine:

- 3000
- 5432
- 6379
- 8080
- 9200
- 6333
- 7474
- 7687
- 8000
- 8001
- 8766

If needed, change the published ports in `docker-compose.yml`.

## 9. Local Development Without Full Docker

If you want to develop faster, you can run infrastructure with Docker and run backend or frontend locally.

Start infra only:

```bash
docker compose up -d redis elasticsearch searxng postgres qdrant neo4j graph-rag
```

Run backend locally:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Run frontend locally:

```bash
cd frontend
npm ci
npm run dev
```

In local frontend dev mode, Vite proxies API and WebSocket traffic to `http://localhost:8000`.

## 10. Current Compose Behavior

The current Docker setup is configured so that:

- Backend service reads runtime variables from the root `.env`
- Graph RAG service reads runtime variables from the root `.env`
- Frontend receives Google-related variables during Docker build
- Root Compose also starts Redis, Elasticsearch, and SearXNG for search and long-term memory features

This means a new developer should only need:

1. Docker installed
2. A valid root `.env`
3. `docker compose up --build`

## 11. Recommended Onboarding Flow

For a new machine, the shortest working flow is:

```bash
git clone <repo>
cd Agent
cp env.example .env
docker compose up --build
```

Then open:

- http://localhost:3000
