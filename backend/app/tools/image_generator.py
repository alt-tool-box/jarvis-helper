"""Image generation tool using Stable Diffusion (local)."""

import base64
import io
import torch
from typing import Optional
from config import (
    get_logger,
    IMAGE_MODEL,
    IMAGE_WIDTH,
    IMAGE_HEIGHT,
    IMAGE_STEPS,
)

logger = get_logger("image_generator")

# Cached pipeline (loads once)
_pipeline = None
_device = None


def get_device():
    """Detect best available device."""
    global _device
    if _device is None:
        if torch.cuda.is_available():
            _device = "cuda"
        elif torch.backends.mps.is_available():
            _device = "mps"  # Apple Silicon
        else:
            _device = "cpu"
        logger.info(f"Image generation device: {_device}")
    return _device


def get_pipeline():
    """Get or create the image generation pipeline (cached)."""
    global _pipeline
    
    if _pipeline is not None:
        return _pipeline
    
    try:
        from diffusers import AutoPipelineForText2Image
        
        device = get_device()
        logger.info(f"Loading image model '{IMAGE_MODEL}' on {device}...")
        logger.info("(First load downloads ~2.5GB, subsequent loads are instant)")
        
        # Use float16 for GPU/MPS, float32 for CPU
        dtype = torch.float16 if device != "cpu" else torch.float32
        
        _pipeline = AutoPipelineForText2Image.from_pretrained(
            IMAGE_MODEL,
            torch_dtype=dtype,
            variant="fp16" if device != "cpu" else None,
        )
        
        _pipeline = _pipeline.to(device)
        
        # Optimizations
        if device == "cuda":
            _pipeline.enable_attention_slicing()
        
        logger.info(f"✅ Image model loaded successfully on {device}")
        return _pipeline
        
    except ImportError as e:
        logger.error(f"diffusers not installed: {e}")
        logger.error("Run: pip install diffusers transformers accelerate")
        return None
    except Exception as e:
        logger.error(f"Failed to load image model: {e}")
        return None


async def generate_image(
    prompt: str,
    negative_prompt: str = "blurry, low quality, distorted, ugly, deformed, bad anatomy, watermark, text",
    width: int = None,
    height: int = None,
    steps: int = None,
    guidance_scale: float = 0.0,  # SDXL-Turbo works best with 0-2
) -> dict:
    """
    Generate an image from a text prompt.
    
    Args:
        prompt: Text description of the image to generate
        negative_prompt: Things to avoid in the image
        width: Image width (default: 512)
        height: Image height (default: 512)
        steps: Number of inference steps (default: 4 for SD-Turbo)
        guidance_scale: How closely to follow the prompt (0 for SD-Turbo)
    
    Returns:
        dict with 'image' (base64), 'status', 'prompt'
    """
    width = width or IMAGE_WIDTH
    height = height or IMAGE_HEIGHT
    steps = steps or IMAGE_STEPS
    
    try:
        pipeline = get_pipeline()
        
        if pipeline is None:
            return {
                "status": "error",
                "message": "Image generation not available. Install: pip install diffusers transformers accelerate",
                "prompt": prompt
            }
        
        logger.info(f"Generating image: '{prompt[:50]}...' ({width}x{height}, {steps} steps)")
        
        # Generate image
        result = pipeline(
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            num_inference_steps=steps,
            guidance_scale=guidance_scale,
        )
        
        image = result.images[0]
        
        # Convert to base64
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        
        logger.info(f"✅ Image generated successfully ({len(image_base64) // 1024}KB)")
        
        return {
            "status": "success",
            "image": image_base64,
            "prompt": prompt,
            "width": width,
            "height": height,
        }
        
    except torch.cuda.OutOfMemoryError:
        logger.error("GPU out of memory! Try reducing image size.")
        return {
            "status": "error",
            "message": "GPU out of memory. Try a smaller image size.",
            "prompt": prompt
        }
    except Exception as e:
        logger.error(f"Image generation failed: {e}")
        return {
            "status": "error",
            "message": str(e),
            "prompt": prompt
        }


def check_available() -> bool:
    """Check if image generation is available."""
    try:
        import diffusers
        return True
    except ImportError:
        return False


class ImageGenerator:
    """Image generator singleton."""
    
    def __init__(self):
        self._available = None
    
    def is_available(self) -> bool:
        """Check if image generation is available."""
        if self._available is None:
            self._available = check_available()
        return self._available
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = None,
        width: int = None,
        height: int = None,
        steps: int = None,
        model_settings: dict = None,
    ) -> dict:
        """
        Generate an image from a text prompt.
        
        Args:
            prompt: Text description of the image
            negative_prompt: Things to avoid in the image
            width: Image width (uses model_settings or config default)
            height: Image height (uses model_settings or config default)
            steps: Inference steps (uses model_settings or config default)
            model_settings: Dict with 'image_width', 'image_height', 'image_steps' keys
        """
        # Extract settings from model_settings if provided
        if model_settings:
            width = width or model_settings.get("image_width", IMAGE_WIDTH)
            height = height or model_settings.get("image_height", IMAGE_HEIGHT)
            steps = steps or model_settings.get("image_steps", IMAGE_STEPS)
        
        return await generate_image(
            prompt=prompt,
            negative_prompt=negative_prompt or "blurry, low quality, distorted, ugly, deformed, bad anatomy, watermark",
            width=width,
            height=height,
            steps=steps,
        )


# Singleton instance
image_generator = ImageGenerator()
