"""Settings API routes."""

from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database.connection import get_database
from app.database.settings_service import settings_service
from app.database.models import (
    Settings, SettingsUpdate, SettingsResponse,
    VoiceSettings, AppearanceSettings, ModelSettings,
    ServerSettings, StorageSettings
)
from app.auth.jwt import get_current_user
from config import get_logger

logger = get_logger("settings")

router = APIRouter(prefix="/api/settings", tags=["settings"])


def settings_to_response(settings: dict) -> SettingsResponse:
    """Convert database settings document to response model."""
    return SettingsResponse(
        id=str(settings["_id"]),
        user_id=settings["user_id"],
        voice=VoiceSettings(**settings.get("voice", {})),
        appearance=AppearanceSettings(**settings.get("appearance", {})),
        models=ModelSettings(**settings.get("models", {})),
        server=ServerSettings(**settings.get("server", {})),
        storage=StorageSettings(**settings.get("storage", {})),
        created_at=settings.get("created_at", datetime.utcnow()),
        updated_at=settings.get("updated_at", datetime.utcnow()),
    )


def get_default_settings(user_id: str) -> dict:
    """Get default settings for a new user."""
    now = datetime.utcnow()
    return {
        "user_id": user_id,
        "voice": VoiceSettings().model_dump(),
        "appearance": AppearanceSettings().model_dump(),
        "models": ModelSettings().model_dump(),
        "server": ServerSettings().model_dump(),
        "storage": StorageSettings().model_dump(),
        "created_at": now,
        "updated_at": now,
    }


