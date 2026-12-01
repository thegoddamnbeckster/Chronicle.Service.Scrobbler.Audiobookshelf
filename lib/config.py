# -*- coding: utf-8 -*-
"""Configuration loader for the AudiobookShelf scrobbler.

Reads config.ini from the same directory as service.py and exposes
typed properties. Every setting has a safe default so the service can
start even with a minimal config file.
"""

import configparser
import os

DEFAULT_WATCHED_THRESHOLD = 0.98

_DEFAULT_CONFIG = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'config.ini',
)


class Config:
    """Typed wrapper around configparser."""

    def __init__(self, path: str = _DEFAULT_CONFIG):
        self._cfg = configparser.ConfigParser()
        read = self._cfg.read(path)
        if not read:
            print('[AbsScrobbler] WARNING: config.ini not found at {0}; using defaults'.format(path))

    # ── Chronicle ───────────────────────────────────────────────────────────

    @property
    def chronicle_url(self) -> str:
        return self._cfg.get('chronicle', 'url', fallback='http://localhost:8080')

    @property
    def chronicle_api_key(self) -> str:
        return self._cfg.get('chronicle', 'api_key', fallback='')

    # ── AudiobookShelf ──────────────────────────────────────────────────────

    @property
    def abs_url(self) -> str:
        return self._cfg.get('audiobookshelf', 'url', fallback='http://localhost:13378')

    @property
    def abs_token(self) -> str:
        return self._cfg.get('audiobookshelf', 'token', fallback='')

    @property
    def abs_username(self) -> str:
        return self._cfg.get('audiobookshelf', 'username', fallback='')

    # ── Scrobbler behaviour ─────────────────────────────────────────────────

    @property
    def webhook_port(self) -> int:
        return self._cfg.getint('scrobbler', 'webhook_port', fallback=9876)

    @property
    def polling_enabled(self) -> bool:
        return self._cfg.getboolean('scrobbler', 'polling_enabled', fallback=False)

    @property
    def poll_interval(self) -> int:
        return self._cfg.getint('scrobbler', 'poll_interval', fallback=30)

    @property
    def watched_threshold(self) -> float:
        """Fraction listened (up to 1.0) at which an item counts as finished. It goes
        to Chronicle with every report. A percentage such as 98 is read as 0.98."""
        try:
            value = self._cfg.getfloat('scrobbler', 'watched_threshold',
                                       fallback=DEFAULT_WATCHED_THRESHOLD)
        except ValueError:
            return DEFAULT_WATCHED_THRESHOLD
        if 1 < value <= 100:
            value /= 100
        return value if 0.01 <= value <= 1 else DEFAULT_WATCHED_THRESHOLD

    @property
    def min_scrobble_interval(self) -> int:
        return self._cfg.getint('scrobbler', 'min_scrobble_interval', fallback=30)

    @property
    def log_level(self) -> str:
        return self._cfg.get('scrobbler', 'log_level', fallback='INFO')
