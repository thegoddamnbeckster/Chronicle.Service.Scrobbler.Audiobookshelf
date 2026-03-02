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

    def to_scrobble_payload(self) -> dict:
        """Build the dict expected by POST /api/v1/scrobble."""
        payload: dict = {
            'media_type': self.media_type,
            'title': self.title,
            'author': self.author,
            'duration': self.duration,
            'progress': round(self.progress * 100, 2),  # Chronicle expects %
            'current_time': self.current_time,
            'external_id': self.item_id,
            'source': 'audiobookshelf',
        }
        if self.episode_id:
            payload['episode_id'] = self.episode_id
        if self.abs_session_id:
            payload['session_id'] = self.abs_session_id
        return payload
