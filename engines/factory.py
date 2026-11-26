"""
engines/factory.py

Engine Registry and Factory for ObjectForge AI.
Enables dynamic discovery and instantiation of reconstruction engine adapters.
"""

from typing import Dict, Type, Optional, List
from engines.base import BaseReconstructionEngine


class EngineRegistry:
    _registry: Dict[str, Type[BaseReconstructionEngine]] = {}

    @classmethod
    def register(cls, engine_id: str):
        """Decorator to register a new engine adapter."""
        def decorator(subclass: Type[BaseReconstructionEngine]):
            cls._registry[engine_id] = subclass
            return subclass
        return decorator

    @classmethod
    def get_engine(cls, engine_id: str) -> Optional[BaseReconstructionEngine]:
        """Instantiate an engine by ID."""
        engine_cls = cls._registry.get(engine_id)
        if engine_cls:
            return engine_cls()
        return None

    @classmethod
    def list_engines(cls) -> List[str]:
        """Return all registered engine identifiers."""
        return list(cls._registry.keys())

    @classmethod
    def clear(cls):
        """Reset registry (primarily for test isolation)."""
        cls._registry.clear()
