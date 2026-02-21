"""Edge TTS Voice Synthesis for Jarvis AI Assistant.

Uses Microsoft Edge's neural text-to-speech voices - FREE and high quality!
No API key required.
"""

import base64
import asyncio
import io
from typing import Optional, List, Dict
import edge_tts
from config import EDGE_TTS_VOICE, EDGE_TTS_RATE, EDGE_TTS_PITCH, get_logger

logger = get_logger("edge_tts")


# Available voices (subset of the most natural sounding ones)
RECOMMENDED_VOICES = {
    # English (US)
    "en-US-GuyNeural": "Guy (US Male) - Natural, conversational",
    "en-US-JennyNeural": "Jenny (US Female) - Warm, friendly", 
    "en-US-AriaNeural": "Aria (US Female) - Professional",
    "en-US-DavisNeural": "Davis (US Male) - Calm, clear",
    "en-US-JasonNeural": "Jason (US Male) - Energetic",
    
    # English (UK) - Great for Jarvis!
    "en-GB-RyanNeural": "Ryan (UK Male) - British, sophisticated ⭐",
    "en-GB-SoniaNeural": "Sonia (UK Female) - British, warm",
    "en-GB-ThomasNeural": "Thomas (UK Male) - British, authoritative",
    
    # English (AU)
    "en-AU-WilliamNeural": "William (AU Male) - Australian",
    
    # Hindi
    "hi-IN-MadhurNeural": "Madhur (Hindi Male)",
    "hi-IN-SwaraNeural": "Swara (Hindi Female)",
}


class VoiceSynthesizer:
    """Handles text-to-speech using Edge TTS (Microsoft Edge neural voices)."""
    
    def __init__(self):
        self._enabled = True  # Always enabled - no API key needed!
        # Default values from config (used when no user settings provided)
        self._default_voice = EDGE_TTS_VOICE
        self._default_rate = EDGE_TTS_RATE
        self._default_pitch = EDGE_TTS_PITCH
        
        logger.info(f"✅ Edge TTS initialized with default voice: {self._default_voice}")
        logger.info(f"   Default Rate: {self._default_rate}, Pitch: {self._default_pitch}")
    
    @property
    def is_enabled(self) -> bool:
        return self._enabled
    
    async def _synthesize_async(
        self, 
        text: str, 
        voice: str = None,
        rate: str = None,
        pitch: str = None
    ) -> Optional[bytes]:
        """Async method to convert text to speech."""
        try:
            # Use provided settings or fall back to defaults
            voice = voice or self._default_voice
            rate = rate or self._default_rate
            pitch = pitch or self._default_pitch
            
            # Create communicate object with voice settings
            communicate = edge_tts.Communicate(
                text=text,
                voice=voice,
                rate=rate,
                pitch=pitch
            )
            
            # Collect audio chunks
            audio_chunks = []
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_chunks.append(chunk["data"])
            
            if audio_chunks:
                return b''.join(audio_chunks)
            return None
            
        except Exception as e:
            logger.error(f"Edge TTS Error: {e}")
            return None
    
    def synthesize(
        self, 
        text: str, 
        voice: str = None,
        rate: str = None,
        pitch: str = None,
        voice_settings: dict = None
    ) -> Optional[bytes]:
        """
        Convert text to speech audio (sync wrapper).
        
        Args:
            text: Text to synthesize
            voice: Voice ID (overrides voice_settings)
            rate: Speech rate like "+20%" (overrides voice_settings)
            pitch: Voice pitch like "+0Hz" (overrides voice_settings)
            voice_settings: Dict with 'voice', 'speed', 'pitch' keys from user settings
        """
        if not self._enabled:
            return None
        
        # Extract settings from voice_settings dict if provided
        if voice_settings:
            voice = voice or voice_settings.get("voice")
            rate = rate or voice_settings.get("speed")
            pitch = pitch or voice_settings.get("pitch")
        
        try:
            # Run async function in event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If we're already in an async context, create a new task
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(
                        asyncio.run, 
                        self._synthesize_async(text, voice, rate, pitch)
                    )
                    return future.result(timeout=30)
            else:
                return loop.run_until_complete(self._synthesize_async(text, voice, rate, pitch))
        except RuntimeError:
            # No event loop running, create one
            return asyncio.run(self._synthesize_async(text, voice, rate, pitch))
        except Exception as e:
            logger.error(f"Synthesize error: {e}")
            return None
    
    def synthesize_base64(
        self, 
        text: str, 
        voice: str = None,
        rate: str = None,
        pitch: str = None,
        voice_settings: dict = None
    ) -> Optional[str]:
        """
        Convert text to speech and return as base64 string.
        
        Args:
            text: Text to synthesize
            voice: Voice ID (overrides voice_settings)
            rate: Speech rate like "+20%" (overrides voice_settings)
            pitch: Voice pitch like "+0Hz" (overrides voice_settings)
            voice_settings: Dict with 'voice', 'speed', 'pitch' keys from user settings
        """
        audio_bytes = self.synthesize(text, voice, rate, pitch, voice_settings)
        if audio_bytes:
            return base64.b64encode(audio_bytes).decode('utf-8')
        return None
    
    def list_voices(self) -> List[Dict[str, str]]:
        """Get recommended voices."""
        return [
            {"voice_id": voice_id, "name": name}
            for voice_id, name in RECOMMENDED_VOICES.items()
        ]
    
    async def list_all_voices_async(self) -> List[Dict]:
        """Get all available Edge TTS voices (async)."""
        try:
            voices = await edge_tts.list_voices()
            return [
                {
                    "voice_id": v["ShortName"],
                    "name": v["FriendlyName"],
                    "gender": v["Gender"],
                    "locale": v["Locale"]
                }
                for v in voices
            ]
        except Exception as e:
            logger.error(f"Error listing voices: {e}")
            return []
    
    def list_all_voices(self) -> List[Dict]:
        """Get all available Edge TTS voices (sync wrapper)."""
        try:
            return asyncio.run(self.list_all_voices_async())
        except Exception:
            return []


# Global instance
voice_synthesizer = VoiceSynthesizer()
