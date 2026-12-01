"""The "finished" setting and the report sent to Chronicle."""
import os
import tempfile
import unittest

from lib.config import Config
from lib.media_info import MediaInfo


def _config(line=None):
    handle, path = tempfile.mkstemp(suffix='.ini')
    with os.fdopen(handle, 'w') as f:
        f.write('[scrobbler]\n' + ('watched_threshold = %s\n' % line if line is not None else ''))
    try:
        return Config(path)
    finally:
        os.remove(path)


def _media(**kw):
    values = dict(media_type='audiobook', title='A Book', author='Someone', duration=100.0,
                  current_time=50.0, progress=0.5, item_id='li_1')
    values.update(kw)
    return MediaInfo(**values)


class TestWatchedThreshold(unittest.TestCase):
    def test_default_is_98_percent(self):
        self.assertEqual(_config().watched_threshold, 0.98)

    def test_fraction_or_percentage(self):
        self.assertEqual(_config('0.9').watched_threshold, 0.9)
        self.assertEqual(_config('90').watched_threshold, 0.9)

    def test_unusable_values_fall_back(self):
        for value in ('abc', '0', '-1', '101'):
            self.assertEqual(_config(value).watched_threshold, 0.98, value)


class TestPayload(unittest.TestCase):
    def test_uses_chronicles_field_names(self):
        self.assertEqual(_media().to_scrobble_payload(0.98), {
            'title': 'A Book', 'mediaType': 'audiobooks', 'progressPercent': 50.0,
            'watchedPercent': 98.0, 'externalIds': {'audiobookshelf': 'li_1'},
            'deviceName': 'AudiobookShelf'})

    def test_reaching_the_threshold_compares_equal(self):
        payload = _media(progress=0.98).to_scrobble_payload(0.98)
        self.assertGreaterEqual(payload['progressPercent'], payload['watchedPercent'])

    def test_podcasts_and_untitled_items_are_not_reported(self):
        self.assertIsNone(_media(media_type='podcast_episode').to_scrobble_payload(0.98))
        self.assertIsNone(_media(title='').to_scrobble_payload(0.98))


if __name__ == '__main__':
    unittest.main()
