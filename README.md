# J.A.R.V.I.S. AI Assistant

> **Just A Rather Very Intelligent System** — A fully local, privacy-first personal AI assistant powered by Ollama and LangChain, with a React + Electron desktop UI.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
  - [1. Clone the Repository](#1-clone-the-repository)
  - [2. Backend Setup](#2-backend-setup)
  - [3. User Interface Setup](#3-user-interface-setup)
  - [4. External Services](#4-external-services)
- [Configuration](#configuration)
- [Running the App](#running-the-app)
- [Ollama Models](#ollama-models)
- [Project Structure](#project-structure)

---

## Overview

Jarvis is a local AI assistant that runs entirely on your machine. It combines:

- **LLM inference** via [Ollama](https://ollama.com) (no cloud API required)
- **Voice input** via OpenAI Whisper (local transcription)
- **Voice output** via Edge TTS (free, no API key)
- **Image generation** via Stable Diffusion (local)
- **Vision / image analysis** via a local vision model (e.g. `moondream`)
- **RAG / document Q&A** via ChromaDB vector store
- **File storage** via MinIO (S3-compatible, local)
- **Persistent memory** via MongoDB
- **Email integration** via Gmail SMTP and Microsoft Graph API (Outlook)
- **Desktop UI** via React + Vite + Electron

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    User Interface                        │
│          React + Vite + Electron (port 5173)            │
└────────────────────────┬────────────────────────────────┘
                         │  WebSocket (ws://localhost:8765)
                         │  HTTP REST  (http://localhost:8000)
┌────────────────────────▼────────────────────────────────┐
│                  Backend (FastAPI)                        │
│   Agent · Tools · Voice · Auth · Routes · Vector Store  │
└──────┬──────────┬──────────┬──────────┬─────────────────┘
       │          │          │          │
  Ollama      MongoDB     MinIO     ChromaDB
 :11434       :27017      :9000    (local disk)
```

---

## Prerequisites

Make sure the following are installed before proceeding:

| Dependency | Version | Notes |
|---|---|---|
| **Python** | 3.10+ | Backend runtime |
| **Node.js** | 18+ | Frontend / Electron |
| **npm** | 9+ | Package manager for UI |
| **Docker** | Latest | Runs MongoDB |
| **Ollama** | Latest | Local LLM inference |
| **Go** | 1.21+ | Required to install MinIO binary |
| **MinIO** (binary) | Latest | Object storage server |

### Install Ollama

```bash
# macOS / Linux
curl -fsSL https://ollama.com/install.sh | sh
```

### Install MinIO binary (via Go)

```bash
go install github.com/minio/minio@latest
# Binary will be at ~/go/bin/minio
```

---

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ollama-test
```

### 2. Backend Setup

```bash
cd backend

# Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # macOS / Linux
# venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers (required for web scraping)
playwright install chromium

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your values (see Configuration section)
```

#### Key Python Dependencies

| Package | Purpose |
|---|---|
| `fastapi` + `uvicorn` | HTTP REST API server |
| `websockets` | WebSocket server |
| `langchain` + `langchain-ollama` | LLM agent & chains |
| `langchain-chroma` + `chromadb` | Vector store / RAG |
| `openai-whisper` | Local speech-to-text |
| `edge-tts` | Free text-to-speech |
| `diffusers` + `transformers` | Stable Diffusion image generation |
| `pymongo` + `motor` | MongoDB (sync + async) |
| `minio` | MinIO object storage client |
| `python-jose` + `bcrypt` | JWT auth & password hashing |
| `cryptography` | Fernet encryption for sensitive data |
| `msal` | Microsoft Graph API (Outlook) |
| `PyMuPDF` | PDF text extraction |
| `python-pptx` | PowerPoint extraction |
| `playwright` | Headless browser for web scraping |
| `python-dotenv` | `.env` file loading |

### 3. User Interface Setup

```bash
cd user-interface

# Install dependencies
npm install
```

#### Key UI Dependencies

| Package | Purpose |
|---|---|
| `react` + `react-dom` | UI framework |
| `vite` | Dev server & bundler |
| `electron` | Desktop app wrapper |
| `@react-three/fiber` + `drei` | 3D rendering (Three.js) |
| `lucide-react` | Icon library |
| `react-markdown` + `remark-gfm` | Markdown rendering |
| `react-syntax-highlighter` | Code block highlighting |
| `concurrently` + `wait-on` | Dev tooling for Electron |

### 4. External Services

#### MongoDB (via Docker)

```bash
docker run --rm -p 27017:27017 --name jarvis-mongodb mongodb/mongodb-atlas-local
```

#### MinIO (Object Storage)

```bash
export MINIO_ROOT_USER=minioadmin
export MINIO_ROOT_PASSWORD=minioadmin
~/go/bin/minio server ~/minio_data --console-address ':9001'
# API:     http://localhost:9000
# Console: http://localhost:9001
```

#### Ollama Models

Pull the required models before first run:

```bash
# Main LLM (choose one)
ollama pull deepseek-r1:14b        # Default (reasoning, slower)
ollama pull llama3.2:3b            # Fast alternative
ollama pull qwen2.5:3b             # Fast alternative

# Vision model
ollama pull moondream              # Default (small/fast)
# ollama pull llava                # Alternative

# Embedding model (required for RAG)
ollama pull nomic-embed-text
```

---

## Configuration

Copy `.env.example` to `.env` inside the `backend/` directory and update the values:

```bash
cp backend/.env.example backend/.env
```

### Critical values to change before production use

| Variable | Description |
|---|---|
| `JWT_SECRET_KEY` | **Must** be changed to a strong random secret. Generate with: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ENCRYPTION_KEY` | Fernet key for encrypting sensitive data. Generate with: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `MINIO_ACCESS_KEY` / `MINIO_SECRET_KEY` | Change from defaults in any non-local environment |

### Optional integrations

| Feature | Variables Required |
|---|---|
| **Outlook / Microsoft Graph** | `CLIENT_ID`, `TENANT_ID`, `SECRET_ID`, `SECRET_VALUE`, `REDIRECT_URI` |
| **Gmail SMTP** | `GMAIL_SMTP_HOST`, `GMAIL_SMTP_PORT` + app password stored via encryption |
| **ElevenLabs TTS** (paid) | `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` |

---

## Running the App

### Option A — Automated (recommended)

```bash
# From the project root
chmod +x start.sh
./start.sh
```

This opens separate terminal windows for MongoDB, MinIO, the backend, and the Electron UI.

To stop all services:

```bash
./stop.sh
```

### Option B — Manual

Run each service in a separate terminal:

```bash
# Terminal 1 — MongoDB
docker run --rm -p 27017:27017 --name jarvis-mongodb mongodb/mongodb-atlas-local

# Terminal 2 — MinIO
export MINIO_ROOT_USER=minioadmin && export MINIO_ROOT_PASSWORD=minioadmin
~/go/bin/minio server ~/minio_data --console-address ':9001'

# Terminal 3 — Backend
cd backend
source venv/bin/activate
python main.py

# Terminal 4 — Frontend (browser dev mode)
cd user-interface
npm run dev

# Terminal 4 (alternative) — Electron desktop app
cd user-interface
npm run electron:dev
```

### Service URLs

| Service | URL |
|---|---|
| Backend HTTP API | http://localhost:8000 |
| Backend WebSocket | ws://localhost:8765 |
| Frontend (Vite) | http://localhost:5173 |
| MinIO API | http://localhost:9000 |
| MinIO Console | http://localhost:9001 |
| MongoDB | mongodb://localhost:27017 |
| Ollama | http://localhost:11434 |

---

## Ollama Models

| Purpose | Default Model | Fast Alternative |
|---|---|---|
| Main LLM | `deepseek-r1:14b` | `llama3.2:3b`, `qwen2.5:3b` |
| Vision | `moondream` | `llava:7b-v1.6`, `bakllava` |
| Embeddings | `nomic-embed-text` | — |

Change the active model via environment variables in `backend/.env`:

```env
OLLAMA_MODEL=llama3.2:3b
VISION_MODEL=llava
EMBEDDING_MODEL=nomic-embed-text
```

---

## Project Structure

```
ollama-test/
├── backend/
│   ├── app/
│   │   ├── agent.py          # LangChain agent
│   │   ├── server.py         # FastAPI + WebSocket server
│   │   ├── auth/             # JWT authentication
│   │   ├── database/         # MongoDB models & queries
│   │   ├── routes/           # FastAPI route handlers
│   │   ├── services/         # Business logic services
│   │   ├── storage/          # MinIO file storage
│   │   ├── tools/            # Agent tools (web, files, etc.)
│   │   ├── vector_store.py   # ChromaDB RAG integration
│   │   └── voice/            # TTS & STT (Whisper / Edge TTS)
│   ├── config/
│   │   └── __init__.py       # All configuration & env vars
│   ├── data/
│   │   └── chroma_db/        # Vector store (auto-created)
│   ├── main.py               # Entry point (server or CLI mode)
│   ├── requirements.txt      # Python dependencies
│   └── .env.example          # Environment variable template
├── user-interface/
│   ├── src/                  # React source code
│   ├── electron/             # Electron main process
│   ├── package.json          # Node.js dependencies
│   └── vite.config.js        # Vite build config
├── start.sh                  # One-command startup script
└── stop.sh                   # Shutdown script
```
