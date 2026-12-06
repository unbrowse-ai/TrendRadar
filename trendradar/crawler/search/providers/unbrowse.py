# coding=utf-8
"""Unbrowse-only search and page fetch provider for TrendRadar."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from trendradar.crawler import unbrowse_client
from trendradar.crawler.search.base import (
    BaseSearchProvider,
    FetchedPage,
    SearchProviderError,
)
from trendradar.storage.base import SearchItem


def _site_name(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


class UnbrowseSearchProvider(BaseSearchProvider):
    """Routes web search and article fetching through the local Unbrowse node."""

    name: str = "unbrowse"
    max_query_length: int = 256
    supports_fetch: bool = True
    supports_date_operator: bool = True

    def __init__(
        self,
        provider_config: Optional[Dict[str, Any]] = None,
        timeout: int = 60,
        max_retries: int = 2,
        use_proxy: bool = False,
        proxy_url: str = "",
    ):
        super().__init__(
            provider_config=provider_config or {},
            timeout=max(timeout, 30),
            max_retries=max_retries,
            use_proxy=use_proxy,
            proxy_url=proxy_url,
        )
        self.node_url: Optional[str] = (
            self.provider_config.get("node_url")
            or self.provider_config.get("api_base")
            or None
        )
        self.agent_token: Optional[str] = (
            self.provider_config.get("agent_token")
            or self.provider_config.get("api_key")
            or None
        )

    def search(
        self,
        query: str,
        count: int = 10,
        *,
        topic_id: str = "",
        topic_name: str = "",
        ori_question: Optional[str] = None,
        freshness_days: int = 0,
        need_content: bool = False,
        exclude_sites: Optional[List[str]] = None,
        reference_date: Optional[datetime] = None,
    ) -> List[SearchItem]:
        q = (query or "").strip()
        if exclude_sites:
            for site in exclude_sites[:5]:
                s = site.strip().removeprefix("-site:").removeprefix("site:").strip("/")
                if s:
                    q += f" -site:{s}"
        try:
            rows = unbrowse_client.search_web(
                q,
                count=count,
                node_url=self.node_url,
                token=self.agent_token,
                timeout=self.timeout,
            )
        except unbrowse_client.UnbrowseRadarError as exc:
            raise SearchProviderError(str(exc), retryable=True) from exc

        crawl_time = datetime.now().strftime("%H:%M")
        items: List[SearchItem] = []
        for idx, r in enumerate(rows):
            content = ""
            if need_content and r.get("url"):
                try:
                    content = self.fetch_page(r["url"]).content
                except SearchProviderError:
                    content = ""
            items.append(
                SearchItem(
                    title=r["title"],
                    topic_id=topic_id,
                    topic_name=topic_name,
                    url=r["url"],
                    query=query,
                    provider="unbrowse",
                    snippet=r.get("snippet") or "",
                    summary=r.get("snippet") or "",
                    content=content,
                    site_name=_site_name(r["url"]),
                    score=max(0.2, 1.0 - idx * 0.05),
                    raw_score=float(max(0.0, 3.0 - idx * 0.2)),
                    crawl_time=crawl_time,
                )
            )
        return items

    def fetch_page(self, url: str) -> FetchedPage:
        try:
            res = unbrowse_client.fetch_page(
                url,
                node_url=self.node_url,
                token=self.agent_token,
                timeout=self.timeout,
            )
            return FetchedPage(
                url=res["url"],
                title=res["title"],
                content=res["text"],
                provider="unbrowse",
            )
        except unbrowse_client.UnbrowseRadarError as exc:
            raise SearchProviderError(str(exc), retryable=True) from exc
