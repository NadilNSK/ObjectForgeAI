"""
apps/api/services/cache_service.py

Thread-safe in-memory LRU caching service with TTL expiration, SHA-256 deterministic
parameter key derivation, HTTP ETag generation, entity/tag invalidation, and a
functools-compatible endpoint caching decorator.

Does not require Redis or external brokers at runtime.
"""

import copy
import enum
import functools
import hashlib
import inspect
import json
import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Optional, Set, Tuple, TypeVar, Union
from uuid import UUID

from pydantic import BaseModel
from apps.api.core.config import settings

logger = logging.getLogger("ObjectForge.CacheService")

F = TypeVar("F", bound=Callable[..., Any])


@dataclass
class CacheKeySpec:
    """Structured cache key payload and invalidation tags returned by custom key builders."""

    key_data: Any
    tags: Iterable[str] = field(default_factory=tuple)
    ttl_seconds: Optional[float] = None


@dataclass
class _CacheEntry:
    """Internal entry stored in the bounded LRU ordered dictionary."""

    value: Any
    expires_at: Optional[float]
    created_at: float
    tags: Set[str] = field(default_factory=set)

    def is_expired(self, now: Optional[float] = None) -> bool:
        if self.expires_at is None:
            return False
        current = time.monotonic() if now is None else now
        return current >= self.expires_at


