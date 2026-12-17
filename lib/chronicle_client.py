# -*- coding: utf-8 -*-
"""Chronicle API client for the AudiobookShelf scrobbler.

Mirrors the interface of the Kodi scrobbler's chronicle_client.py but
reads configuration from a Config object instead of xbmcaddon.Addon().
Uses only Python stdlib (urllib) — no third-party dependencies.
"""

import json
import threading
import urllib.request
import urllib.error
from datetime import datetime, timezone

from lib.config import Config
from lib.logger import Logger

log = Logger('chronicle_client')


class ChronicleClient:
    """Sends scrobble payloads to a Chronicle instance."""

    # Reports kept while Chronicle cannot take them. A book's "finished" event comes once, so one dropped while
    # Chronicle restarts would never be recorded. Bounded: the oldest go first if Chronicle stays away for days.
    MAX_PENDING = 500

    def __init__(self, config: Config):
        self._url = config.chronicle_url.rstrip('/')
        self._api_key = config.chronicle_api_key
        self._pending: list = []
        self._pending_lock = threading.Lock()

    # ── public ──────────────────────────────────────────────────────────────

    def scrobble(self, payload: dict, keep_if_failed: bool = False) -> bool:
        """POST /api/v1/scrobble. Returns True on 2xx.

        Each report carries the moment it happened, so one sent late is recorded at the right time. With
        keep_if_failed, a report Chronicle could not take (down, restarting, a 5xx) is kept and sent again by
        retry_pending(); one Chronicle refused (4xx) is not, as sending it again would be refused again.
        """
        payload = dict(payload)
        payload.setdefault('timestamp', datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'))
        log.debug('Scrobbling: {0}'.format(payload.get('title', '?')))
        ok, retryable = self._send('/api/v1/scrobble', payload)
        if not ok and retryable and keep_if_failed:
            with self._pending_lock:
                self._pending.append(payload)
                del self._pending[:-self.MAX_PENDING]
            log.warning('Kept "{0}" to send again when Chronicle is back'.format(payload.get('title', '?')))
        return ok

    def retry_pending(self) -> int:
        """Sends the kept reports, oldest first, stopping at the first that still cannot be sent. Returns how many went."""
        sent = 0
        while True:
            with self._pending_lock:
                if not self._pending:
                    return sent
                payload = self._pending[0]
            ok, retryable = self._send('/api/v1/scrobble', payload)
            if not ok and retryable:
                return sent
            with self._pending_lock:
                if self._pending and self._pending[0] is payload:
                    self._pending.pop(0)
            if ok:
                sent += 1
                log.info('Sent kept report "{0}"'.format(payload.get('title', '?')))

    @property
    def pending_count(self) -> int:
        with self._pending_lock:
            return len(self._pending)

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

    def _send(self, path: str, payload: dict) -> tuple:
        """(sent, worth sending again). A refusal (4xx other than 408/429) is not worth sending again."""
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
                return ok, not ok
        except urllib.error.HTTPError as exc:
            log.error('HTTP {0} from Chronicle: {1}'.format(exc.code, exc.reason))
            return False, exc.code >= 500 or exc.code in (408, 429)
        except Exception as exc:
            log.error('Request error: {0}'.format(exc))
            return False, True
