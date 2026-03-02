# -*- coding: utf-8 -*-
"""ProgressTracker — decides when a scrobble update should be sent.

Mirrors the three-rule logic from the Kodi scrobbler:

  Rule 1 — Timed interval  : scrobble every N seconds (min_scrobble_interval).
  Rule 2 — Seek / delta    : scrobble immediately when progress jumps ≥ 5 %
                             (catches seeks and chapter skips).
  Rule 3 — Watched threshold: fire exactly once when progress crosses the
                             configured threshold (default 80 %).
"""

import time
from dataclasses import dataclass, field
from typing import Optional

from lib.config import Config
from lib.media_info import MediaInfo
from lib.logger import Logger

log = Logger('progress_tracker')

_DELTA_THRESHOLD = 0.05  # 5 % progress jump triggers Rule 2


@dataclass
class _PlaybackState:
    item_id: str
    last_scrobble_time: float = field(default_factory=time.monotonic)
    last_progress: float = 0.0
    threshold_sent: bool = False


class ProgressTracker:
    """Stateful tracker for a single ABS listening session."""

    def __init__(self, config: Config):
        self._interval: int = config.min_scrobble_interval
        self._threshold: float = config.watched_threshold
        self._state: Optional[_PlaybackState] = None

    # ── public ──────────────────────────────────────────────────────────────

    @property
    def has_session(self) -> bool:
        return self._state is not None

    def start_session(self, media: MediaInfo) -> None:
        self._state = _PlaybackState(item_id=media.item_id)
        log.info('Session started — "{0}"'.format(media.title))

    def end_session(self) -> None:
        log.info('Session ended')
        self._state = None

    def should_scrobble(self, media: MediaInfo, now: float) -> bool:
        """Return True if any rule says a scrobble is due."""
        s = self._state
        if s is None:
            return False

        # Rule 1 — timed interval
        if now - s.last_scrobble_time >= self._interval:
            log.debug('Rule 1 (interval) triggered at {0:.0f}s elapsed'.format(
                now - s.last_scrobble_time))
            return True

        # Rule 2 — large progress jump (seek / chapter skip)
        delta = abs(media.progress - s.last_progress)
        if delta >= _DELTA_THRESHOLD:
            log.debug('Rule 2 (delta {0:.1%}) triggered'.format(delta))
            return True

        # Rule 3 — watched-threshold crossing (one-shot)
        if not s.threshold_sent and media.progress >= self._threshold:
            log.debug('Rule 3 (threshold {0:.0%}) triggered'.format(self._threshold))
            return True

        return False

    def record_scrobble(self, media: MediaInfo, now: float) -> None:
        """Call after a successful scrobble to update internal state."""
        s = self._state
        if s is None:
            return
        s.last_scrobble_time = now
        s.last_progress = media.progress
        if media.progress >= self._threshold:
            s.threshold_sent = True
        log.debug('Scrobble recorded — progress {0:.1%}'.format(media.progress))
