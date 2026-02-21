"""Settings service for fetching and caching user settings."""

from typing import Optional, Dict, Any
from datetime import datetime
from config import get_logger

logger = get_logger("settings_service")

# Default settings (fallback when no user settings exist)
DEFAULT_SETTINGS = {
    "voice": {
        "voice": "hi-IN-MadhurNeural",
        "speed": "+20%",
        "pitch": "+0Hz",
        "auto_play": True,
    },
    "appearance": {
        "theme": "dark",
        "show_timestamps": False,
        "font_size": "medium",
    },
    "models": {
        "ollama_model": "deepseek-r1:14b",
        "ollama_base_url": "http://localhost:11434",
        "vision_model": "moondream",
        "embedding_model": "nomic-embed-text",
        "image_model": "stabilityai/sdxl-turbo",
        "image_width": 1024,
        "image_height": 1024,
        "image_steps": 6,
        "whisper_model": "tiny",
    },
    "server": {
        "websocket_host": "localhost",
        "websocket_port": 8765,
        "http_host": "0.0.0.0",
        "http_port": 8000,
    },
    "storage": {
        "minio_endpoint": "127.0.0.1:9000",
        "minio_access_key": "minioadmin",
        "minio_secret_key": "minioadmin",
        "minio_bucket": "jarvis-files",
        "minio_secure": False,
    },
}


class SettingsService:
    """Service for managing user settings with caching."""
    
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._db = None
    
    def set_db(self, db):
        """Set the database instance."""
        self._db = db
    
    async def get_user_settings(self, user_id: str) -> Dict[str, Any]:
        """
        Get settings for a user. Returns cached settings if available,
        otherwise fetches from database. Falls back to defaults if no settings found.
        """
        # Check cache first
        if user_id in self._cache:
            return self._cache[user_id]
        
        # Fetch from database
        if self._db is not None:
            try:
                settings = await self._db.settings.find_one({"user_id": user_id})
                if settings:
                    # Cache and return
                    self._cache[user_id] = settings
                    logger.debug(f"Loaded settings for user {user_id} from database")
                    return settings
            except Exception as e:
                logger.error(f"Error fetching settings for user {user_id}: {e}")
        
        # Return defaults
        logger.debug(f"Using default settings for user {user_id}")
        return DEFAULT_SETTINGS
    
    def get_user_settings_sync(self, user_id: str) -> Dict[str, Any]:
        """
        Synchronous version - returns cached settings or defaults.
        Use this when async is not available.
        """
        if user_id in self._cache:
            return self._cache[user_id]
        return DEFAULT_SETTINGS
    
    def invalidate_cache(self, user_id: str):
        """Remove user's settings from cache (call after settings update)."""
        if user_id in self._cache:
            del self._cache[user_id]
            logger.debug(f"Invalidated settings cache for user {user_id}")
    
    def update_cache(self, user_id: str, settings: Dict[str, Any]):
        """Update the cache with new settings."""
        self._cache[user_id] = settings
        logger.debug(f"Updated settings cache for user {user_id}")
    
    # Convenience methods for getting specific settings
    def get_voice_settings(self, user_id: str) -> Dict[str, Any]:
        """Get voice settings for a user."""
        settings = self.get_user_settings_sync(user_id)
        return settings.get("voice", DEFAULT_SETTINGS["voice"])
    
    def get_model_settings(self, user_id: str) -> Dict[str, Any]:
        """Get model settings for a user."""
        settings = self.get_user_settings_sync(user_id)
        return settings.get("models", DEFAULT_SETTINGS["models"])
    
    def get_storage_settings(self, user_id: str) -> Dict[str, Any]:
        """Get storage settings for a user."""
        settings = self.get_user_settings_sync(user_id)
        return settings.get("storage", DEFAULT_SETTINGS["storage"])


# Global settings service instance
settings_service = SettingsService()


async def get_settings_service() -> SettingsService:
    """Dependency to get settings service instance."""
    return settings_service
