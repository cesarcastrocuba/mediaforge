"""Plain HTTPS calls with the standard library, so tests can answer them instead of the network."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Response:
    status: int
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)  # lower-case names

    def json(self) -> Any:
        return json.loads(self.body or b"{}")


Http = Callable[[str, str, Mapping[str, str], bytes | None], Response]  # method, url, headers, body


def send(method: str, url: str, headers: Mapping[str, str], body: bytes | None) -> Response:
    request = urllib.request.Request(url, data=body, headers=dict(headers), method=method)
    try:
        with urllib.request.urlopen(request, timeout=600) as answer:
            return Response(answer.status, answer.read(), {k.lower(): v for k, v in answer.headers.items()})
    except urllib.error.HTTPError as exc:
        return Response(exc.code, exc.read(), {k.lower(): v for k, v in exc.headers.items()})
    except (urllib.error.URLError, TimeoutError) as exc:
        return Response(0, str(exc).encode())
