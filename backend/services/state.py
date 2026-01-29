"""
Shared State Manager
Manages system-wide state like image analysis in progress
"""

from threading import Lock


class StateManager:
    """Thread-safe state manager for system-wide flags"""

    _instance = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.is_analyzing_image = False
        self.current_image_name = None
        self._initialized = True

    def start_image_analysis(self, image_name: str):
        """Mark that image analysis has started"""
        with self._lock:
            self.is_analyzing_image = True
            self.current_image_name = image_name
            print(f"🔒 System locked for image analysis: {image_name}")

    def end_image_analysis(self):
        """Mark that image analysis has ended"""
        with self._lock:
            image_name = self.current_image_name
            self.is_analyzing_image = False
            self.current_image_name = None
            print(f"🔓 System unlocked after analyzing: {image_name}")

    def is_blocked(self) -> bool:
        """Check if system is currently blocked (analyzing image)"""
        with self._lock:
            return self.is_analyzing_image

    def get_block_reason(self) -> str:
        """Get reason for blocking"""
        with self._lock:
            if self.is_analyzing_image:
                return f"System is analyzing image '{self.current_image_name}'. Please wait..."
            return None


# Global instance
_state_manager = None


def get_state_manager() -> StateManager:
    """Get singleton state manager"""
    global _state_manager
    if _state_manager is None:
        _state_manager = StateManager()
    return _state_manager
