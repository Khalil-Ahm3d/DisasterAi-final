"""Shared HTTP session with retries, plus a tiny in-memory TTL cache."""
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "DisasterLensAI/2.0 (educational flood-preparedness prototype)"
CACHE_TTL_SECONDS = 600  # live data is reused for 10 minutes unless a refresh is forced

_cache = {}


def create_session():
    s = requests.Session()
    retry = Retry(total=3, connect=3, read=3, status=3, backoff_factor=1,
                  status_forcelist=[429, 500, 502, 503, 504],
                  allowed_methods=["GET"], respect_retry_after_header=True)
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def cache_get(key, ttl=CACHE_TTL_SECONDS):
    item = _cache.get(key)
    if item and time.time() - item[0] < ttl:
        return item[1]
    return None


def cache_set(key, value):
    _cache[key] = (time.time(), value)
    return value


def cache_clear():
    _cache.clear()
