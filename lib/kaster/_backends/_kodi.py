# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys
import traceback

import inputstreamhelper
import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from .. import _items, _routes

LOG_DEBUG = xbmc.LOGDEBUG
LOG_INFO = xbmc.LOGINFO
LOG_WARNING = xbmc.LOGWARNING
LOG_ERROR = xbmc.LOGERROR
LOG_FATAL = xbmc.LOGFATAL
LOG_NONE = xbmc.LOGNONE


def get_handle():
    return int(sys.argv[1]) if len(sys.argv) > 1 else -1


def _get_addon(addon_id=""):
    return xbmcaddon.Addon(addon_id) if addon_id else xbmcaddon.Addon()


def get_info(info_id, addon_id=""):
    return _get_addon(addon_id).getAddonInfo(info_id)


def get_profile(addon_id=""):
    path = xbmcvfs.translatePath(get_info("profile", addon_id))
    os.makedirs(path, exist_ok=True)
    return path


def get_setting(setting_id, addon_id=""):
    return _get_addon(addon_id).getSetting(setting_id)


def set_setting(setting_id, value, addon_id=""):
    _get_addon(addon_id).setSetting(setting_id, value)


def log(message, level=LOG_INFO):
    xbmc.log(f"[{get_info('id')}] {message}", level)


def notify(message, title=None, icon=None, time=5000, sound=True):
    xbmcgui.Dialog().notification(
        title if title else get_info("name"),
        message,
        icon=icon if icon else get_info("icon"),
        time=time,
        sound=sound,
    )


def get_input(
    heading="",
    default="",
    type=xbmcgui.INPUT_ALPHANUM,
    option=0,
    autoclose=0,
):
    return xbmcgui.Dialog().input(heading, default, type, option, autoclose)


def check_inputstream(protocol, drm=None):
    return inputstreamhelper.Helper(protocol, drm=drm).check_inputstream()


def addon_item(item, addon_id=""):
    base = {"label": item} if isinstance(item, str) else dict(item)
    icon = get_info("icon", addon_id)
    fanart = get_info("fanart", addon_id)
    art = {
        k: v
        for k, v in {
            "icon": icon,
            "fanart": fanart,
            "thumb": fanart or icon,
        }.items()
        if v
    }
    base["art"] = art | (base.get("art") or {})
    return base


def _compile_api(instance=None, registry=None):
    instance = instance or xbmcgui.ListItem(offscreen=True)
    registry = registry or {}

    class_name = instance.__class__.__name__
    class_methods = registry.setdefault(class_name, {})

    for name in dir(instance):
        prefix = name[:3]
        target = name[3:]
        postfix = target.lower()

        if prefix == "get" and postfix.endswith("infotag"):
            infotag = getattr(instance, name)()
            class_methods[postfix] = ("infotag", name)
            _compile_api(instance=infotag, registry=registry)

        elif prefix == "add" and postfix.endswith("stream"):
            get_stream_detail = getattr(xbmc, f"{target}Detail", None)
            if get_stream_detail is not None:
                class_methods[postfix] = ("stream", name, get_stream_detail)

        elif prefix in ("add", "set"):
            class_methods[postfix] = name

    return registry


_API = _compile_api()


class ListItem(_items.ListItem):
    @classmethod
    def _apply_api(cls, instance, kwargs, parent_path=""):
        class_name = instance.__class__.__name__
        class_map = _API.get(class_name, {})

        for key, value in kwargs.items():
            if value is None:
                continue

            name = key.lower()
            path = f"{parent_path}.{key}" if parent_path else key

            try:
                action = class_map[name]

                if isinstance(action, tuple) and action[0] == "infotag":
                    get_info_tag = action[1]
                    infotag = getattr(instance, get_info_tag)()
                    cls._apply_api(infotag, value, parent_path=path)
                elif isinstance(action, tuple) and action[0] == "stream":
                    add_stream_detail, get_stream_detail = action[1:]
                    streams = value if isinstance(value, list) else [value]
                    for stream in streams:
                        getattr(instance, add_stream_detail)(
                            get_stream_detail(**stream)
                        )
                else:
                    method = getattr(instance, action)
                    if isinstance(value, tuple):
                        method(*value)
                    else:
                        method(value)
            except Exception as e:
                log(f"Could not apply {path}={value}: {e}", LOG_WARNING)

        return instance

    def _build(self):
        listitem = xbmcgui.ListItem(offscreen=True)
        return self._apply_api(listitem, self)


def run_folder(route, query, plugin_url, handle):
    folder = _items.Folder(route)
    succeeded = False

    try:
        route.target(folder, **query)

        if folder.content:
            xbmcplugin.setContent(handle, folder.content)
        if folder.category:
            xbmcplugin.setPluginCategory(handle, folder.category)

        directory_items = []
        for path, list_item, kind in folder:
            if not path or path.startswith("?"):
                path = f"{plugin_url}{path}"
            built_item = ListItem.as_list_item(list_item)._build()
            built_item.setProperty(
                "IsPlayable", "true" if kind == _routes.KIND_PLAYABLE else "false"
            )
            directory_items.append((path, built_item, kind == _routes.KIND_FOLDER))

        xbmcplugin.addDirectoryItems(handle, directory_items, len(directory_items))

        succeeded = bool(len(directory_items))

    finally:
        xbmcplugin.endOfDirectory(
            handle,
            succeeded=succeeded,
            updateListing=folder.update,
            cacheToDisc=folder.cache,
        )


def run_playable(route, query, handle):
    list_item = ListItem()
    path = None

    try:
        list_item = ListItem.as_list_item(route.target(**query))

        path = list_item.get("path")
        if not path:
            raise ValueError("Missing stream path.")

    finally:
        built_item = list_item._build()
        if handle >= 0:
            xbmcplugin.setResolvedUrl(handle, bool(path), built_item)
        elif path:
            xbmc.Player().play(path, built_item)


def run_script(route, query):
    route.target(**query)


def run(default_route):
    plugin_url = sys.argv[0] if sys.argv else ""
    handle = get_handle()
    query_string = sys.argv[2] if len(sys.argv) > 2 else ""

    route = None
    query = None

    try:
        clean_qs = query_string.removeprefix("?")
        route, query = _routes.parse_query(clean_qs, default_route)

        if route.kind == _routes.KIND_FOLDER:
            run_folder(route, query, plugin_url, handle)
        elif route.kind == _routes.KIND_PLAYABLE:
            run_playable(route, query, handle)
        elif route.kind == _routes.KIND_PATH:
            run_script(route, query)
        else:
            raise _routes.RouteError(f"Unknown route kind '{route.kind}'.")
    except Exception as e:
        log(
            f"Query string: {query_string}\n"
            f"Route: {route}\n"
            f"Query: {query}\n"
            f"{traceback.format_exc().rstrip()}",
            LOG_ERROR,
        )
        notify(str(e) or type(e).__name__)
