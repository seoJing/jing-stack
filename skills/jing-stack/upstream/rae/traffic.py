# MIT (c) 2025 kalil0321. See LICENSE in this folder.
# Adapted from kalil0321/reverse-api-engineer@dca472c9d3ac82ec568c71670dd68b83a2abfd19
# src/reverse_api/isolation/traffic.py:41-72,85-129. Jing Stack selects one
# exact route in a reviewed subset and retains only response counts by status.

from __future__ import annotations

from urllib.parse import urlsplit

_STATIC_MEDIA = ("image/", "font/", "video/", "audio/", "text/css", "application/wasm", "application/font")
_STATIC_SUFFIXES = (
    ".js",
    ".mjs",
    ".css",
    ".map",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".avif",
    ".svg",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".eot",
    ".mp4",
    ".webm",
    ".mp3",
    ".wasm",
)


def _static(path: str, response_media: str | None) -> bool:
    if response_media and (response_media.endswith(("/json", "+json")) or response_media == "text/html"):
        return False
    if response_media and (response_media.startswith(_STATIC_MEDIA) or "javascript" in response_media or "ecmascript" in response_media):
        return True
    return path.lower().endswith(_STATIC_SUFFIXES)


def observe(entries, *, service, method, path):
    """Count one same-origin route. No strings from the entries leave this function."""
    origin = urlsplit(service)
    counts = {}
    for entry in entries:
        request = entry.get("request") if isinstance(entry, dict) else None
        if not isinstance(request, dict) or not isinstance(request.get("url"), str):
            continue
        kind = entry.get("_resourceType")
        if "_webSocketMessages" in entry or (isinstance(kind, str) and kind.lower() == "websocket"):
            continue
        url = request["url"]
        if not url.isprintable() or not url.startswith(origin.scheme + "://"):
            continue
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        if not parts.netloc.isascii() or parts.netloc.lower() != origin.netloc.lower() or parts.path != path:
            continue
        if request.get("method") != method:
            continue
        response = entry["response"] if isinstance(entry.get("response"), dict) else {}
        content = response["content"] if isinstance(response.get("content"), dict) else {}
        mime = content.get("mimeType")
        media = mime.split(";", 1)[0].strip().lower() if isinstance(mime, str) else None
        if _static(parts.path, media):
            continue
        status = response.get("status")
        status = status if type(status) is int and 100 <= status <= 599 else None
        counts[status] = counts.get(status, 0) + 1
    # Sort by status, not by which response happened to appear first.
    return [{"status": code, "count": counts[code]} for code in sorted(counts, key=lambda s: s or 600)]
