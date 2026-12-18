"""Small HTTP helper: polite GET with retries and an on-disk cache."""
from __future__ import annotations

import logging
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)

class DownloadError(RuntimeError):
    pass


class RateLimitedError(DownloadError):
    """The API refused the request because a quota was exhausted.

    Retrying immediately does not help, so this is raised without retries.
    """


def fetch(
    url: str,
    dest: Path,
    params: dict | None = None,
    force: bool = False,
    retries: int = 4,
    timeout: int = 120,
) -> Path:
    """Download ``url`` to ``dest`` unless it is already cached.

    The raw response is stored as-is so every processing step can be
    re-run offline from ``data/raw``.
    """
    if dest.exists() and dest.stat().st_size > 0 and not force:
        log.info("cache hit: %s", dest.name)
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            # Default requests User-Agent: FRED drops connections from some custom agents.
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code == 429 or "limit exceeded" in resp.text[:300].lower():
                raise RateLimitedError(f"rate limited by {url}: {resp.text[:200]}")
            resp.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(resp.content)
            tmp.replace(dest)
            log.info("downloaded %s (%.1f kB)", dest.name, len(resp.content) / 1024)
            return dest
        except RateLimitedError:
            raise
        except requests.RequestException as err:
            last_err = err
            wait = 5 * 2 ** (attempt - 1)
            log.warning("attempt %d/%d failed for %s: %s", attempt, retries, url, err)
            if attempt < retries:
                time.sleep(wait)
    raise DownloadError(f"could not download {url}") from last_err
