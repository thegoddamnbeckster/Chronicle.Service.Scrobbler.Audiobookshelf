#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""service.chronicle.audiobookshelf.scrobbler — entry point.

Starts a webhook HTTP server that receives AudiobookShelf playback
events and scrobbles progress to Chronicle.  An optional polling mode
queries the ABS open-sessions API periodically as a fallback.

Usage:
    python service.py [--config /path/to/config.ini]

Configuration is read from config.ini in the same directory by default.
See config.ini.example for all available options.
"""

import argparse
import signal
import threading
import time

from lib.config import Config
from lib.logger import Logger
from lib.abs_client import AbsClient
from lib.chronicle_client import ChronicleClient
from lib.media_info import MediaInfo
from lib.progress_tracker import ProgressTracker
from lib.webhook_server import WebhookServer

log = Logger('service')


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Chronicle AudiobookShelf Scrobbler'
    )
    parser.add_argument(
        '--config', default=None,
        help='Path to config.ini (default: config.ini next to service.py)',
    )
    args = parser.parse_args()

    config = Config(args.config) if args.config else Config()
    client = ChronicleClient(config)
    abs_client = AbsClient(config)
    tracker = ProgressTracker(config)
    lock = threading.Lock()
    stop_event = threading.Event()

    # ── startup health checks ────────────────────────────────────────────────
    if not client.test_connection():
        log.warning('Chronicle unreachable — scrobbles will retry automatically')
    if not abs_client.ping():
        log.warning('AudiobookShelf unreachable — check abs_url and token in config.ini')

    # ── event handler ────────────────────────────────────────────────────────

    def on_event(event: dict) -> None:
        """Called by the webhook server (or poller) for every ABS event."""
        media: MediaInfo | None = abs_client.build_media_info(event)
        if media is None:
            return

        etype = event.get('type', 'progress')
        now = time.monotonic()

        with lock:
            if not tracker.has_session or tracker._state.item_id != media.item_id:
                tracker.start_session(media)

            if etype == 'session_end':
                # Item finished — send a final 100 % scrobble then close session
                payload = media.to_scrobble_payload(config.watched_threshold)
                tracker.end_session()
            elif tracker.should_scrobble(media, now):
                payload = media.to_scrobble_payload(config.watched_threshold)
            else:
                return  # no scrobble due yet

        if payload is None:
            log.debug('Not reported: {0}'.format(media.media_type))
            return

        # A finished book, or one past the watched threshold, is kept and sent again if Chronicle cannot take it now;
        # a progress report is not, as the next one supersedes it.
        final = etype == 'session_end' or media.progress >= config.watched_threshold
        ok = client.scrobble(payload, keep_if_failed=final)
        if ok:
            with lock:
                if tracker.has_session:
                    tracker.record_scrobble(media, now)

    # ── webhook server ───────────────────────────────────────────────────────
    server = WebhookServer(config, on_event)
    server_thread = threading.Thread(
        target=server.serve_forever,
        name='ABS-Webhook',
        daemon=True,
    )
    server_thread.start()
    log.info('Webhook server listening on port {0}'.format(config.webhook_port))

    # ── kept reports ─────────────────────────────────────────────────────────
    def retry_loop() -> None:
        while not stop_event.wait(60):
            if client.pending_count:
                try:
                    client.retry_pending()
                except Exception as exc:
                    log.error('Retry error: {0}'.format(exc))

    threading.Thread(target=retry_loop, name='ABS-Retry', daemon=True).start()
    # ── optional polling ─────────────────────────────────────────────────────
    if config.polling_enabled:
        poll_interval = config.poll_interval

        def poll_loop() -> None:
            log.info('Polling mode enabled — interval {0}s'.format(poll_interval))
            while not stop_event.is_set():
                try:
                    for event in abs_client.get_active_sessions():
                        on_event(event)
                except Exception as exc:
                    log.error('Poll error: {0}'.format(exc))
                stop_event.wait(poll_interval)

        poll_thread = threading.Thread(
            target=poll_loop,
            name='ABS-Poller',
            daemon=True,
        )
        poll_thread.start()

    # ── signal handling ──────────────────────────────────────────────────────
    def _shutdown(sig, _frame) -> None:
        log.info('Received signal {0} — shutting down'.format(sig))
        stop_event.set()
        server.shutdown()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    log.info('Chronicle AudiobookShelf Scrobbler running. Press Ctrl+C to stop.')
    stop_event.wait()
    log.info('Stopped.')


if __name__ == '__main__':
    main()
