# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

from dataclasses import dataclass, field

from . import _routes


class ListItem(dict):
    def __repr__(self):
        return f"ListItem({super().__repr__()})"

    def __str__(self):
        return "\n".join(self._format_items(self)) or "{}"

    @classmethod
    def as_list_item(cls, list_item):
        if isinstance(list_item, cls):
            return list_item
        if isinstance(list_item, str):
            return cls({"label": list_item})
        return cls(list_item or {})

    def hls(self, url, properties=None, drm=None, fixed_res=True):
        return self._adaptive(
            url,
            "application/vnd.apple.mpegurl",
            "hls",
            drm=drm,
            properties=properties,
            fixed_res=fixed_res,
        )

    def mpd(self, url, properties=None, drm=None, fixed_res=True):
        return self._adaptive(
            url,
            "application/dash+xml",
            "mpd",
            drm=drm,
            properties=properties,
            fixed_res=fixed_res,
        )

    @classmethod
    def _format_items(cls, mapping, level=0):
        indent = "  " * level
        lines = []

        for key, value in mapping.items():
            label = str(key).lower()
            if isinstance(value, dict):
                nested = cls._format_items(value, level + 1)
                if nested:
                    lines.append(f"{indent}{label}:")
                    lines.extend(nested)
                else:
                    lines.append(f"{indent}{label}: {{}}")
            else:
                lines.append(f"{indent}{label}: {value}")

        return lines

    @staticmethod
    def _check_inputstream(protocol, drm=None):
        return True

    def _adaptive(
        self, url, mimetype, protocol, drm=None, properties=None, fixed_res=True
    ):
        if not self._check_inputstream(protocol, drm=drm):
            raise RuntimeError(f"InputStream Adaptive ({protocol}) is not available.")

        default_props = (
            {"inputstream.adaptive.stream_selection_type": "fixed-res"}
            if fixed_res
            else {}
        )

        self.update(
            path=url,
            mimetype=mimetype,
            contentlookup=False,
            properties=default_props
            | (self.get("properties") or {})
            | (properties or {})
            | {"inputstream": "inputstream.adaptive"},
        )
        return self


@dataclass
class Folder:
    _route: _routes.Route
    _items: list = field(default_factory=list)
    _sort_methods: list = field(default_factory=list)
    cache: bool = False
    update: bool = False
    content: str = ""
    category: str = ""

    def __post_init__(self):
        if not isinstance(self._route, _routes.Route):
            raise _routes.RouteError("Folder requires a Route.")

    def __iter__(self):
        return iter(self._items)

    def __str__(self):
        header = (
            f"cache={int(self.cache)},update={int(self.update)},"
            f"content='{self.content}',category='{self.category}'"
        )

        lines = [header]
        for index, (path, list_item, kind) in enumerate(self._items):
            prefix = f"  {index} "
            indent = " " * len(prefix)

            lines.append(f"{prefix}{kind}[{path}]")
            lines.extend(f"{indent}{line}" for line in str(list_item).splitlines())

        return "\n".join(lines)

    def add_link(self, list_item, route=None, /, **query):
        resolved = self._route if route is None else _routes.resolve_route(route)

        self.add_path(
            list_item,
            resolved.get_path(query),
            resolved.kind,
        )

    def add_path(self, list_item, path, kind=_routes.KIND_PATH):
        self._items.append((path, ListItem.as_list_item(list_item), kind))