@router.get("", response_model=SettingsResponse)
async def get_settings(
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Get current user's settings. Creates default settings if none exist."""
    try:
        user_id = current_user["user_id"]
        settings = await db.settings.find_one({"user_id": user_id})
        
        if not settings:
            # Create default settings for new user
            logger.info(f"Creating default settings for user: {user_id}")
            default_settings = get_default_settings(user_id)
            result = await db.settings.insert_one(default_settings)
            default_settings["_id"] = result.inserted_id
            settings = default_settings
        
        # Auto-sync avatar_url to users collection if exists in settings but missing in users
        # This ensures social features (connections list, chat) can display avatars
        appearance = settings.get("appearance", {})
        if appearance.get("avatar_url"):
            from bson import ObjectId
            user = await db.users.find_one({"_id": ObjectId(user_id)}, {"avatar_url": 1})
            if not user or not user.get("avatar_url"):
                sync_data = {"avatar_url": appearance["avatar_url"]}
                if appearance.get("display_name"):
                    sync_data["full_name"] = appearance["display_name"]
                if appearance.get("bio"):
                    sync_data["bio"] = appearance["bio"]
                await db.users.update_one(
                    {"_id": ObjectId(user_id)},
                    {"$set": sync_data}
                )
                logger.info(f"Auto-synced avatar_url to users collection for user: {user_id}")
        
        return settings_to_response(settings)
    
    except Exception as e:
        logger.error(f"Error fetching settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch settings: {str(e)}"
        )


@router.put("", response_model=SettingsResponse)
async def update_settings(
    settings_update: SettingsUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Update current user's settings."""
    try:
        user_id = current_user["user_id"]
        
        # Get existing settings first to merge
        existing = await db.settings.find_one({"user_id": user_id})
        if not existing:
            existing = get_default_settings(user_id)
        
        # Build update dict by merging existing with new values
        update_data = {"updated_at": datetime.utcnow()}
        
        if settings_update.voice:
            # Merge voice settings
            existing_voice = existing.get("voice", {})
            new_voice = settings_update.voice.model_dump(exclude_none=True)
            update_data["voice"] = {**existing_voice, **new_voice}
        
        if settings_update.appearance:
            # Merge appearance settings (preserves avatar_url, display_name, bio)
            existing_appearance = existing.get("appearance", {})
            new_appearance = settings_update.appearance.model_dump(exclude_none=True)
            merged_appearance = {**existing_appearance, **new_appearance}
            update_data["appearance"] = merged_appearance
            
            # Always sync profile fields to users collection for social features
            # This ensures avatar_url is available when querying connections
            user_profile_updates = {}
            
            # Sync avatar_url (from new or existing)
            if merged_appearance.get("avatar_url"):
                user_profile_updates["avatar_url"] = merged_appearance["avatar_url"]
            
            # Sync display_name as full_name
            if merged_appearance.get("display_name"):
                user_profile_updates["full_name"] = merged_appearance["display_name"]
            
            # Sync bio
            if merged_appearance.get("bio"):
                user_profile_updates["bio"] = merged_appearance["bio"]
            
            if user_profile_updates:
                from bson import ObjectId
                await db.users.update_one(
                    {"_id": ObjectId(user_id)},
                    {"$set": user_profile_updates}
                )
                logger.info(f"User profile synced to users collection: {user_id}, fields: {list(user_profile_updates.keys())}")
        
        if settings_update.models:
            existing_models = existing.get("models", {})
            new_models = settings_update.models.model_dump(exclude_none=True)
            update_data["models"] = {**existing_models, **new_models}
        
        if settings_update.server:
            existing_server = existing.get("server", {})
            new_server = settings_update.server.model_dump(exclude_none=True)
            update_data["server"] = {**existing_server, **new_server}
        
        if settings_update.storage:
            existing_storage = existing.get("storage", {})
            new_storage = settings_update.storage.model_dump(exclude_none=True)
            update_data["storage"] = {**existing_storage, **new_storage}
        
        # Upsert settings
        result = await db.settings.find_one_and_update(
            {"user_id": user_id},
            {"$set": update_data},
            upsert=True,
            return_document=True,
        )
        
        if not result:
            # Create new settings if update returned nothing
            default_settings = get_default_settings(user_id)
            default_settings.update(update_data)
            insert_result = await db.settings.insert_one(default_settings)
            default_settings["_id"] = insert_result.inserted_id
            result = default_settings
        
        # Invalidate cache so new settings are used
        settings_service.update_cache(user_id, result)
        
        logger.info(f"Settings updated for user: {user_id}")
        return settings_to_response(result)
    
    except Exception as e:
        logger.error(f"Error updating settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update settings: {str(e)}"
        )


@router.patch("/voice", response_model=SettingsResponse)
async def update_voice_settings(
    voice_settings: VoiceSettings,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Update only voice settings."""
    try:
        user_id = current_user["user_id"]
        result = await db.settings.find_one_and_update(
            {"user_id": user_id},
            {
                "$set": {
                    "voice": voice_settings.model_dump(),
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
            return_document=True,
        )
        
        if not result:
            default_settings = get_default_settings(user_id)
            default_settings["voice"] = voice_settings.model_dump()
            insert_result = await db.settings.insert_one(default_settings)
            default_settings["_id"] = insert_result.inserted_id
            result = default_settings
        
        # Update cache with new settings
        settings_service.update_cache(user_id, result)
        
        logger.info(f"Voice settings updated for user: {user_id}")
        return settings_to_response(result)
    
    except Exception as e:
        logger.error(f"Error updating voice settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update voice settings: {str(e)}"
        )


@router.patch("/models", response_model=SettingsResponse)
async def update_model_settings(
    model_settings: ModelSettings,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Update only model settings."""
    try:
        user_id = current_user["user_id"]
        result = await db.settings.find_one_and_update(
            {"user_id": user_id},
            {
                "$set": {
                    "models": model_settings.model_dump(),
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
            return_document=True,
        )
        
        if not result:
            default_settings = get_default_settings(user_id)
            default_settings["models"] = model_settings.model_dump()
            insert_result = await db.settings.insert_one(default_settings)
            default_settings["_id"] = insert_result.inserted_id
            result = default_settings
        
        # Update cache with new settings
        settings_service.update_cache(user_id, result)
        
        logger.info(f"Model settings updated for user: {user_id}")
        return settings_to_response(result)
    
    except Exception as e:
        logger.error(f"Error updating model settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update model settings: {str(e)}"
        )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def reset_settings(
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Reset settings to default values."""
    try:
        user_id = current_user["user_id"]
        await db.settings.delete_one({"user_id": user_id})
        # Invalidate cache so default settings are used
        settings_service.invalidate_cache(user_id)
        logger.info(f"Settings reset for user: {user_id}")
    except Exception as e:
        logger.error(f"Error resetting settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset settings: {str(e)}"
        )


# =====================
# Available Options Endpoints
# =====================

@router.get("/voices")
async def get_available_voices():
    """Get list of available TTS voices."""
    return {
        "voices": [
            {"id": "en-GB-RyanNeural", "name": "Ryan (British Male)", "lang": "en-GB", "flag": "🇬🇧"},
            {"id": "en-GB-SoniaNeural", "name": "Sonia (British Female)", "lang": "en-GB", "flag": "🇬🇧"},
            {"id": "en-GB-ThomasNeural", "name": "Thomas (British Male)", "lang": "en-GB", "flag": "🇬🇧"},
            {"id": "en-US-GuyNeural", "name": "Guy (US Male)", "lang": "en-US", "flag": "🇺🇸"},
            {"id": "en-US-JennyNeural", "name": "Jenny (US Female)", "lang": "en-US", "flag": "🇺🇸"},
            {"id": "en-US-AriaNeural", "name": "Aria (US Female)", "lang": "en-US", "flag": "🇺🇸"},
            {"id": "en-AU-WilliamNeural", "name": "William (Australian)", "lang": "en-AU", "flag": "🇦🇺"},
            {"id": "en-AU-NatashaNeural", "name": "Natasha (Australian)", "lang": "en-AU", "flag": "🇦🇺"},
            {"id": "hi-IN-MadhurNeural", "name": "Madhur (Hindi Male)", "lang": "hi-IN", "flag": "🇮🇳"},
            {"id": "hi-IN-SwaraNeural", "name": "Swara (Hindi Female)", "lang": "hi-IN", "flag": "🇮🇳"},
        ]
    }


@router.get("/models/ollama")
async def get_available_ollama_models():
    """Get list of recommended Ollama models."""
    return {
        "models": [
            {"id": "deepseek-r1:14b", "name": "DeepSeek R1 14B", "category": "reasoning", "size": "14B"},
            {"id": "llama3.2:3b", "name": "Llama 3.2 3B", "category": "fast", "size": "3B"},
            {"id": "llama3.1:8b", "name": "Llama 3.1 8B", "category": "balanced", "size": "8B"},
            {"id": "qwen2.5:3b", "name": "Qwen 2.5 3B", "category": "fast", "size": "3B"},
            {"id": "qwen2.5:14b", "name": "Qwen 2.5 14B", "category": "reasoning", "size": "14B"},
            {"id": "mistral:7b-instruct", "name": "Mistral 7B Instruct", "category": "balanced", "size": "7B"},
            {"id": "gemma2:9b", "name": "Gemma 2 9B", "category": "balanced", "size": "9B"},
            {"id": "phi3:14b", "name": "Phi 3 14B", "category": "reasoning", "size": "14B"},
        ]
    }


@router.get("/models/vision")
async def get_available_vision_models():
    """Get list of available vision models."""
    return {
        "models": [
            {"id": "moondream", "name": "Moondream", "size": "small", "speed": "fast"},
            {"id": "llava:7b", "name": "LLaVA 7B", "size": "medium", "speed": "balanced"},
            {"id": "llava:7b-v1.6", "name": "LLaVA 7B v1.6", "size": "medium", "speed": "balanced"},
            {"id": "bakllava", "name": "BakLLaVA", "size": "medium", "speed": "balanced"},
        ]
    }


@router.get("/models/image")
async def get_available_image_models():
    """Get list of available image generation models."""
    return {
        "models": [
            {"id": "stabilityai/sdxl-turbo", "name": "SDXL Turbo", "quality": "high", "speed": "fast"},
            {"id": "stabilityai/sd-turbo", "name": "SD Turbo", "quality": "medium", "speed": "fastest"},
            {"id": "stabilityai/stable-diffusion-xl-base-1.0", "name": "SDXL Base 1.0", "quality": "highest", "speed": "slow"},
        ]
    }


@router.get("/models/whisper")
async def get_available_whisper_models():
    """Get list of available Whisper transcription models."""
    return {
        "models": [
            {"id": "tiny", "name": "Tiny", "size": "39MB", "speed": "fastest", "accuracy": "basic"},
            {"id": "base", "name": "Base", "size": "140MB", "speed": "fast", "accuracy": "good"},
            {"id": "small", "name": "Small", "size": "460MB", "speed": "medium", "accuracy": "better"},
            {"id": "medium", "name": "Medium", "size": "1.5GB", "speed": "slow", "accuracy": "great"},
            {"id": "large", "name": "Large", "size": "2.9GB", "speed": "slowest", "accuracy": "best"},
        ]
    }
