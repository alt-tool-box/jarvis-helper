"""ElevenLabs Voice Synthesis for Jarvis AI Assistant."""

import base64
from typing import Optional
from elevenlabs import ElevenLabs, VoiceSettings
from config import (
    ELEVENLABS_API_KEY,
    ELEVENLABS_VOICE_ID,
    ELEVENLABS_MODEL,
    ELEVENLABS_SPEED,
)


class VoiceSynthesizer:
    """Handles text-to-speech using ElevenLabs."""
    
    def __init__(self):
        self._client = None
        self._enabled = bool(ELEVENLABS_API_KEY)
        
        if not self._enabled:
            print("⚠️  ElevenLabs API key not set - using browser TTS fallback")
        
    @property
    def client(self) -> Optional[ElevenLabs]:
        """Lazy load ElevenLabs client."""
        if self._client is None and self._enabled:
            self._client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
        return self._client
    
    @property
    def is_enabled(self) -> bool:
        return self._enabled
    
    def synthesize(self, text: str, voice_id: str = None) -> Optional[bytes]:
        """Convert text to speech audio."""
        if not self._enabled or not self.client:
            return None
        
        try:
            audio_generator = self.client.text_to_speech.convert(
                text=text,
                voice_id=voice_id or ELEVENLABS_VOICE_ID,
                model_id=ELEVENLABS_MODEL,
                voice_settings=VoiceSettings(
                    stability=0.5,
                    similarity_boost=0.75,
                    style=0.0,
                    use_speaker_boost=True,
                    speed=ELEVENLABS_SPEED,  # 0.25 (slow) to 4.0 (fast), 1.0 = normal
                )
            )
            
            audio_chunks = []
            for chunk in audio_generator:
                audio_chunks.append(chunk)
            
            return b''.join(audio_chunks)
            
        except Exception as e:
            print(f"[ElevenLabs] Error: {e}")
            return None
    
    def synthesize_base64(self, text: str, voice_id: str = None) -> Optional[str]:
        """Convert text to speech and return as base64 string."""
        audio_bytes = self.synthesize(text, voice_id)
        if audio_bytes:
            return base64.b64encode(audio_bytes).decode('utf-8')
        return None
    
    def list_voices(self) -> list:
        """Get available voices."""
        if not self._enabled or not self.client:
            return []
        
        try:
            response = self.client.voices.get_all()
            return [
                {"voice_id": v.voice_id, "name": v.name}
                for v in response.voices
            ]
        except Exception:
            return []


# Global instance
voice_synthesizer = VoiceSynthesizer()
