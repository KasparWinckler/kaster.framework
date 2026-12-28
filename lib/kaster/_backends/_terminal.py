# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import sys

from .. import _iptv, _items, _routes

LOG_DEBUG = "DEBUG"
LOG_INFO = "INFO"
LOG_WARNING = "WARNING"
LOG_ERROR = "ERROR"
LOG_FATAL = "FATAL"
LOG_NONE = "NONE"


def _settings_path(addon_id=""):
    return os.path.join(get_profile(addon_id), "settings.json")


def get_handle():
    return -1


def get_info(info_id, addon_id=""):
    return (addon_id or info_id).upper()


def get_profile(addon_id=""):
    entry_dir = (
        os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv else os.getcwd()
    )
    parts = [entry_dir, ".profile"]
    if addon_id:
        parts.append(addon_id)

    path = os.path.join(*parts)
    os.makedirs(path, exist_ok=True)
    return path


def get_setting(setting_id, addon_id=""):
    path = _settings_path(addon_id)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return json.load(f).get(setting_id, "")


def set_setting(setting_id, value, addon_id=""):
    path = _settings_path(addon_id)
    data = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    data[setting_id] = str(value)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def log(message, level=LOG_INFO):
    if level != LOG_NONE:
        print(f"[{level}] {message}")


def notify(message, title=None, icon=None, time=5000, sound=True):
    heading = title if title else get_info("name")
    print(f"[NOTIFY] {heading}: {message}")


def get_input(heading="", default="", *args, **kwargs):
    prompt = f"{heading} [{default}]: " if default else f"{heading}: "
    return input(prompt).strip() or default


def check_inputstream(protocol, drm=None):
    return True


def run_folder(route, query):
    folder = _items.Folder(route)
    route.target(folder, **query)
    print(folder)


def run_playable(route, query):
    list_item = route.target(**query)
    print(_items.ListItem.as_list_item(list_item))


def run_script(route, query):
    route.target(**query)


def run(default_route):
    if sys.argv[1:2] == ["iptv"]:
        payload = _iptv.run(
            get_info("id"), get_info("name"), get_info("icon"), get_profile()
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    query_string = sys.argv[1] if len(sys.argv) > 1 else ""
    clean_qs = query_string.removeprefix("?")
    route, query = _routes.parse_query(clean_qs, default_route)

    print(query_string, route, query, sep="\n")

    if route.kind == _routes.KIND_FOLDER:
        run_folder(route, query)
    elif route.kind == _routes.KIND_PLAYABLE:
        run_playable(route, query)
    elif route.kind == _routes.KIND_PATH:
        run_script(route, query)
    else:
        raise _routes.RouteError(f"Unknown route kind '{route.kind}'.")
