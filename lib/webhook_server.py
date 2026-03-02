# -*- coding: utf-8 -*-
"""WebhookServer — tiny HTTP server that receives ABS webhook events.

AudiobookShelf can POST to a webhook URL whenever playback progresses or
an item is finished. Configure in ABS:
  Settings → Notifications → Webhooks → Add Webhook
  URL: http://<this-host>:<webhook_port>/webhook
  Events: media_progress_updated, item_finished

This module maps those raw ABS payloads into the internal event dict
format used by service.py and calls the supplied callback.
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Callable

from lib.logger import Logger

log = Logger('webhook_server')

# ABS webhook events we care about
_HANDLED_EVENTS = frozenset({'media_progress_updated', 'item_finished'})


def _make_handler(callback: Callable[[dict], None]) -> type:
    """Return a BaseHTTPRequestHandler class bound to callback."""

    class _Handler(BaseHTTPRequestHandler):

        def do_POST(self):  # noqa: N802
            if self.path != '/webhook':
                self.send_response(404)
                self.end_headers()
                return
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length)
                data = json.loads(body.decode('utf-8'))
                log.debug('Webhook received: event={0}'.format(data.get('event')))
                event = _webhook_to_event(data)
                if event:
                    callback(event)
                self.send_response(200)
                self.end_headers()
            except json.JSONDecodeError as exc:
                log.error('Webhook JSON parse error: {0}'.format(exc))
                self.send_response(400)
                self.end_headers()
            except Exception as exc:
                log.error('Webhook handler error: {0}'.format(exc))
                self.send_response(500)
                self.end_headers()

        def log_message(self, fmt, *args):  # suppress default HTTP log spam
            log.debug('HTTP ' + fmt % args)

    return _Handler


class WebhookServer:
    """Wraps Python's HTTPServer to listen for ABS webhook events."""

    def __init__(self, config, callback: Callable[[dict], None]):
        self._port = config.webhook_port
        handler = _make_handler(callback)
        self._server = HTTPServer(('0.0.0.0', self._port), handler)

    def serve_forever(self) -> None:
        """Block indefinitely, handling requests. Run in a daemon thread."""
        self._server.serve_forever()

    def shutdown(self) -> None:
        self._server.shutdown()


# ── ABS payload → internal event dict ───────────────────────────────────────

def _webhook_to_event(data: dict) -> dict | None:
    """Convert a raw ABS webhook POST body to an internal event dict.

    ABS webhook body shape:
    {
      "event": "media_progress_updated" | "item_finished",
      "data": {
        "id": "<session-uuid>",
        "libraryItemId": "...",
        "episodeId": "..." | null,
        "mediaType": "book" | "podcast",
        "currentTime": 3600.0,
        "duration": 18000.0,
        "progress": 0.20,          # may be absent — calculate from times
        "isFinished": false,
        "mediaMetadata": {
          "title": "...",
          "authorName": "..."
        }
      }
    }
    """
    event_name = data.get('event')
    if event_name not in _HANDLED_EVENTS:
        return None

    d = data.get('data') or {}
    meta = d.get('mediaMetadata') or {}
    media_type = d.get('mediaType', 'book')
    duration = float(d.get('duration') or 0)
    current_time = float(d.get('currentTime') or 0)

    raw_progress = d.get('progress')
    if raw_progress is not None:
        progress = min(float(raw_progress), 1.0)
    else:
        progress = min(current_time / duration, 1.0) if duration > 0 else 0.0

    is_podcast_ep = (media_type == 'podcast' and d.get('episodeId'))

    return {
        'type': 'session_end' if event_name == 'item_finished' else 'progress',
        'session_id': d.get('id'),
        'item_id': d.get('libraryItemId'),
        'episode_id': d.get('episodeId'),
        'media_type': 'podcast_episode' if is_podcast_ep else 'audiobook',
        'title': meta.get('title') or d.get('displayTitle', ''),
        'author': meta.get('authorName') or d.get('displayAuthor', ''),
        'duration': duration,
        'current_time': current_time,
        'progress': progress,
    }
