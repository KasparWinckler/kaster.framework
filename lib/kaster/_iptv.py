# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import sys
import threading

from . import _items, _routes

FILENAME = "iptv.json"
TIMEOUT = 30


def _build_channel(item, url, addon_name, addon_icon, route_props):
    item_props = {
        k: v
        for k, v in (item.get("properties") or {}).items()
        if v is not None
    }
    props = route_props | item_props
    art = item.get("art") or {}

    name = str(props.get("iptv.name") or item.get("label") or addon_name)
    sub_group = props.get("iptv.group")

    channel = {
        "id": str(props.get("iptv.id") or name),
        "name": name,
        "url": url,
        "logo": str(
            props.get("iptv.logo")
            or art.get("icon")
            or art.get("thumb")
            or addon_icon
        ),
        "group": f"{addon_name};{sub_group}" if sub_group else addon_name,
        "radio": str(props.get("iptv.radio", "")).lower() == "true",
    }

    for key in ("countries", "languages", "catchup"):
        val = props.get(f"iptv.{key}")
        if val:
            channel[key] = str(val)

    return channel


def run(addon_id, addon_name, addon_icon, profile_dir):
    plugin_url = f"plugin://{addon_id}/"
    channels = []

    for route in _routes.iptv_routes():
        route_props = route.iptv or {}
        if route.kind == _routes.KIND_FOLDER:
            folder = _items.Folder(route)
            route.target(folder)
            for path, item, kind in folder:
                if kind == _routes.KIND_PLAYABLE:
                    full_url = (
                        f"{plugin_url}{path}"
                        if (not path or path.startswith("?"))
                        else path
                    )
                    channels.append(
                        _build_channel(
                            item, full_url, addon_name, addon_icon, route_props
                        )
                    )
        elif route.kind == _routes.KIND_PLAYABLE:
            full_url = f"{plugin_url}{route.get_path({})}"
            channels.append(
                _build_channel({}, full_url, addon_name, addon_icon, route_props)
            )

    payload = {
        "addon_id": addon_id,
        "provider": addon_name,
        "provider_logo": addon_icon,
        "channels": channels,
    }

    target = os.path.join(profile_dir, FILENAME)
    tmp = f"{target}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, target)
    return payload


def _jsonrpc(xbmc, method, params=None):
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    raw = xbmc.executeJSONRPC(json.dumps(payload))
    return json.loads(raw) if raw else {}


def _export_one(xbmc, get_profile, addon_id, timeout=TIMEOUT):
    thread = threading.Thread(
        target=_jsonrpc,
        args=(
            xbmc,
            "Addons.ExecuteAddon",
            {"addonid": addon_id, "params": ["iptv"], "wait": True},
        ),
        daemon=True,
    )
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError(f"Timed out exporting IPTV from '{addon_id}'.")
    return os.path.join(get_profile(addon_id), FILENAME)


def collect(get_profile, addon_id=None, timeout=TIMEOUT):
    xbmc = sys.modules.get("xbmc")
    if xbmc is None:
        return [] if addon_id is None else os.path.join(get_profile(addon_id), FILENAME)

    if addon_id is not None:
        return _export_one(xbmc, get_profile, addon_id, timeout)

    res = _jsonrpc(
        xbmc,
        "Addons.GetAddons",
        {
            "type": "xbmc.python.pluginsource",
            "enabled": True,
            "properties": ["dependencies"],
        },
    )

    results = []
    for addon in res.get("result", {}).get("addons", []):
        deps = {dep.get("addonid") for dep in addon.get("dependencies", [])}
        if "kaster.framework" not in deps:
            continue
        candidate = addon["addonid"]
        try:
            path = _export_one(xbmc, get_profile, candidate, timeout)
        except Exception:
            path = os.path.join(get_profile(candidate), FILENAME)
        if os.path.exists(path):
            results.append((candidate, path))

    return results
