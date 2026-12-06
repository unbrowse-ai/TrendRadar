# coding=utf-8
"""Trending platform DataFetcher routed exclusively through local Unbrowse node."""

from __future__ import annotations

import json
import random
import time
from typing import Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

from trendradar.crawler import unbrowse_client


class DataFetcher:
    """Fetches platform hot-lists exclusively through a local Unbrowse node."""

    DEFAULT_API_URL = "unbrowse://local"

    def __init__(
        self,
        proxy_url: Optional[str] = None,
        api_url: Optional[str] = None,
        node_url: Optional[str] = None,
        agent_token: Optional[str] = None,
    ):
        self.proxy_url = proxy_url
        self.api_url = api_url or self.DEFAULT_API_URL
        self.node_url = node_url
        self.agent_token = agent_token

    @staticmethod
    def _check_domain_safety(items: List[Dict], expected_domain: str) -> Optional[str]:
        expected = expected_domain.lower().strip()
        if not expected:
            return None
        for item in items:
            for field in ("url", "mobileUrl"):
                url = item.get(field, "")
                if not url:
                    continue
                parsed = urlparse(url)
                if parsed.scheme != "https":
                    return f"{url} (non-HTTPS)"
                hostname = (parsed.hostname or "").lower()
                if hostname != expected and not hostname.endswith("." + expected):
                    return f"{hostname} (from {url})"
        return None

    def fetch_data(
        self,
        id_info: Union[str, Tuple[str, str]],
        max_retries: int = 2,
        min_retry_wait: int = 1,
        max_retry_wait: int = 3,
    ) -> Tuple[Optional[str], str, str]:
        if isinstance(id_info, tuple):
            id_value, alias = id_info
        else:
            id_value = alias = id_info

        retries = 0
        while retries <= max_retries:
            try:
                custom = None if self.api_url == self.DEFAULT_API_URL else self.api_url
                items = unbrowse_client.fetch_platform_items(
                    id_value,
                    custom_api_url=custom,
                    node_url=self.node_url,
                    token=self.agent_token,
                )
                payload = {
                    "status": "success",
                    "source": "unbrowse",
                    "id": id_value,
                    "items": items,
                }
                return json.dumps(payload, ensure_ascii=False), id_value, alias
            except Exception as exc:
                retries += 1
                if retries <= max_retries:
                    time.sleep(random.uniform(min_retry_wait, max_retry_wait))
                else:
                    print(f"Fetch {id_value} failed via Unbrowse: {exc}")
                    return None, id_value, alias
        return None, id_value, alias

    def crawl_websites(
        self,
        ids_list: List[Union[str, Tuple[str, str]]],
        request_interval: int = 100,
        domain_rules: Optional[Dict[str, str]] = None,
    ) -> Tuple[Dict, Dict, List]:
        results: Dict[str, Dict] = {}
        id_to_name: Dict[str, str] = {}
        failed_ids: List[str] = []
        domain_rules = domain_rules or {}

        for i, id_info in enumerate(ids_list):
            if isinstance(id_info, tuple):
                id_value, name = id_info
            else:
                id_value = name = id_info
            id_to_name[id_value] = name
            response, _, _ = self.fetch_data(id_info)
            if not response:
                failed_ids.append(id_value)
                continue
            try:
                data = json.loads(response)
                items = data.get("items", [])
                expected_domain = domain_rules.get(id_value, "")
                if expected_domain:
                    bad = self._check_domain_safety(items, expected_domain)
                    if bad:
                        failed_ids.append(id_value)
                        continue
                results[id_value] = {}
                for index, item in enumerate(items, 1):
                    title = item.get("title")
                    if title is None or isinstance(title, float) or not str(title).strip():
                        continue
                    t = str(title).strip()
                    if t in results[id_value]:
                        results[id_value][t]["ranks"].append(index)
                    else:
                        results[id_value][t] = {
                            "ranks": [index],
                            "url": item.get("url", ""),
                            "mobileUrl": item.get("mobileUrl", ""),
                        }
            except Exception:
                failed_ids.append(id_value)
            if i < len(ids_list) - 1 and request_interval > 0:
                time.sleep(max(0.05, request_interval / 1000.0))
        return results, id_to_name, failed_ids
