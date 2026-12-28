# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

import inspect
import urllib.parse
from dataclasses import dataclass

KIND_FOLDER = "Folder"
KIND_PATH = "Path"
KIND_PLAYABLE = "Playable"

_ROUTE_QARG = "_"
_ROUTES = {}


class RouteError(Exception):
    pass


def _normalize_iptv(iptv):
    if not iptv:
        return None
    if iptv is True:
        return {}

    normalized = {}
    for key, value in iptv.items():
        if value is None:
            continue
        prop_key = key if key.startswith("iptv.") else f"iptv.{key}"
        normalized[prop_key] = (
            "true" if value is True else ("false" if value is False else str(value))
        )
    return normalized


@dataclass(frozen=True)
class Route:
    route_id: str
    kind: str
    target: object
    qargs: tuple
    iptv: dict | None = None

    def __str__(self):
        args = ", ".join(self.qargs)
        return f"{self.kind}:'{self.route_id}'({args})"

    def get_path(self, query):
        routed_query = {_ROUTE_QARG: self.route_id}
        routed_query.update(self.get_query(query))
        return f"?{urllib.parse.urlencode(routed_query)}"

    def get_query(self, query):
        filtered = {}
        unsupported = []

        for key, value in query.items():
            if value is None:
                continue

            if key not in self.qargs:
                unsupported.append(key)
                continue

            filtered[key] = str(value)

        if unsupported:
            raise RouteError(
                f"Unsupported arguments for '{self.route_id}': {', '.join(unsupported)}."
            )

        return filtered


def _get_qargs(target, kind):
    sig = inspect.signature(target)
    params = list(sig.parameters.values())

    if kind == KIND_FOLDER:
        if (
            not params
            or params[0].kind
            not in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )
            or params[0].default is not inspect.Parameter.empty
        ):
            raise RouteError(
                f"Invalid folder signature for '{target.__name__}': "
                "first parameter must be a required folder."
            )
        params.pop(0)

    qargs = []
    for param in params:
        if param.name == _ROUTE_QARG:
            raise RouteError(
                f"Invalid query parameter in '{target.__name__}': "
                f"'{_ROUTE_QARG}' is reserved."
            )
        if not (
            param.kind
            in (
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            )
            and param.default is not inspect.Parameter.empty
            and (param.default is None or isinstance(param.default, str))
        ):
            raise RouteError(
                f"Invalid query parameter '{param.name}' in '{target.__name__}': "
                "must accept a keyword argument with a string or None default."
            )

        qargs.append(param.name)

    return tuple(qargs)


def parse_query(query_string, default_route):
    clean_qs = query_string.removeprefix("?")
    raw_query = dict(urllib.parse.parse_qsl(clean_qs, keep_blank_values=True))

    route_arg = raw_query.pop(_ROUTE_QARG, None)
    route = resolve_route(default_route if route_arg is None else route_arg)
    if route_arg is None and "content_type" not in route.qargs:
        raw_query.pop("content_type", None)
    query = route.get_query(raw_query)

    return route, query


def resolve_route(route):
    if isinstance(route, Route):
        return route

    if isinstance(route, str):
        resolved = _ROUTES.get(route)
        if resolved is None:
            raise RouteError(f"Route '{route}' not registered.")
        return resolved

    if callable(route):
        resolved = getattr(route, "route", None)
        if resolved is None:
            raise RouteError(f"Function '{route}' not registered.")
        return resolved

    raise RouteError(f"Unknown route '{route}'.")


def iptv_routes():
    return [r for r in _ROUTES.values() if r.iptv is not None]


def route(kind, route_id=None, *, iptv=None):
    if callable(route_id):
        return route(kind, iptv=iptv)(route_id)

    normalized_iptv = _normalize_iptv(iptv)

    def register(target):
        resolved_id = target.__name__ if route_id is None else route_id

        if resolved_id in _ROUTES:
            raise RouteError(f"Route '{resolved_id}' already registered.")

        route = Route(
            route_id=resolved_id,
            kind=kind,
            target=target,
            qargs=_get_qargs(target, kind),
            iptv=normalized_iptv,
        )
        _ROUTES[resolved_id] = route
        target.route = route
        return target

    return register
