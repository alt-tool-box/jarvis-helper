# Jarvis AI Assistant - Backend

Local AI assistant powered by Ollama and LangChain.

## Project Structure

```
backend/
├── main.py              # Entry point (server or CLI)
├── requirements.txt     # Python dependencies
├── README.md
├── .gitignore
├── data/                # Runtime data (auto-created)
│   └── chroma_db/       # Vector store
└── app/                 # Application package
    ├── __init__.py
    ├── config.py        # Configuration settings
    ├── agent.py         # LangChain AI agent
    ├── server.py        # WebSocket & HTTP server
    ├── vector_store.py  # ChromaDB vector store
    ├── tools/           # Agent tools
    │   ├── system.py    # System info tools
    │   └── web.py       # Web search/scrape tools
    └── voice/           # Voice synthesis
        ├── elevenlabs.py  # ElevenLabs TTS
        └── local.py       # Local TTS (pyttsx3)
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Start the server
python main.py

# Or run in CLI mode
python main.py cli
```

## Configuration

Set environment variables:

```bash
# Ollama model (default: llama3.2:3b)
export OLLAMA_MODEL="llama3.2:3b"

# ElevenLabs API key (optional, for voice)
export ELEVENLABS_API_KEY="your-key-here"
```

## Endpoints

- **HTTP API**: `http://localhost:8000`
- **WebSocket**: `ws://localhost:8765`
- **Health Check**: `GET /health`
- **Chat**: `POST /chat`
