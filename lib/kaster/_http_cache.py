# SPDX-FileCopyrightText: 2026-present Kaspar Winckler
# SPDX-License-Identifier: GPL-3.0-or-later

import os

import requests_cache
import ua_generator


class HttpCache(requests_cache.CachedSession):
    _get_profile = None

    def __init__(
        self, name="http_cache", expire_after=600, cache_control=True, **kwargs
    ):
        headers = kwargs.pop("headers", None) or {}
        cache_path = os.path.join(self._get_profile(), name)
        super().__init__(
            cache_name=cache_path,
            expire_after=expire_after,
            cache_control=cache_control,
            **kwargs,
        )
        if not any(k.lower() == "user-agent" for k in headers):
            self.headers.update(ua_generator.generate().headers.get())
        self.headers.update(headers)

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            self.purge()
        finally:
            super().__exit__(exc_type, exc_val, exc_tb)

    def purge(self, expired_only=True):
        if expired_only:
            self.cache.delete(expired=True)
        else:
            self.cache.clear()
