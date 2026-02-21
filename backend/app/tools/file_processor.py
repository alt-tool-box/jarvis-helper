"""File processing tools for analyzing various document types."""

import base64
import io
import tempfile
import os
import traceback
from typing import Optional
from config import OLLAMA_BASE_URL, OLLAMA_MODEL, VERBOSE, get_logger, WHISPER_MODEL

# Setup logger
logger = get_logger("file_processor")

# Lazy imports to avoid errors if libraries aren't installed
def get_pdf_text(pdf_bytes: bytes) -> str:
    """Extract text from PDF bytes using PyMuPDF (fitz)."""
    try:
        import fitz  # PyMuPDF
        
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text_parts = []
        
        for page_num, page in enumerate(doc, 1):
            text = page.get_text()
            if text.strip():
                text_parts.append(f"--- Page {page_num} ---\n{text}")
        
        doc.close()
        return "\n\n".join(text_parts) if text_parts else "No text found in PDF."
        
    except ImportError:
        return "❌ PyMuPDF not installed. Run: pip install PyMuPDF"
    except Exception as e:
        return f"❌ Error reading PDF: {str(e)}"


def get_pptx_text(pptx_bytes: bytes) -> str:
    """Extract text from PowerPoint bytes using python-pptx."""
    try:
        from pptx import Presentation
        
        logger.info(f"Loading presentation ({len(pptx_bytes) / 1024:.1f}KB)")
        
        # python-pptx needs a file-like object
        pptx_stream = io.BytesIO(pptx_bytes)
        prs = Presentation(pptx_stream)
        
        total_slides = len(prs.slides)
        logger.info(f"Found {total_slides} slides, extracting text...")
        
        text_parts = []
        for slide_num, slide in enumerate(prs.slides, 1):
            slide_texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_texts.append(shape.text)
            
            if slide_texts:
                text_parts.append(f"--- Slide {slide_num} ---\n" + "\n".join(slide_texts))
            
            # Progress logging for large presentations
            if slide_num % 10 == 0:
                logger.debug(f"Processed {slide_num}/{total_slides} slides")
        
        logger.info(f"Extraction complete: {len(text_parts)} slides with text")
        return "\n\n".join(text_parts) if text_parts else "No text found in presentation."
        
    except ImportError:
        logger.error("python-pptx not installed")
        return "❌ python-pptx not installed. Run: pip install python-pptx"
    except Exception as e:
        logger.error(f"Error reading PowerPoint: {e}")
        logger.debug(traceback.format_exc())
        return f"❌ Error reading PowerPoint: {str(e)}"


def get_markdown_text(md_bytes: bytes) -> str:
    """Extract and parse markdown content."""
    try:
        text = md_bytes.decode('utf-8')
        return text if text.strip() else "No content found in markdown file."
    except UnicodeDecodeError:
        try:
            text = md_bytes.decode('latin-1')
            return text if text.strip() else "No content found in markdown file."
        except Exception as e:
            return f"❌ Error reading markdown: {str(e)}"


# Cached Whisper model (loads once)
_whisper_model = None

def preload_whisper_model():
    """Pre-load Whisper model at startup for instant transcription."""
    global _whisper_model
    try:
        import whisper
        if _whisper_model is None:
            logger.info("Loading Python Whisper model 'tiny' (39MB, one-time load)...")
            _whisper_model = whisper.load_model("tiny")
            logger.info("✅ Whisper model loaded and cached")
        return True
    except ImportError:
        logger.warning("⚠️  openai-whisper not installed. Run: pip install openai-whisper")
        return False
    except Exception as e:
        logger.error(f"Failed to load Whisper: {e}")
        return False


def transcribe_audio(audio_bytes: bytes, filename: str = "audio.wav") -> str:
    """Transcribe audio using cached Python Whisper model."""
    global _whisper_model
    
    try:
        import whisper
        
        # Use cached model or load if not cached
        if _whisper_model is None:
            logger.info("Loading Whisper model (first use)...")
            _whisper_model = whisper.load_model("tiny")
        
        # Save audio to temp file (Whisper needs file path)
        suffix = os.path.splitext(filename)[1] if filename else ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name
        
        try:
            logger.info(f"Transcribing audio ({len(audio_bytes) / 1024:.1f}KB)...")
            result = _whisper_model.transcribe(tmp_path)
            text = result["text"].strip()
            logger.info(f"✅ Transcription complete: {len(text)} chars")
            return text if text else "No speech detected in audio."
        finally:
            os.unlink(tmp_path)
            
    except ImportError:
        return "❌ Whisper not available. Install with: pip install openai-whisper"
    except Exception as e:
        logger.error(f"Transcription error: {e}")
        return f"❌ Transcription error: {str(e)}"


