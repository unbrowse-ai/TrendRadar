# coding=utf-8
"""Search provider registry (Unbrowse-only)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Type

from trendradar.crawler.search.base import BaseSearchProvider, SearchProviderError
from trendradar.crawler.search.providers.unbrowse import UnbrowseSearchProvider

_PROVIDER_REGISTRY: Dict[str, Type[BaseSearchProvider]] = {
    "unbrowse": UnbrowseSearchProvider,
}


def register_provider(name: str, cls: Type[BaseSearchProvider]) -> None:
    key = (name or "").strip().lower()
    if not key:
        raise ValueError("Provider name cannot be empty")
    if not isinstance(cls, type) or not issubclass(cls, BaseSearchProvider):
        raise TypeError("Provider class must subclass BaseSearchProvider")
    _PROVIDER_REGISTRY[key] = cls


def list_providers() -> List[str]:
    return sorted(_PROVIDER_REGISTRY.keys())


def create_provider(
    name: str,
    provider_config: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> BaseSearchProvider:
    key = (name or "unbrowse").strip().lower()
    provider_cls = _PROVIDER_REGISTRY.get(key)
    if provider_cls is None:
        raise SearchProviderError(
            f"Unsupported search provider '{name}'. Available: {', '.join(list_providers())}",
            status_code=None,
            retryable=False,
        )
    return provider_cls(provider_config=provider_config or {}, **kwargs)


def _cfg_get(cfg: Dict[str, Any], upper_key: str, default: Any = None) -> Any:
    if upper_key in cfg:
        return cfg[upper_key]
    return cfg.get(upper_key.lower(), default)


def create_search_provider_from_config(
    web_search_config: Dict[str, Any],
    provider_name: Optional[str] = None,
) -> BaseSearchProvider:
    cfg = web_search_config or {}
    providers_map = _cfg_get(cfg, "PROVIDERS", {}) or {}
    provider_cfg: Dict[str, Any] = {}
    if isinstance(providers_map, dict) and isinstance(providers_map.get("unbrowse"), dict):
        provider_cfg = dict(providers_map["unbrowse"])
    timeout = int(_cfg_get(cfg, "TIMEOUT", 60) or 60)
    max_retries = int(_cfg_get(cfg, "MAX_RETRIES", 2) or 2)
    return create_provider(
        "unbrowse",
        provider_config=provider_cfg,
        timeout=timeout,
        max_retries=max_retries,
    )


__all__ = [
    "UnbrowseSearchProvider",
    "register_provider",
    "list_providers",
    "create_provider",
    "create_search_provider_from_config",
]
