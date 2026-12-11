"""The overview's cache (DESIGN_SYSTEM.md §19): each module's numbers are kept ~60 s under a key per user permissions
and filters, in the cache version of the showcase's data. Any save (signals/) or the seed command moves the version,
so every key of the old data is left behind at once, and the version's time is the fragments' Last-Modified."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from django.conf import settings
from django.core.cache import caches

VERSION_KEY = "showcase:data-version"
MODULE_TIMEOUT = 60  # seconds a module's numbers are kept
VERSION_TIMEOUT = None  # the version itself never expires


def _cache() -> Any:
    return caches[getattr(settings, "SHOWCASE_CACHE", "default")]


def data_version() -> int:
    """The current version: nanoseconds since the epoch of the last change (made now when the cache lost it)."""
    version = _cache().get(VERSION_KEY)
    if version is None:
        version = time.time_ns()
        _cache().add(VERSION_KEY, version, VERSION_TIMEOUT)
        version = _cache().get(VERSION_KEY, version)
    return int(version)


def bump_version() -> int:
    """Leave every cached module behind: the data changed."""
    version = time.time_ns()
    _cache().set(VERSION_KEY, version, VERSION_TIMEOUT)
    return version


def last_changed() -> datetime:
    """When the data last changed (the version), for Last-Modified."""
    return datetime.fromtimestamp(data_version() / 1e9, tz=UTC).replace(microsecond=0)


def fingerprint(*parts: object) -> str:
    """A short stable hash of ``parts`` (filters, permissions), for cache keys and ETags."""
    return hashlib.blake2b("|".join(map(str, parts)).encode(), digest_size=10).hexdigest()


def cached(key: str, compute: Callable[[], Any], timeout: int = MODULE_TIMEOUT) -> Any:
    """``compute()``'s result under ``key`` in the data's current version: computed once per version and timeout."""
    return _cache().get_or_set(f"showcase:{key}", compute, timeout, version=data_version())
