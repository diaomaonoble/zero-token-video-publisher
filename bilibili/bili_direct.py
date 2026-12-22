# -*- coding: utf-8 -*-
"""
Per-process Mainland Direct network isolation for all Bilibili CLI scripts.
- Bypasses Windows system proxy & env proxies strictly inside this process.
- NEVER modifies Clash / system proxy settings.
"""
import os
import urllib.request

_PROXY_KEYS = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
    "http_proxy", "https_proxy", "all_proxy",
)


def enforce_mainland_direct():
    for k in _PROXY_KEYS:
        os.environ.pop(k, None)
    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"


enforce_mainland_direct()

DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
urllib.request.install_opener(DIRECT_OPENER)


def direct_urlopen(req, timeout: int = 30):
    return DIRECT_OPENER.open(req, timeout=timeout)


def direct_opener_with_cookies(jar):
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(jar),
    )
