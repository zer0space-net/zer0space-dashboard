"""Reverse proxy for the zer0space trading agent.

The agent (https://github.com/zer0space-net/zer0space-trading-agent) analyses a
fixed list of stocks and places **paper** orders after a manual approval. It has
no login of its own. This dashboard gates ``/trading`` and forwards it —

    /trading, /trading/<path>   -> TRADING_URL

The arrangement is the one :mod:`src.music` uses, with one difference that
matters: **a session is not enough.** Every signed-in user sees the sidebar
entry, but only the one admin account named in ``TRADING_OWNER`` gets through.
Everyone else gets a "no access" page. The agent repeats the same check on the
identity headers set here, so a mistake on one side does not open the door.

Request headers are an allow list, not a strip list: the agent needs three of
them, and anything else a client sends (a forged identity header above all, the
session cookie as well) has no business reaching it.
"""

from __future__ import annotations

import hmac
from typing import Any, Mapping

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response

from . import config

_REQUEST_ALLOW = ("accept", "content-type", "x-zer0space-request")
# No set-cookie: the agent must not be able to touch the dashboard's session.
_RESPONSE_ALLOW = (
    "cache-control",
    "content-security-policy",
    "content-type",
    "etag",
    "last-modified",
    "referrer-policy",
    "x-content-type-options",
)

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            # The chat waits for a model answer, so reading may take a while.
            timeout=httpx.Timeout(connect=10.0, read=180.0, write=30.0, pool=10.0),
            limits=httpx.Limits(max_connections=16, max_keepalive_connections=4),
            follow_redirects=False,
        )
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None


def is_owner(session: Mapping[str, Any]) -> bool:
    """Only the admin account named in TRADING_OWNER. Unset means nobody."""
    username = str(session.get("username") or "")
    return (
        bool(config.TRADING_OWNER)
        and session.get("role") == "admin"
        and hmac.compare_digest(username.encode(), config.TRADING_OWNER.encode())
    )


def _error(status: int, code: str, message: str) -> JSONResponse:
    """An error from the gateway itself. ``x-trading-error`` tells main.py so.

    Unavailable is a 503 and never a 502: Cloudflare replaces a 502 from the
    origin with its own "Bad gateway" page, which hides the reason.
    """
    return JSONResponse(
        {"error": message, "code": code}, status_code=status, headers={"x-trading-error": code}
    )


async def proxy(request: Request, subpath: str, session: Mapping[str, Any]) -> Response:
    """Forward ``request`` for the owner. The caller has checked :func:`is_owner`."""
    # httpx resolves dot segments, so reject them instead of normalising quietly.
    if any(segment in ("..", ".") for segment in subpath.split("/")):
        return _error(400, "TRADING_BAD_PATH", "Invalid path")

    headers = {name: request.headers[name] for name in _REQUEST_ALLOW if name in request.headers}
    headers |= {
        "authorization": f"Bearer {config.TRADING_SERVICE_TOKEN}",
        "x-zer0space-user": str(session["user_id"]),
        "x-zer0space-username": str(session["username"]),
        "x-zer0space-role": str(session["role"]),
        "x-forwarded-prefix": config.TRADING_PATH,
    }
    try:
        upstream = await client().request(
            request.method,
            f"{config.TRADING_URL}/{subpath}",
            params=request.query_params,
            headers=headers,
            content=await request.body(),
        )
    except httpx.RequestError as err:
        print(f"[trading] upstream unreachable: {type(err).__name__}")
        return _error(503, "TRADING_UNREACHABLE", "The trading agent is temporarily unreachable.")

    if upstream.status_code == 401:
        # The agent refused OUR token. Passed on as a 401, the page would send
        # the owner to the login screen although the session is fine.
        print("[trading] the agent rejected the service token, compare TRADING_SERVICE_TOKEN")
        return _error(503, "TRADING_TOKEN_MISMATCH", "The trading agent rejected the service token.")

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers={k: v for k, v in upstream.headers.items() if k.lower() in _RESPONSE_ALLOW},
    )
