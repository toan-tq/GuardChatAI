"""
Vision Service - Image to Text using Qwen3-VL
Converts images to text descriptions using Ollama's vision model
Uses HTTP connection pooling for better performance
"""

import asyncio
import base64
from pathlib import Path
from typing import Dict, Any
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from backend.config import OLLAMA_BASE_URL, VISION_MODEL, VISION_TEMPERATURE, DEFAULT_VISION_PROMPT, VISION_KEEP_ALIVE, LLM_MODEL
from backend.services.state import get_state_manager


class VisionService:
    """
    Service to analyze images using Qwen3-VL multimodal model.
    Converts images to detailed text descriptions for indexing.
    """

    def __init__(self):
        self.base_url = OLLAMA_BASE_URL
        self.model = VISION_MODEL
        self.temperature = VISION_TEMPERATURE

        # Setup HTTP connection pooling
        self._session = requests.Session()
        adapter = HTTPAdapter(
            pool_connections=5,
            pool_maxsize=10,
            max_retries=Retry(total=2, backoff_factor=0.5, status_forcelist=[502, 503, 504])
        )
        self._session.mount('http://', adapter)
        self._session.mount('https://', adapter)

    def encode_image_to_base64(self, image_path: str) -> str:
        """Encode image file to base64 string"""
        with open(image_path, 'rb') as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    async def unload_text_llm(self):
        """
        Unload text LLM before loading vision model.
        Critical for low-RAM systems - ensure only one model in memory.
        IMPORTANT: This method WAITS until the model is actually unloaded.
        Uses asyncio.sleep() to avoid blocking the event loop.
        """
        try:
            print(f"    🔄 Unloading text LLM ({LLM_MODEL}) to free RAM...")
            # Send request to unload text LLM
            response = self._session.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": LLM_MODEL,
                    "prompt": "",  # Empty prompt
                    "keep_alive": 0  # Unload immediately
                },
                timeout=5
            )

            # Wait and verify model is actually unloaded
            max_wait = 10  # Wait up to 10 seconds
            for i in range(max_wait):
                await asyncio.sleep(1)  # Non-blocking sleep
                # Check loaded models
                ps_response = self._session.get(f"{self.base_url}/api/ps", timeout=2)
                if ps_response.status_code == 200:
                    loaded_models = ps_response.json().get('models', [])
                    model_names = [m['name'] for m in loaded_models]

                    if LLM_MODEL not in model_names:
                        print(f"    ✓ Text LLM unloaded (verified after {i+1}s)")
                        return

                    if i == 0:
                        print(f"    ⏳ Waiting for {LLM_MODEL} to unload...")

            print(f"    ⚠️  Text LLM may still be loaded after {max_wait}s")

        except Exception as e:
            print(f"    ⚠️  Failed to unload text LLM: {e}")
            # Non-critical error, continue anyway

    def analyze_image(self, image_path: str, custom_prompt: str = None, keep_alive: int = None, block_chat: bool = True) -> Dict[str, Any]:
        """
        Analyze image and extract text description using Qwen3-VL.

        Args:
            image_path: Path to the image file
            custom_prompt: Optional custom prompt for analysis. If None, uses default prompt.
            keep_alive: Override keep_alive setting. Use 0 to unload, "5m" to keep, None for default.
            block_chat: If True, blocks chat during analysis. Set False for batch processing.

        Returns:
            Dict with 'description', 'success', 'error', and 'prompt_used' fields
        """
        # Get state manager and block chat during analysis
        state_manager = get_state_manager()
        image_name = Path(image_path).name

        try:
            # 🔒 LOCK: Block chat requests during image analysis (optional for batch)
            if block_chat:
                state_manager.start_image_analysis(image_name)

            # Encode image to base64
            image_base64 = self.encode_image_to_base64(image_path)

            # Use custom prompt or default
            prompt = custom_prompt if custom_prompt else DEFAULT_VISION_PROMPT

            # Determine keep_alive
            ka = keep_alive if keep_alive is not None else VISION_KEEP_ALIVE

            # Call Ollama API with vision model
            response = self._session.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "images": [image_base64],
                    "temperature": self.temperature,
                    "stream": False,
                    "keep_alive": ka,
                    "options": {
                        "num_ctx": 4096  # Limit context to 4k for vision (enough for image analysis)
                    }
                },
                timeout=180  # 3 minutes for large images
            )

            if response.status_code == 200:
                result = response.json()
                description = result.get('response', '').strip()

                if not description:
                    return {
                        "success": False,
                        "error": "Empty response from vision model"
                    }

                return {
                    "success": True,
                    "description": description,
                    "model": self.model,
                    "prompt_used": prompt
                }
            else:
                return {
                    "success": False,
                    "error": f"Vision API error: {response.status_code} - {response.text}"
                }

        except requests.exceptions.Timeout:
            return {
                "success": False,
                "error": "Vision model timeout - image analysis took too long"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Vision analysis failed: {str(e)}"
            }
        finally:
            # 🔓 UNLOCK: Always unblock chat, even if analysis fails (only if we locked)
            if block_chat:
                state_manager.end_image_analysis()

    def unload_vision_model(self):
        """
        Unload vision model to free RAM.
        Call this after batch processing images.
        """
        try:
            print(f"    🔄 Unloading vision model ({self.model}) to free RAM...")
            response = self._session.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": "",
                    "keep_alive": 0  # Unload immediately
                },
                timeout=5
            )
            if response.status_code == 200:
                print(f"    ✓ Vision model unloaded")
            else:
                print(f"    ⚠️  Could not unload vision model: {response.status_code}")
        except Exception as e:
            print(f"    ⚠️  Failed to unload vision model: {e}")

    def get_image_metadata(self, image_path: str) -> Dict[str, Any]:
        """Get basic image metadata"""
        try:
            from PIL import Image
            import os

            with Image.open(image_path) as img:
                file_stat = os.stat(image_path)

                return {
                    "width": img.width,
                    "height": img.height,
                    "format": img.format,
                    "mode": img.mode,
                    "size": file_stat.st_size,
                    "modified": file_stat.st_mtime
                }
        except Exception as e:
            return {
                "error": f"Failed to get image metadata: {str(e)}"
            }


# Global instance
vision_service = None


def get_vision_service() -> VisionService:
    """Get or create singleton VisionService"""
    global vision_service
    if vision_service is None:
        vision_service = VisionService()
    return vision_service