def _canonicalize_value(value: Any) -> Any:
    """Converts Python, Pydantic, pathlib, UUID, and binary objects into canonical JSON-ready forms."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (UUID, Path)):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return _canonicalize_value(value.value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"__sha256_bytes__": hashlib.sha256(bytes(value)).hexdigest()}
    if isinstance(value, BaseModel):
        return _canonicalize_value(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {
            str(k): _canonicalize_value(v)
            for k, v in sorted(value.items(), key=lambda item: str(item[0]))
        }
    if isinstance(value, (list, tuple)):
        return [_canonicalize_value(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_canonicalize_value(item) for item in value]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, default=str))
    if hasattr(value, "__dict__") and hasattr(value, "id"):
        return {"__entity__": value.__class__.__name__, "id": str(getattr(value, "id"))}
    return str(value)


def _clone_cached_value(value: Any) -> Any:
    """Returns an isolated copy so downstream mutations never corrupt cached objects."""
    if value is None or isinstance(value, (bool, int, float, str, bytes)):
        return value
    if isinstance(value, BaseModel):
        return value.model_copy(deep=True)
    return copy.deepcopy(value)


def _is_non_data_dependency(name: str, val: Any) -> bool:
    """Identifies injected request/DB session dependencies excluded from default key hashing."""
    if name in ("db", "session", "project"):
        return True
    cls_module = getattr(type(val), "__module__", "")
    return cls_module.startswith("sqlalchemy.")


class CacheService:
    """
    Thread-safe in-memory LRU cache with TTL support, SHA-256 cache keys,
    ETag generation, and domain invalidation hooks for ObjectForge API routes.
    """

    # Supported idempotent endpoint cache namespaces
    NAMESPACE_EVIDENCE_ANALYSIS = "evidence_analysis"
    NAMESPACE_PHYSICAL_TRAITS = "physical_traits"
    NAMESPACE_MESH_DIAGNOSTICS = "mesh_diagnostics"
    NAMESPACE_SURFACE_COVERAGE = "surface_coverage"

    DEFAULT_TTLS: Dict[str, float] = {
        NAMESPACE_EVIDENCE_ANALYSIS: 300.0,
        NAMESPACE_PHYSICAL_TRAITS: 300.0,
        NAMESPACE_MESH_DIAGNOSTICS: 600.0,
        NAMESPACE_SURFACE_COVERAGE: 600.0,
    }

    def __init__(self, max_size: int = 512, default_ttl_seconds: float = 300.0, version: str = None, redis_client=None):
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self.max_size = max_size
        self.default_ttl_seconds = float(default_ttl_seconds)
        self.version = version or settings.CACHE_VERSION
        self.redis_client = redis_client
        self._redis_retry_at = 0.0

        self._lock = threading.Lock()
        self._store: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._tag_index: Dict[str, Set[str]] = {}

        # Observability counters
        self._hits = 0
        self._misses = 0
        self._evictions = 0
        self._expirations = 0
        self._invalidations = 0

    def derive_key(self, namespace: str, *args: Any, **kwargs: Any) -> str:
        """Generates a deterministic SHA-256 cache key scoped by namespace."""
        canonical_payload = _canonicalize_value({
            "version": self.version,
            "namespace": namespace,
            "args": args,
            "kwargs": kwargs,
        })
        serialized = json.dumps(
            canonical_payload,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
        digest = hashlib.sha256(serialized).hexdigest()
        return f"{namespace}:{digest}"

    def generate_etag(self, payload: Any, weak: bool = False) -> str:
        """Generates a strong (or weak) HTTP ETag header from SHA-256 of bytes or structured data."""
        if isinstance(payload, (bytes, bytearray, memoryview)):
            raw = bytes(payload)
        elif isinstance(payload, str):
            raw = payload.encode("utf-8")
        else:
            canonical = _canonicalize_value(payload)
            raw = json.dumps(canonical, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")

        digest = hashlib.sha256(raw).hexdigest()
        return f'W/"{digest}"' if weak else f'"{digest}"'

    def build_http_cache_headers(
        self,
        etag: str,
        max_age: int = 3600,
        private: bool = True,
        must_revalidate: bool = True,
    ) -> Dict[str, str]:
        """Constructs standard ETag and Cache-Control HTTP response headers."""
        scope = "private" if private else "public"
        directives = [scope, f"max-age={max(0, int(max_age))}"]
        if must_revalidate:
            directives.append("must-revalidate")
        return {
            "ETag": etag,
            "Cache-Control": ", ".join(directives),
        }

    def _delete_unlocked(self, key: str) -> bool:
        """Removes a key and cleans up its tag associations. Caller must hold self._lock."""
        entry = self._store.pop(key, None)
        if entry is None:
            return False
        for tag in entry.tags:
            tagged_keys = self._tag_index.get(tag)
            if tagged_keys is not None:
                tagged_keys.discard(key)
                if not tagged_keys:
                    self._tag_index.pop(tag, None)
        return True

    def _purge_expired_unlocked(self, now: Optional[float] = None) -> int:
        """Purges all expired entries. Caller must hold self._lock."""
        current = time.monotonic() if now is None else now
        expired_keys = [k for k, entry in self._store.items() if entry.is_expired(current)]
        for k in expired_keys:
            if self._delete_unlocked(k):
                self._expirations += 1
        return len(expired_keys)

    def get(self, key: str, default: Any = None, copy_result: bool = True) -> Any:
        """Retrieves cached value if present and unexpired, updating LRU recency."""
        found, value = self.get_with_status(key, copy_result=copy_result)
        return value if found else default

    def get_with_status(self, key: str, copy_result: bool = True) -> Tuple[bool, Any]:
        """Returns `(True, value)` on cache hit, `(False, None)` on miss or expiration."""
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                if self.redis_client is not None and now >= self._redis_retry_at:
                    try:
                        raw = self.redis_client.get("objectforge:" + key)
                        if raw is not None:
                            return True, json.loads(raw)
                    except Exception:
                        self._redis_retry_at = now + 30.0
                return False, None

            if entry.is_expired(now):
                self._delete_unlocked(key)
                self._expirations += 1
                self._misses += 1
                return False, None

            self._store.move_to_end(key)
            self._hits += 1
            result = _clone_cached_value(entry.value) if copy_result else entry.value
            return True, result

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[float] = None,
        tags: Optional[Iterable[str]] = None,
    ) -> None:
        """Inserts or updates a cache entry with TTL and optional invalidation tags."""
        effective_ttl = self.default_ttl_seconds if ttl is None else ttl
        now = time.monotonic()
        expires_at = None if effective_ttl is None or effective_ttl < 0 else now + float(effective_ttl)
        tag_set: Set[str] = {str(t) for t in tags} if tags else set()
        stored_value = _clone_cached_value(value)
        if self.redis_client is not None and now >= self._redis_retry_at and effective_ttl > 0:
            try:
                # Only JSON data is accepted; never unpickle remote cache entries.
                self.redis_client.setex("objectforge:" + key, max(1, int(effective_ttl)),
                                        json.dumps(_canonicalize_value(value), allow_nan=False))
            except Exception:
                self._redis_retry_at = now + 30.0

        with self._lock:
            if key in self._store:
                self._delete_unlocked(key)

            if len(self._store) >= self.max_size:
                self._purge_expired_unlocked(now)
            while len(self._store) >= self.max_size:
                oldest_key, _ = self._store.popitem(last=False)
                # Remove tag index links for evicted oldest entry
                for tag, tagged_keys in list(self._tag_index.items()):
                    tagged_keys.discard(oldest_key)
                    if not tagged_keys:
                        self._tag_index.pop(tag, None)
                self._evictions += 1

            self._store[key] = _CacheEntry(
                value=stored_value,
                expires_at=expires_at,
                created_at=now,
                tags=tag_set,
            )
            self._store.move_to_end(key)
            for tag in tag_set:
                self._tag_index.setdefault(tag, set()).add(key)

    def invalidate(self, key: str) -> bool:
        """Invalidates a single cache key."""
        with self._lock:
            removed = self._delete_unlocked(key)
            if removed:
                self._invalidations += 1
            return removed

    def invalidate_tag(self, tag: str) -> int:
        """Invalidates all cache entries associated with a tag."""
        with self._lock:
            keys = list(self._tag_index.get(tag, ()))
            removed_count = 0
            for k in keys:
                if self._delete_unlocked(k):
                    removed_count += 1
            self._invalidations += removed_count
            return removed_count

    def invalidate_namespace(self, namespace: str) -> int:
        """Invalidates all cache entries whose key starts with `<namespace>:`."""
        prefix = f"{namespace}:"
        with self._lock:
            matching = [k for k in self._store.keys() if k.startswith(prefix)]
            removed_count = 0
            for k in matching:
                if self._delete_unlocked(k):
                    removed_count += 1
            self._invalidations += removed_count
            return removed_count

    def invalidate_project_evidence(self, project_id: Union[str, UUID]) -> int:
        """Invalidates cached evidence analysis & physical-trait reports for a project."""
        proj_id_str = str(project_id)
        return self.invalidate_tag(f"project_evidence:{proj_id_str}")

    def invalidate_asset(self, asset_id: Union[str, UUID]) -> int:
        """Invalidates cached mesh diagnostics & surface coverage reports for an asset."""
        ast_id_str = str(asset_id)
        return self.invalidate_tag(f"asset:{ast_id_str}")

    def invalidate_project(self, project_id: Union[str, UUID]) -> int:
        """Invalidates all cached entries associated with a project."""
        proj_id_str = str(project_id)
        count = self.invalidate_tag(f"project:{proj_id_str}")
        count += self.invalidate_tag(f"project_evidence:{proj_id_str}")
        return count

    def clear(self) -> int:
        """Clears the entire cache and returns count of removed entries."""
        with self._lock:
            count = len(self._store)
            self._store.clear()
            self._tag_index.clear()
            self._invalidations += count
            return count

    def stats(self) -> Dict[str, Any]:
        """Returns thread-safe cache hit/miss and occupancy statistics."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_unlocked(now)
            total = self._hits + self._misses
            hit_rate = round(self._hits / total, 4) if total > 0 else 0.0
            return {
                "size": len(self._store),
                "max_size": self.max_size,
                "default_ttl_seconds": self.default_ttl_seconds,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": hit_rate,
                "evictions": self._evictions,
                "expirations": self._expirations,
                "invalidations": self._invalidations,
                "tracked_tags": len(self._tag_index),
            }

    def _resolve_key_and_tags(
        self,
        func: Callable[..., Any],
        namespace: str,
        ttl: Optional[float],
        key_builder: Optional[Callable[..., Any]],
        tag_builder: Optional[Callable[..., Iterable[str]]],
        args: Tuple[Any, ...],
        kwargs: Dict[str, Any],
    ) -> Optional[Tuple[str, Optional[float], Set[str]]]:
        """Builds cache key, TTL override, and tags from function arguments."""
        sig = inspect.signature(func)
        bound = sig.bind_partial(*args, **kwargs)
        bound.apply_defaults()
        all_params = dict(bound.arguments)

        tags: Set[str] = {f"namespace:{namespace}"}
        if tag_builder is not None:
            built_tags = tag_builder(**all_params)
            if built_tags:
                tags.update(str(t) for t in built_tags)

        effective_ttl = ttl if ttl is not None else self.DEFAULT_TTLS.get(namespace, self.default_ttl_seconds)

        if key_builder is not None:
            spec = key_builder(**all_params)
            if spec is None:
                return None
            if isinstance(spec, CacheKeySpec):
                key_payload = spec.key_data
                tags.update(str(t) for t in spec.tags)
                if spec.ttl_seconds is not None:
                    effective_ttl = spec.ttl_seconds
            else:
                key_payload = spec
        else:
            key_payload = {
                k: v for k, v in all_params.items() if not _is_non_data_dependency(k, v)
            }

        cache_key = self.derive_key(namespace, func=func.__qualname__, payload=key_payload)
        return cache_key, effective_ttl, tags

    def cached(
        self,
        namespace: str,
        ttl: Optional[float] = None,
        key_builder: Optional[Callable[..., Any]] = None,
        tag_builder: Optional[Callable[..., Iterable[str]]] = None,
    ) -> Callable[[F], F]:
        """
        Functools-style decorator that caches return values of sync or async functions/routes.
        Preserves the exact function signature via `@functools.wraps` for FastAPI DI compatibility.
        """
        def decorator(func: F) -> F:
            if inspect.iscoroutinefunction(func):
                @functools.wraps(func)
                async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                    resolved = self._resolve_key_and_tags(
                        func, namespace, ttl, key_builder, tag_builder, args, kwargs
                    )
                    if resolved is None:
                        return await func(*args, **kwargs)

                    cache_key, effective_ttl, tags = resolved
                    found, hit_val = self.get_with_status(cache_key)
                    if found:
                        return hit_val

                    result = await func(*args, **kwargs)
                    self.set(cache_key, result, ttl=effective_ttl, tags=tags)
                    return result

                return async_wrapper  # type: ignore[return-value]

            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                resolved = self._resolve_key_and_tags(
                    func, namespace, ttl, key_builder, tag_builder, args, kwargs
                )
                if resolved is None:
                    return func(*args, **kwargs)

                cache_key, effective_ttl, tags = resolved
                found, hit_val = self.get_with_status(cache_key)
                if found:
                    return hit_val

                result = func(*args, **kwargs)
                self.set(cache_key, result, ttl=effective_ttl, tags=tags)
                return result

            return sync_wrapper  # type: ignore[return-value]

        return decorator


# Singleton application-wide cache instance
def _configured_redis():
    if not settings.CACHE_REDIS_ENABLED:
        return None
    try:
        import redis
        return redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.2,
                                    socket_timeout=0.2, decode_responses=True)
    except ImportError:
        logger.warning("Redis cache requested but redis dependency unavailable; using local LRU")
        return None


cache_service = CacheService(redis_client=_configured_redis())
