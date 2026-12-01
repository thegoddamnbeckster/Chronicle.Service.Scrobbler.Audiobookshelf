# -*- coding: utf-8 -*-
"""MediaInfo — immutable snapshot of a single ABS listening session moment.

Carries all the data needed to build a Chronicle scrobble payload and to
run the ProgressTracker rules.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class MediaInfo:
    """A point-in-time snapshot of what ABS is playing."""

    media_type: str           # 'audiobook' | 'podcast_episode'
    title: str
    author: str
    duration: float           # total length, seconds
    current_time: float       # playback position, seconds
    progress: float           # 0.0 – 1.0 fraction
    item_id: str              # ABS libraryItemId
    episode_id: Optional[str] = None      # set for podcast episodes
    abs_session_id: Optional[str] = None  # ABS open-session UUID

    def to_scrobble_payload(self, watched_threshold: float) -> Optional[dict]:
        """Build the body for POST /api/v1/scrobble (Chronicle's ScrobbleRequestDto).

        None for what is not reported: podcasts, for which Chronicle has no media
        type (it would file them as TV), and anything without a title.
        watched_threshold is the configured fraction, sent as watchedPercent.
        """
        if self.media_type != 'audiobook' or not self.title:
            return None
        return {
            'title': self.title,
            'mediaType': 'audiobooks',
            'progressPercent': round(min(max(self.progress, 0.0), 1.0) * 100, 2),
            'watchedPercent': round(watched_threshold * 100, 2),
            'externalIds': {'audiobookshelf': self.item_id} if self.item_id else {},
            'deviceName': 'AudiobookShelf',
        }
