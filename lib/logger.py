# -*- coding: utf-8 -*-
"""Thin wrapper around Python's stdlib logging module.

Every message is tagged [AbsScrobbler][<component>] for easy grepping.
The root logger is configured once at import time; callers just
instantiate Logger('component_name') and call .info() / .debug() etc.
"""

import logging
import sys

_PREFIX = '[AbsScrobbler]'

# Configure root logger once.
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(
    logging.Formatter('%(asctime)s %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
)
logging.getLogger().addHandler(_handler)
logging.getLogger().setLevel(logging.DEBUG)


class Logger:
    """Component-scoped logger backed by Python's logging."""

    def __init__(self, component: str = ''):
        tag = '[{0}]'.format(component) if component else ''
        self._tag = _PREFIX + tag
        name = 'chronicle.abs' + ('.' + component if component else '')
        self._log = logging.getLogger(name)

    def debug(self, msg: str) -> None:
        self._log.debug('%s %s', self._tag, msg)

    def info(self, msg: str) -> None:
        self._log.info('%s %s', self._tag, msg)

    def warning(self, msg: str) -> None:
        self._log.warning('%s %s', self._tag, msg)

    def error(self, msg: str) -> None:
        self._log.error('%s %s', self._tag, msg)
