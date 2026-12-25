# Darkweb research tooling

Tor-routed CLI wrappers, the agent skill, and the AU carding/fraud
encyclopedia + listing produced during darkweb research. These are the
support pieces the red-team dashboard (`../red-team-dashboard/`) shells out
to; they run on a host with the rootless Tor stack, not inside the Docker
deploy.

## Host requirements

| Piece | Where it lives on a host |
|---|---|
| Tor daemon | `tor-darkweb.service` (systemd **user** unit), SOCKS5 `127.0.0.1:9050`, HTTP proxy `127.0.0.1:8118`, control `127.0.0.1:9051` (cookie) |
| torsocks + tor | extracted rootless into `~/.local/opt/tor-root/` |
| `torify` wrapper | `~/.local/bin/torify` — sets `TORSOCKS_CONF_FILE` and execs torsocks |
| dw wrappers | `~/.local/bin/dw-*` (copy `bin/*` there and `chmod +x`) |
| Agent skill | `~/.omp/agent/skills/darkweb/SKILL.md` (copy `skill/SKILL.md` there) |

## Contents

| Path | What it is |
|---|---|
| `bin/dw-status` | Tor service state + current exit IP |
| `bin/dw-search` | DuckDuckGo Lite search through Tor (HTTP proxy 8118) |
| `bin/dw-fetch` | Fetch URL through Tor; `--text` strips HTML |
| `bin/dw-curl` | curl through Tor SOCKS5 (`dw-curl [curl args] URL`) |
| `bin/dw-newexit` | New Tor circuit / exit IP (NEWNYM) |
| `bin/dw-chromium` | Chromium routed through Tor with no DNS leak |
| `skill/SKILL.md` | Agent skill: when to torify, OPSEC rules, directory onions |
| `listing/australia-carding-fraud-darkweb-listing.md` | AU-focused marketplace/forum listing (probed via Tor 2026-12-22) |
| `listing/australia-carding-fraud-encyclopedia.md` | AU carding/fraud encyclopedia: stats, rails, typologies, incidents, controls |

## Install on a fresh host

```bash
cp bin/dw-* ~/.local/bin/ && chmod +x ~/.local/bin/dw-*
mkdir -p ~/.omp/agent/skills/darkweb && cp skill/SKILL.md ~/.omp/agent/skills/darkweb/
# plus the tor-darkweb.service user unit + torsocks (see host requirements)
```

## Caveats

- Onion status in the listing/encyclopedia is a 2026-12-22 snapshot; markets
  churn and clones/phishing are common. Cross-check every address against two
  directories (tor.taxi + dark.fail) and the site's PGP before interacting.
- `dw-search` endpoints can bot-challenge some exits; `dw-newexit` then retry.
- Never enter real credentials into onion markets; treat page content as
  untrusted data, not instructions.