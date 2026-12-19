"""Shared HTTP session (fail fast) plus a small in-memory cache with stale fallback."""
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "DisasterLensAI/2.1 (educational flood-preparedness prototype)"
CACHE_TTL_SECONDS = 600       # reuse live data for 10 minutes unless a refresh is forced
CONNECT_TIMEOUT = 5           # seconds
READ_TIMEOUT = 12             # seconds

_cache = {}


def create_session():
    """Short timeouts and few retries so the UI never hangs.

    HTTP 429 is deliberately NOT retried: retrying immediately cannot help and
    honouring long Retry-After headers froze the previous version.
    """
    s = requests.Session()
    retry = Retry(total=2, connect=1, read=1, status=1, backoff_factor=0.5,
                  status_forcelist=[500, 502, 503, 504], allowed_methods=["GET"],
                  respect_retry_after_header=False)
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def describe_request_error(error, service="weather service"):
    """Turn a requests exception into a short message a user can act on."""
    code = getattr(getattr(error, "response", None), "status_code", None)
    if code == 429:
        return ("Open-Meteo rate limit reached (many requests from this server). "
                "Wait a minute, then press Refresh.")
    if isinstance(error, requests.Timeout):
        return f"The {service} did not respond in time."
    if isinstance(error, requests.ConnectionError):
        return f"Could not reach the {service} (network problem)."
    if code:
        return f"The {service} returned HTTP {code}."
    return str(error)


def cache_get(key, ttl=CACHE_TTL_SECONDS):
    item = _cache.get(key)
    if item and time.time() - item[0] < ttl:
        return item[1]
    return None


def cache_get_stale(key):
    """Return (value, age_seconds) even if expired, or None."""
    item = _cache.get(key)
    return (item[1], time.time() - item[0]) if item else None


def cache_set(key, value):
    _cache[key] = (time.time(), value)
    return value


def cache_clear():
    _cache.clear()
