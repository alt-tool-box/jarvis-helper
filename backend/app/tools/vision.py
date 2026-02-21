"""Image analysis tool using Ollama vision models."""

import base64
import httpx
from config import OLLAMA_BASE_URL, VISION_MODEL, get_logger

# Setup logger
logger = get_logger("vision")


class ImageAnalyzer:
    """Analyze images using Ollama vision models."""
    
    def __init__(self):
        self.model = VISION_MODEL
        self.base_url = OLLAMA_BASE_URL
    
    async def analyze(self, image_base64: str, prompt: str = None) -> str:
        """
        Analyze an image and return description.
        
        Args:
            image_base64: Base64 encoded image data
            prompt: Optional custom prompt for analysis
        
        Returns:
            Analysis result as string
        """
        # Only use default prompt if none provided
        if not prompt or not prompt.strip():
            prompt = "Describe this image in detail. What do you see? Include relevant observations."
        
        logger.info(f"Image analysis prompt: {prompt}")
        
        try:
            # Remove data URL prefix if present
            if ',' in image_base64:
                image_base64 = image_base64.split(',')[1]
            
            logger.info(f"Analyzing image with {self.model}...")
            
            # Use streaming for faster perceived response
            result_text = ""
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    'POST',
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "images": [image_base64],
                        "stream": True,
                        "options": {
                            "temperature": 0.5,
                            "num_predict": 300,  # Shorter responses
                            "num_ctx": 2048,
                        }
                    },
                    timeout=120.0
                ) as response:
                    if response.status_code != 200:
                        error_msg = f"Vision API error: {response.status_code}"
                        logger.error(error_msg)
                        return f"❌ {error_msg}. Make sure '{self.model}' model is installed with: `ollama pull {self.model}`"
                    
                    async for line in response.aiter_lines():
                        if line:
                            try:
                                import json
                                data = json.loads(line)
                                if 'response' in data:
                                    result_text += data['response']
                                if data.get('done', False):
                                    break
                            except:
                                continue
            
            logger.info(f"Analysis complete: {len(result_text)} chars")
            
            return result_text if result_text else "Unable to analyze image."
                    
        except httpx.TimeoutException:
            logger.error("Image analysis timed out")
            return "❌ Image analysis timed out. Try a smaller image or simpler prompt."
        except httpx.ConnectError:
            logger.error("Cannot connect to Ollama")
            return "❌ Cannot connect to Ollama. Make sure it's running: `ollama serve`"
        except Exception as e:
            logger.error(f"Error analyzing image: {e}")
            return f"❌ Error analyzing image: {str(e)}"
    
    def analyze_sync(self, image_base64: str, prompt: str = None) -> str:
        """Synchronous version of analyze."""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, self.analyze(image_base64, prompt))
                    return future.result()
            return loop.run_until_complete(self.analyze(image_base64, prompt))
        except RuntimeError:
            return asyncio.run(self.analyze(image_base64, prompt))
    
    def check_model(self) -> bool:
        """Check if vision model is available."""
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=5.0)
            if response.status_code == 200:
                models = response.json().get("models", [])
                model_names = [m.get("name", "").split(":")[0] for m in models]
                available = self.model.split(":")[0] in model_names
                if not available:
                    logger.warning(f"Model '{self.model}' not found. Install with: ollama pull {self.model}")
                return available
        except Exception as e:
            logger.error(f"Check model error: {e}")
        return False


# Singleton instance
image_analyzer = ImageAnalyzer()
