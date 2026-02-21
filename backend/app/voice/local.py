"""Local voice processing using pyttsx3 and speech_recognition."""

import threading
from typing import Optional, Callable

try:
    import speech_recognition as sr
    import pyttsx3
    VOICE_AVAILABLE = True
except ImportError:
    VOICE_AVAILABLE = False


class LocalVoiceProcessor:
    """Handles local voice input and output."""
    
    def __init__(self):
        self._recognizer = None
        self._tts_engine = None
        self._is_listening = False
    
    @property
    def tts_engine(self):
        """Lazy load TTS engine."""
        if not VOICE_AVAILABLE:
            return None
        if self._tts_engine is None:
            self._tts_engine = pyttsx3.init()
            self._tts_engine.setProperty('rate', 180)
            self._tts_engine.setProperty('volume', 0.9)
        return self._tts_engine
    
    def speak(self, text: str):
        """Convert text to speech and play it."""
        if self.tts_engine:
            try:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            except Exception as e:
                print(f"TTS Error: {e}")
    
    def speak_async(self, text: str):
        """Speak text asynchronously."""
        thread = threading.Thread(target=self.speak, args=(text,))
        thread.daemon = True
        thread.start()
    
    def listen(self, timeout: int = 5) -> Optional[str]:
        """Listen for voice input and convert to text."""
        if not VOICE_AVAILABLE:
            return None
            
        if self._recognizer is None:
            self._recognizer = sr.Recognizer()
        
        try:
            with sr.Microphone() as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self._recognizer.listen(source, timeout=timeout)
                return self._recognizer.recognize_google(audio)
        except Exception:
            return None


# Global instance
local_voice = LocalVoiceProcessor()
