# The trading agent gateway

`/trading` is the web UI of
[`zer0space-trading-agent`](https://github.com/zer0space-net/zer0space-trading-agent):
a separate stack that analyses a fixed list of stocks and ETFs and, after a
manual approval, places **paper** orders at Alpaca. It never trades real money.

This document covers the dashboard half: `src/trading.py`, the
`TRADING_ENABLED` block in `src/main.py`, the sidebar entry and the "no access"
page.

## Who gets in

| Who | What happens |
|---|---|
| Not signed in | Redirect to `/login`, or 401 for a `fetch()` |
| Signed in, but not the owner | The entry is visible, the page says "Kein Zugriff" (403) |
| The admin named in `TRADING_OWNER` | The agent's UI |

`TRADING_OWNER` is compared exactly, including upper and lower case, and the
account must have the `admin` role. **Unset means nobody.** The agent checks the
token, the role and the name again.

Whoever holds this account can approve paper orders and release the kill switch.
Switch on two-factor authentication for it.

## Configuration

| Variable | Meaning |
|---|---|
| `TRADING_URL` | Address of the agent, `http://trading-api:8000`. Unset: `/trading` is a 404 and the entry is hidden |
| `TRADING_SERVICE_TOKEN` | Shared token, at least 32 characters, identical on both sides. Also read from the Swarm secret `trading_service_token` |
| `TRADING_OWNER` | Username of the one admin account with access, identical on both sides |

The compose file leaves all three empty, so the gateway stays off until the
agent's stack runs. The agent joins `dashboard_net` with the alias `trading-api`.

## What the gateway does

- Passes on three request headers only (`accept`, `content-type`,
  `x-zer0space-request`) and sets the identity itself. A client cannot supply it,
  and the session cookie never leaves the dashboard.
- Is exempt from the dashboard's double-submit CSRF, like `/music`. The agent
  requires the custom header `X-Zer0space-Request` on every change instead, which
  a foreign site cannot send without a CORS preflight. The session cookie is
  `SameSite=Strict` as well.
- Turns a 401 from the agent into a 503. It means the two tokens differ, not that
  the session ended.
- Answers 503, never 502, when the agent is down: Cloudflare replaces a 502 with
  its own page. A page load gets `trading_down.html`, which names the cause.
