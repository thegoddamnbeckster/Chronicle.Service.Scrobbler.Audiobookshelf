# -*- coding: utf-8 -*-
"""Chronicle API client for the AudiobookShelf scrobbler.

Mirrors the interface of the Kodi scrobbler's chronicle_client.py but
reads configuration from a Config object instead of xbmcaddon.Addon().
Uses only Python stdlib (urllib) — no third-party dependencies.
"""

import json
import urllib.request
import urllib.error

from lib.config import Config
from lib.logger import Logger

log = Logger('chronicle_client')


class ChronicleClient:
    """Sends scrobble payloads to a Chronicle instance."""

    def __init__(self, config: Config):
        self._url = config.chronicle_url.rstrip('/')
        self._api_key = config.chronicle_api_key

    # ── public ──────────────────────────────────────────────────────────────

    def scrobble(self, payload: dict) -> bool:
        """POST /api/v1/scrobble. Returns True on 2xx."""
        log.debug('Scrobbling: {0}'.format(payload.get('title', '?')))
        return self._post('/api/v1/scrobble', payload)

    def test_connection(self) -> bool:
        """GET /health. Returns True when Chronicle is reachable."""
        try:
            req = urllib.request.Request(
                self._url + '/health',
                headers=self._headers(),
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                ok = resp.status == 200
                if ok:
                    log.info('Chronicle connection OK')
                else:
                    log.warning('Health check returned {0}'.format(resp.status))
                return ok
        except Exception as exc:
            log.error('Health check failed: {0}'.format(exc))
            return False

    # ── private ─────────────────────────────────────────────────────────────

    def _headers(self) -> dict:
        return {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Api-Key': self._api_key,
        }

    def _post(self, path: str, payload: dict) -> bool:
        body = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            self._url + path,
            data=body,
            headers=self._headers(),
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                ok = 200 <= resp.status < 300
                if not ok:
                    log.warning('Chronicle returned HTTP {0}'.format(resp.status))
                return ok
        except urllib.error.HTTPError as exc:
            log.error('HTTP {0} from Chronicle: {1}'.format(exc.code, exc.reason))
            return False
        except Exception as exc:
            log.error('Request error: {0}'.format(exc))
            return False