class FileProcessor:
    """Process various file types for analysis."""
    
    SUPPORTED_TYPES = {
        'pdf': ['application/pdf'],
        'pptx': ['application/vnd.openxmlformats-officedocument.presentationml.presentation', 
                 'application/vnd.ms-powerpoint'],
        'markdown': ['text/markdown', 'text/x-markdown', 'text/plain'],
        'image': ['image/jpeg', 'image/png', 'image/gif', 'image/webp'],
        'audio': ['audio/mpeg', 'audio/wav', 'audio/ogg', 'audio/webm', 'audio/mp4', 'audio/x-m4a']
    }
    
    def __init__(self):
        self.verbose = VERBOSE
    
    def decode_base64_file(self, data: str) -> tuple[bytes, str]:
        """Decode a base64 data URL and return (bytes, mime_type)."""
        if ',' in data:
            header, encoded = data.split(',', 1)
            # Extract mime type from data:mime_type;base64,...
            mime_type = header.split(':')[1].split(';')[0] if ':' in header else 'application/octet-stream'
        else:
            encoded = data
            mime_type = 'application/octet-stream'
        
        return base64.b64decode(encoded), mime_type
    
    def detect_file_type(self, mime_type: str, filename: str = "") -> str:
        """Detect file type from mime type or filename."""
        mime_lower = mime_type.lower()
        
        # Check by mime type
        for file_type, mimes in self.SUPPORTED_TYPES.items():
            if any(m in mime_lower for m in mimes):
                return file_type
        
        # Check by extension
        if filename:
            ext = os.path.splitext(filename)[1].lower()
            ext_map = {
                '.pdf': 'pdf',
                '.pptx': 'pptx',
                '.ppt': 'pptx',
                '.md': 'markdown',
                '.markdown': 'markdown',
                '.jpg': 'image',
                '.jpeg': 'image',
                '.png': 'image',
                '.gif': 'image',
                '.webp': 'image',
                '.mp3': 'audio',
                '.wav': 'audio',
                '.ogg': 'audio',
                '.m4a': 'audio',
                '.webm': 'audio',
            }
            if ext in ext_map:
                return ext_map[ext]
        
        return 'unknown'
    
    async def process_file(self, file_data: str, filename: str = "", prompt: Optional[str] = None) -> dict:
        """
        Process a file and return analysis result.
        
        Args:
            file_data: Base64 encoded file data (with or without data URL prefix)
            filename: Original filename for type detection
            prompt: Optional custom prompt for analysis
            
        Returns:
            dict with 'type', 'content', 'analysis' keys
        """
        try:
            file_bytes, mime_type = self.decode_base64_file(file_data)
            file_type = self.detect_file_type(mime_type, filename)
            
            logger.info(f"Processing {file_type} file ({len(file_bytes) / 1024:.1f}KB)")
            
            if file_type == 'pdf':
                content = get_pdf_text(file_bytes)
                analysis = await self._analyze_document(content, "PDF document", prompt)
                return {'type': 'pdf', 'content': content, 'analysis': analysis}
            
            elif file_type == 'pptx':
                content = get_pptx_text(file_bytes)
                analysis = await self._analyze_document(content, "PowerPoint presentation", prompt)
                return {'type': 'pptx', 'content': content, 'analysis': analysis}
            
            elif file_type == 'markdown':
                content = get_markdown_text(file_bytes)
                analysis = await self._analyze_document(content, "Markdown document", prompt)
                return {'type': 'markdown', 'content': content, 'analysis': analysis}
            
            elif file_type == 'audio':
                content = transcribe_audio(file_bytes, filename)
                analysis = await self._analyze_document(content, "audio transcription", prompt)
                return {'type': 'audio', 'content': content, 'analysis': analysis}
            
            elif file_type == 'image':
                # Images are handled by the existing image analyzer
                return {'type': 'image', 'content': None, 'analysis': None, 'raw_data': file_data}
            
            else:
                return {
                    'type': 'unknown',
                    'content': None,
                    'analysis': f"❌ Unsupported file type: {mime_type}. Supported types: PDF, PPTX, Markdown, Images, Audio"
                }
                
        except Exception as e:
            logger.error(f"Error processing file: {e}")
            logger.debug(traceback.format_exc())
            return {
                'type': 'error',
                'content': None,
                'analysis': f"❌ Error processing file: {str(e)}"
            }
    
    async def _analyze_document(self, content: str, doc_type: str, prompt: Optional[str] = None) -> str:
        """Use LLM to analyze extracted document content."""
        import httpx
        
        if content.startswith("❌"):
            return content
        
        logger.info(f"Starting LLM analysis of {doc_type} ({len(content)} chars)")
        
        # Truncate very long content (increased to 16K for better context)
        max_chars = 16000
        if len(content) > max_chars:
            logger.info(f"Truncating content from {len(content)} to {max_chars} chars")
            content = content[:max_chars] + f"\n\n[... truncated {len(content) - max_chars} characters ...]"
        
        analysis_prompt = prompt or f"Please analyze this {doc_type} and provide a helpful summary with key points. Use emojis to make it friendly!"
        
        full_prompt = f"""You are Jarvis, a friendly AI assistant. Analyze this {doc_type}:

---
{content}
---

{analysis_prompt}"""

        try:
            # Extended timeout for large documents (5 minutes)
            async with httpx.AsyncClient(timeout=300.0) as client:
                result_text = ""
                async with client.stream(
                    'POST',
                    f"{OLLAMA_BASE_URL}/api/generate",
                    json={
                        "model": OLLAMA_MODEL,
                        "prompt": full_prompt,
                        "stream": True,
                        "options": {
                            "temperature": 0.5,
                            "num_predict": 2048,  # Allow longer responses
                            "num_ctx": 8192,      # Larger context window
                        }
                    }
                ) as response:
                    if response.status_code != 200:
                        return f"❌ LLM API error: {response.status_code}"
                    
                    import json
                    async for line in response.aiter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                if 'response' in data:
                                    result_text += data['response']
                                if data.get('done', False):
                                    break
                            except:
                                continue
                
                logger.info(f"Analysis complete: {len(result_text)} chars response")
                return result_text if result_text else "Unable to analyze document."
                
        except Exception as e:
            logger.error(f"Error analyzing document: {e}")
            logger.debug(traceback.format_exc())
            return f"❌ Error analyzing document: {str(e)}"


# Singleton instance
file_processor = FileProcessor()
