"""Configuration settings for the Jarvis AI Assistant."""

import os
import logging
from pathlib import Path

# =====================
# Logging Configuration
# =====================
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
LOG_DATE_FORMAT = "%H:%M:%S"

# Configure root logger
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
)

def get_logger(name: str) -> logging.Logger:
    """Get a logger with the specified name."""
    return logging.getLogger(name)


# =====================
# Path Configuration
# =====================
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)


# =====================
# Server Configuration
# =====================
WEBSOCKET_HOST = os.getenv("WEBSOCKET_HOST", "localhost")
WEBSOCKET_PORT = int(os.getenv("WEBSOCKET_PORT", "8765"))
HTTP_HOST = os.getenv("HTTP_HOST", "0.0.0.0")
HTTP_PORT = int(os.getenv("HTTP_PORT", "8000"))


# =====================
# Ollama Configuration
# =====================
# FAST models (recommended): llama3.2:3b, qwen2.5:3b, mistral:7b-instruct
# SLOW models (reasoning): deepseek-r1, qwen2.5:14b
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "deepseek-r1:14b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# Vision model for image analysis
# Options: llava (7B), llava:7b-v1.6, moondream (small/fast), bakllava
VISION_MODEL = os.getenv("VISION_MODEL", "moondream")

# Embedding model (using Ollama)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")


# =====================
# Agent Configuration
# =====================
MAX_ITERATIONS = 5
VERBOSE = True


# =====================
# MongoDB Configuration
# =====================
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://127.0.0.1:27017/?directConnection=true&serverSelectionTimeoutMS=2000&appName=mongosh+2.5.10")
DATABASE_NAME = os.getenv("DATABASE_NAME", "jarvis")


# =====================
# JWT Authentication
# =====================
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "jarvis-ai-secret-key-change-in-production-2024")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))  # 24 hours


# =====================
# MinIO Object Storage
# =====================
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "127.0.0.1:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "jarvis-files")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"
MINIO_PUBLIC_URL = os.getenv("MINIO_PUBLIC_URL", "http://127.0.0.1:9000")


# =====================
# Edge TTS Voice (FREE - No API key needed!)
# =====================
# Recommended British voices for Jarvis:
#   en-GB-RyanNeural (Male, sophisticated) ⭐
#   en-GB-ThomasNeural (Male, authoritative)
#   en-GB-SoniaNeural (Female, warm)
# US voices: en-US-GuyNeural, en-US-JennyNeural, en-US-AriaNeural
# Hindi: hi-IN-MadhurNeural, hi-IN-SwaraNeural
EDGE_TTS_VOICE = os.getenv("EDGE_TTS_VOICE", "hi-IN-MadhurNeural")
# Rate: -50% to +100% (e.g., "+10%", "-20%", "+0%")
EDGE_TTS_RATE = os.getenv("EDGE_TTS_RATE", "+20%")
# Pitch: -50Hz to +50Hz (e.g., "+0Hz", "-10Hz", "+5Hz")
EDGE_TTS_PITCH = os.getenv("EDGE_TTS_PITCH", "+0Hz")


# =====================
# Legacy: ElevenLabs Voice TTS (Paid - keeping for reference)
# =====================
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_turbo_v2_5")
ELEVENLABS_SPEED = float(os.getenv("ELEVENLABS_SPEED", "1.1"))


# =====================
# Whisper Transcription
# =====================
# Python Whisper models: tiny (39MB, fastest), base (140MB), small (460MB)
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "tiny")
# Preload Whisper model at startup
PRELOAD_WHISPER = os.getenv("PRELOAD_WHISPER", "true").lower() == "true"


# =====================
# Image Generation
# =====================
# Options: "stabilityai/sdxl-turbo" (best balance), "stabilityai/sd-turbo" (fastest)
#          "stabilityai/stable-diffusion-xl-base-1.0" (highest quality, slower)
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "stabilityai/sdxl-turbo")
IMAGE_WIDTH = int(os.getenv("IMAGE_WIDTH", "1024"))
IMAGE_HEIGHT = int(os.getenv("IMAGE_HEIGHT", "1024"))
IMAGE_STEPS = int(os.getenv("IMAGE_STEPS", "6"))  # 4-8 steps for SDXL-Turbo


# =====================
# Encryption (for sensitive data like email passwords)
# =====================
# Generate a new key with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "ZmRzYTEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg=")


# ==================================
# Gmail SMTP Configuration (for sending emails)
# ==================================
# Uses the same App Password as IMAP
GMAIL_SMTP_HOST = os.getenv("GMAIL_SMTP_HOST", "smtp.gmail.com")
GMAIL_SMTP_PORT = int(os.getenv("GMAIL_SMTP_PORT", "465"))  # 465 for SSL, 587 for TLS


# ==================================
# Outlook Configuration (Microsoft Graph API)
# ==================================
# These credentials are used for both reading AND sending emails
# No additional config needed for sending - same Graph API permissions
CLIENT_ID = os.getenv("CLIENT_ID", "your-azure-client-id")
TENANT_ID = os.getenv("TENANT_ID", "your-azure-tenant-id")
SECRET_ID = os.getenv("SECRET_ID", "yout-azure-secret-id")
SECRET_VALUE = os.getenv("SECRET_VALUE", "your-azure-secret-value")
REDIRECT_URI = os.getenv("REDIRECT_URI", "http://localhost:8400")

# Graph API Permissions needed for send:
# - Mail.Send (to send emails)
# - Mail.ReadWrite (to create/manage drafts)