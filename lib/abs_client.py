# -*- coding: utf-8 -*-
"""AudiobookShelf API client.

Used in polling mode to fetch currently-open listening sessions and convert
them into the internal event dict format understood by service.py.
In webhook mode this module is only used for the build_media_info() helper.

ABS API reference: https://api.audiobookshelf.org/
Authentication: Bearer token in the Authorization header.
"""

import json
import urllib.request
import urllib.error
from typing import Optional, List

from lib.config import Config
from lib.logger import Logger
from lib.media_info import MediaInfo

log = Logger('abs_client')


class AbsClient:
    """Thin wrapper around the AudiobookShelf REST API."""

    def __init__(self, config: Config):
        self._url = config.abs_url.rstrip('/')
        self._token = config.abs_token

    # ── public ──────────────────────────────────────────────────────────────

    def get_active_sessions(self) -> List[dict]:
        """Return a list of progress-event dicts for all open sessions.

        Calls GET /api/sessions/open (requires admin token).
        Falls back to an empty list on any error.
        """
        data = self._get('/api/sessions/open')
        if data is None:
            return []
        sessions = data.get('sessions') or []
        events: List[dict] = []
        for session in sessions:
            event = _session_to_event(session)
            if event:
                events.append(event)
        return events

    def build_media_info(self, event: dict) -> Optional[MediaInfo]:
        """Convert an internal event dict to a MediaInfo instance."""
        try:
            return MediaInfo(
                media_type=event.get('media_type', 'audiobook'),
                title=event.get('title', ''),
                author=event.get('author', ''),
                duration=float(event.get('duration') or 0),
                current_time=float(event.get('current_time') or 0),
                progress=float(event.get('progress') or 0.0),
                item_id=event.get('item_id', ''),
                episode_id=event.get('episode_id'),
                abs_session_id=event.get('session_id'),
            )
        except Exception as exc:
            log.error('build_media_info failed: {0}'.format(exc))
            return None

    def ping(self) -> bool:
        """Return True if ABS is reachable and the token is valid."""
        data = self._get('/api/authorize')
        return data is not None

    # ── private ─────────────────────────────────────────────────────────────

    def _headers(self) -> dict:
        return {
            'Authorization': 'Bearer {0}'.format(self._token),
            'Accept': 'application/json',
        }

    def _get(self, path: str) -> Optional[dict]:
        req = urllib.request.Request(self._url + path, headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            log.error('ABS HTTP {0} on GET {1}: {2}'.format(exc.code, path, exc.reason))
            return None
        except Exception as exc:
            log.error('ABS GET {0} failed: {1}'.format(path, exc))
            return None


# ── module-level helper ──────────────────────────────────────────────────────

def _session_to_event(session: dict) -> Optional[dict]:
    """Map a raw ABS session object to an internal event dict."""
    try:
        meta = session.get('mediaMetadata') or {}
        media_type = session.get('mediaType', 'book')
        duration = float(session.get('duration') or 0)
        current_time = float(session.get('currentTime') or 0)
        progress = (current_time / duration) if duration > 0 else 0.0
        is_podcast_ep = (media_type == 'podcast' and session.get('episodeId'))
        return {
            'type': 'progress',
            'session_id': session.get('id'),
            'item_id': session.get('libraryItemId'),
            'episode_id': session.get('episodeId'),
            'media_type': 'podcast_episode' if is_podcast_ep else 'audiobook',
            'title': meta.get('title') or session.get('displayTitle', ''),
            'author': meta.get('authorName') or session.get('displayAuthor', ''),
            'duration': duration,
            'current_time': current_time,
            'progress': min(progress, 1.0),
        }
    except Exception as exc:
        log.error('_session_to_event failed: {0}'.format(exc))
        return None
