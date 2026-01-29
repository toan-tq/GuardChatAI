"""
LLM Service - Ollama API via HTTP
Tested with 20 consecutive curl commands - all passed
Uses HTTP connection pooling for better performance
"""

from typing import Generator
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import json

from backend.config import (
    OLLAMA_BASE_URL,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_MAX_TOKENS,
    LLM_CONTEXT_WINDOW,
    LLM_TIMEOUT,
    LLM_KEEP_ALIVE,
)


class LLMService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        # Setup HTTP connection pooling for better performance
        self._session = requests.Session()

        # Configure connection pool
        # pool_connections: number of connection pools to cache
        # pool_maxsize: maximum number of connections to save in the pool
        adapter = HTTPAdapter(
            pool_connections=10,
            pool_maxsize=20,
            max_retries=Retry(
                total=2,
                backoff_factor=0.5,
                status_forcelist=[502, 503, 504]
            )
        )
        self._session.mount('http://', adapter)
        self._session.mount('https://', adapter)

        self._verify_ollama()
        self._initialized = True

    def _verify_ollama(self):
        """Verify Ollama is running"""
        try:
            response = self._session.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
            response.raise_for_status()
            models = [m.get('name') for m in response.json().get('models', [])]
            if LLM_MODEL in models:
                print(f"✅ Ollama: {LLM_MODEL}")
            else:
                print(f"⚠️ Model '{LLM_MODEL}' not found. Available: {models}")
        except Exception as e:
            print(f"❌ Ollama error: {e}")

    def chat_stream(self, messages: list) -> Generator[str, None, None]:
        """
        Stream chat - exact same format as tested curl command
        """
        url = f"{OLLAMA_BASE_URL}/api/chat"

        # Exact payload that worked in curl tests
        payload = {
            "model": LLM_MODEL,
            "messages": messages,
            "stream": True,
            "think": False,  # IMPORTANT: disable Qwen3 thinking mode
            "keep_alive": LLM_KEEP_ALIVE,  # Keep model in RAM for multi-turn chats
            "options": {
                "temperature": LLM_TEMPERATURE,
                "num_predict": LLM_MAX_TOKENS,
                "num_ctx": LLM_CONTEXT_WINDOW,
            }
        }

        print(f"   📤 LLM Request: {len(messages)} msgs, num_ctx={LLM_CONTEXT_WINDOW}")

        try:
            print(f"   ⏳ Connecting to Ollama...")
            # Use longer connect timeout for multi-turn conversations
            connect_timeout = 30  # 30s to establish connection (increased from 10s)
            with self._session.post(url, json=payload, stream=True, timeout=(connect_timeout, LLM_TIMEOUT)) as resp:
                print(f"   📡 Response status: {resp.status_code}")
                resp.raise_for_status()

                token_count = 0
                line_count = 0
                for line in resp.iter_lines():
                    if line:
                        line_count += 1
                        try:
                            data = json.loads(line)
                            content = data.get('message', {}).get('content', '')
                            # Log first few raw responses for debugging
                            if line_count <= 3:
                                print(f"   📦 Raw line {line_count}: {str(data)[:200]}")
                            if content:
                                token_count += 1
                                yield content
                            if data.get('done'):
                                print(f"   ✅ LLM Done: {token_count} tokens from {line_count} lines, reason={data.get('done_reason', 'ok')}")
                                if token_count == 0:
                                    print(f"   ⚠️ 0 TOKENS! Full last response: {json.dumps(data)[:500]}")
                                break
                        except json.JSONDecodeError:
                            print(f"   ⚠️ JSON decode error on line: {line[:200]}")
                            continue

                if token_count == 0:
                    print(f"   ❌ NO TOKENS received from Ollama! Lines: {line_count}")
                    raise RuntimeError("Ollama returned no content tokens")

        except requests.exceptions.Timeout:
            print("   ❌ LLM Timeout!")
            raise RuntimeError(f"Ollama timeout after {LLM_TIMEOUT}s. Try shorter messages or check server load.")
        except requests.exceptions.ConnectionError as e:
            print(f"   ❌ LLM Connection error: {e}")
            raise RuntimeError(f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. Is Ollama running?")
        except Exception as e:
            print(f"   ❌ LLM Error: {e}")
            import traceback
            traceback.print_exc()
            raise RuntimeError(f"LLM error: {str(e)}")

    def chat(self, messages: list, stream: bool = False) -> str:
        """Non-streaming chat"""
        if stream:
            return ''.join(self.chat_stream(messages))

        url = f"{OLLAMA_BASE_URL}/api/chat"
        payload = {
            "model": LLM_MODEL,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {
                "temperature": LLM_TEMPERATURE,
                "num_predict": LLM_MAX_TOKENS,
                "num_ctx": LLM_CONTEXT_WINDOW,
            }
        }

        resp = self._session.post(url, json=payload, timeout=LLM_TIMEOUT)
        resp.raise_for_status()
        return resp.json().get('message', {}).get('content', '')

    @property
    def model_name(self) -> str:
        return LLM_MODEL


llm_service = None

def get_llm_service() -> LLMService:
    global llm_service
    if llm_service is None:
        llm_service = LLMService()
    return llm_service
