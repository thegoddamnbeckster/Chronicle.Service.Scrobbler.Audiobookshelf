# -*- coding: utf-8 -*-
"""A report Chronicle could not take is kept and sent again; one it refused is not."""

import io
import json
import unittest
import urllib.error
from unittest import mock

from lib.chronicle_client import ChronicleClient


class _Config:
    chronicle_url = 'http://chronicle.test'
    chronicle_api_key = 'k'


class _Ok:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_error(code):
    return urllib.error.HTTPError('http://chronicle.test', code, 'x', {}, io.BytesIO(b''))


class RetryTests(unittest.TestCase):

    def setUp(self):
        self.client = ChronicleClient(_Config())
        self.sent = []

    def _urlopen(self, outcomes):
        def fake(req, timeout=None):
            self.sent.append(json.loads(req.data.decode('utf-8')))
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return _Ok()
        return mock.patch('urllib.request.urlopen', side_effect=fake)

    def test_a_finished_book_sent_while_chronicle_is_down_is_sent_again_with_its_own_time(self):
        with self._urlopen([urllib.error.URLError('refused'), _Ok()]):
            self.assertFalse(self.client.scrobble({'title': 'Dune'}, keep_if_failed=True))
            self.assertEqual(1, self.client.pending_count)
            self.assertEqual(1, self.client.retry_pending())
        self.assertEqual(0, self.client.pending_count)
        self.assertEqual(self.sent[0]['timestamp'], self.sent[1]['timestamp'])

    def test_a_progress_report_is_not_kept(self):
        with self._urlopen([urllib.error.URLError('refused')]):
            self.client.scrobble({'title': 'Dune'})
        self.assertEqual(0, self.client.pending_count)

    def test_a_report_chronicle_refused_is_not_kept(self):
        with self._urlopen([_http_error(400)]):
            self.client.scrobble({'title': 'Dune'}, keep_if_failed=True)
        self.assertEqual(0, self.client.pending_count)

    def test_retrying_stops_at_the_first_that_still_fails_and_keeps_the_order(self):
        with self._urlopen([_http_error(503), _http_error(503), _http_error(503), _Ok(), _Ok()]):
            self.client.scrobble({'title': 'A'}, keep_if_failed=True)
            self.client.scrobble({'title': 'B'}, keep_if_failed=True)
            self.assertEqual(0, self.client.retry_pending())
            self.assertEqual(2, self.client.retry_pending())
        self.assertEqual(['A', 'B', 'A', 'A', 'B'], [p['title'] for p in self.sent])


if __name__ == '__main__':
    unittest.main()
