# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys

_THIRD_PARTY_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), os.pardir, "_third_party")
)
if _THIRD_PARTY_DIR not in sys.path:
    sys.path.insert(0, _THIRD_PARTY_DIR)

from . import _routes
from ._http_cache import HttpCache
from ._items import Folder, ListItem
from ._routes import Route, RouteError

try:
    import xbmc
except ImportError:
    from ._backends import _terminal as _backend
else:
    from ._backends import _kodi as _backend

HttpCache._get_profile = staticmethod(_backend.get_profile)
ListItem._check_inputstream = staticmethod(_backend.check_inputstream)

LOG_DEBUG = _backend.LOG_DEBUG
LOG_INFO = _backend.LOG_INFO
LOG_WARNING = _backend.LOG_WARNING
LOG_ERROR = _backend.LOG_ERROR
LOG_FATAL = _backend.LOG_FATAL
LOG_NONE = _backend.LOG_NONE

check_inputstream = _backend.check_inputstream
get_handle = _backend.get_handle
get_info = _backend.get_info
get_input = _backend.get_input
get_profile = _backend.get_profile
get_setting = _backend.get_setting
log = _backend.log
notify = _backend.notify
run = _backend.run
set_setting = _backend.set_setting

_INFOTAG_PLOTS = {
    "videoinfotag": "plot",
    "musicinfotag": "comment",
    "gameinfotag": "overview",
}


def addon_item(item, addon_id=""):
    base = (
        ListItem(label=item, videoinfotag={"plot": item})
        if isinstance(item, str)
        else ListItem(item)
    )

    art = dict(base.get("art") or {})
    art.setdefault("icon", get_info("icon", addon_id))
    art.setdefault("fanart", get_info("fanart", addon_id))
    art.setdefault("thumb", art["icon"] or art["fanart"])
    base["art"] = art

    label = base.get("label")
    if label:
        for tag, field in _INFOTAG_PLOTS.items():
            info = base.get(tag)
            if isinstance(info, dict):
                base[tag] = {field: label} | info

    return base


def folder(route_id=None):
    return _routes.route(_routes.KIND_FOLDER, route_id)


def playable(route_id=None):
    return _routes.route(_routes.KIND_PLAYABLE, route_id)


def script(route_id=None):
    return _routes.route(_routes.KIND_PATH, route_id)


# ---------------------------------------------------------------------------
# Deprecated API (scheduled for removal)
# ---------------------------------------------------------------------------


def http_cache(name="http_cache", expire_after=600, cache_control=True, **kwargs):
    log(
        "kaster.http_cache() is deprecated and will be removed in a future release; "
        "use kaster.HttpCache() instead.",
        LOG_WARNING,
    )
    return HttpCache(
        name=name,
        expire_after=expire_after,
        cache_control=cache_control,
        **kwargs,
    )


def purge_http_cache(name="http_cache", expired_only=True):
    log(
        "kaster.purge_http_cache() is deprecated and will be removed in a future release; "
        "use HttpCache.purge() instead.",
        LOG_WARNING,
    )
    with HttpCache(name) as cache:
        cache.purge(expired_only=expired_only)


__all__ = [
    "LOG_DEBUG",
    "LOG_ERROR",
    "LOG_FATAL",
    "LOG_INFO",
    "LOG_NONE",
    "LOG_WARNING",
    "Folder",
    "HttpCache",
    "ListItem",
    "Route",
    "RouteError",
    "addon_item",
    "check_inputstream",
    "folder",
    "get_handle",
    "get_info",
    "get_input",
    "get_profile",
    "get_setting",
    "http_cache",
    "log",
    "notify",
    "playable",
    "purge_http_cache",
    "run",
    "script",
    "set_setting",
]
