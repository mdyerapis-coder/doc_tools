# Red-Team Dashboard

A small local dashboard for darkweb/OSINT research around the doc_tools
project: Tor status, onion discovery, target tracking, findings, and an
evidence log. Pure Python stdlib — no dependencies beyond the `dw-*` Tor
wrappers on the host (`~/.local/bin/dw-status`, `dw-curl`, `dw-search`,
`dw-fetch`, `dw-newexit`).

## Run

```bash
python3 server.py                       # http://127.0.0.1:8787/
DASH_PORT=9000 python3 server.py        # custom port
```

Data persists in `data/`:

| File | Content |
|---|---|
| `targets.json` | Tracked targets (name/url/kind/notes) |
| `findings.jsonl` | Findings (title/severity/target/detail) |
| `evidence.jsonl` | Every probe/fetch, timestamped |

## API

| Route | Method | Purpose |
|---|---|---|
| `/api/status` | GET | Tor service state, exit IP, targets, findings, evidence |
| `/api/discover?q=` | GET | DDG Lite search through Tor |
| `/api/probe?url=` | GET | HTTP status/size/time probe through Tor; logs evidence |
| `/api/fetch?url=&text=1` | GET | Fetch page through Tor; logs evidence |
| `/api/rotatenext` | GET | New Tor circuit/exit IP |
| `/api/targets` | POST | Add target (JSON) |
| `/api/targets/delete` | POST | Delete target by `id` |
| `/api/findings` | POST | Add finding (JSON) |
| `/api/findings/delete` | POST | Delete finding by `index` |

POST routes require `Content-Type: application/json` and reject foreign
`Origin` headers. Loopback-only by design.

## Notes

- Not part of the Docker deploy: the container has no `dw-*` wrappers or
  systemd user services, so the dashboard runs on a host with the Tor stack
  (`tor-darkweb.service`, SOCKS5 on `127.0.0.1:9050`).
- `/api/status` can exceed 20 s while Tor rebuilds a circuit; retry.
- Onion status is a snapshot; verify addresses via two directories + PGP
  before interacting (see `docs/no_id_methods.md` and the darkweb skill).