# Chronicle.Service.Scrobbler.Audiobookshelf

A standalone Python service that scrobbles [AudiobookShelf](https://www.audiobookshelf.org/)
listening progress to [Chronicle](https://github.com/thegoddamnbeckster/Chronicle).

Follows the `Chronicle.Service.<target>.Scrobbler` naming convention.

---

## How it works

The scrobbler runs a lightweight HTTP server that receives webhook events from
AudiobookShelf whenever a user's listening progress changes.  It applies the
same three-rule scrobble logic as the Kodi scrobbler:

| Rule | Trigger |
|------|---------|
| **Interval** | Scrobble every N seconds (default: 30) |
| **Delta** | Scrobble immediately on a large progress jump ≥ 5 % (seeks, chapter skips) |
| **Threshold** | Fire once when progress passes the watched threshold (default: 98 %) |

An optional **polling mode** queries the ABS open-sessions API periodically
as a fallback for environments where webhooks are unreliable.

---

## Requirements

- Python 3.8+ (no third-party packages — stdlib only)
- AudiobookShelf 2.x (for webhook support)
- A running Chronicle instance with API key auth enabled

---

## Setup

### 1. Configure

```bash
cp config.ini.example config.ini
# Edit config.ini with your Chronicle URL/API key and ABS URL/token
```

### 2. Configure AudiobookShelf webhooks

In AudiobookShelf → **Settings → Notifications → Webhooks → Add Webhook**:

| Field | Value |
|-------|-------|
| URL | `http://<this-host>:<webhook_port>/webhook` |
| Events | `media_progress_updated`, `item_finished` |

The default `webhook_port` is **9876**.

### 3. Run

```bash
python service.py
# or with a custom config path:
python service.py --config /etc/chronicle/abs-scrobbler.ini
```

---

## Running as a Windows Service (NSSM)

```powershell
nssm install ChronicleAbsScrobbler "C:\Python311\python.exe" "W:\Scripts\Chronicle.Service.Scrobbler.Audiobookshelf\service.py"
nssm set ChronicleAbsScrobbler AppDirectory "W:\Scripts\Chronicle.Service.Scrobbler.Audiobookshelf"
nssm start ChronicleAbsScrobbler
```

## Running as a systemd Service (Linux)

```ini
[Unit]
Description=Chronicle AudiobookShelf Scrobbler
After=network.target

[Service]
ExecStart=/usr/bin/python3 /opt/Chronicle.Service.Scrobbler.Audiobookshelf/service.py
WorkingDirectory=/opt/Chronicle.Service.Scrobbler.Audiobookshelf
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

---

## Configuration reference

| Section | Key | Default | Description |
|---------|-----|---------|-------------|
| `chronicle` | `url` | `http://localhost:8080` | Chronicle base URL |
| `chronicle` | `api_key` | — | Chronicle API key (`chr_live_…`) |
| `audiobookshelf` | `url` | `http://localhost:13378` | ABS base URL |
| `audiobookshelf` | `token` | — | ABS API token |
| `scrobbler` | `webhook_port` | `9876` | Webhook listener port |
| `scrobbler` | `polling_enabled` | `false` | Enable polling fallback |
| `scrobbler` | `poll_interval` | `30` | Polling interval (seconds) |
| `scrobbler` | `watched_threshold` | `0.98` | Progress fraction for "finished", sent to Chronicle with every report |
| `scrobbler` | `min_scrobble_interval` | `30` | Min seconds between scrobbles |
| `scrobbler` | `log_level` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |

---

## Media type mapping

| ABS media type | Chronicle media type |
|----------------|----------------------|
| `book` | `audiobooks` |
| `podcast` + episode | not reported: Chronicle has no podcast type |

---

## File structure

```
Chronicle.Service.Scrobbler.Audiobookshelf/
├── service.py              # Entry point
├── config.ini.example      # Configuration template
├── requirements.txt        # (empty — stdlib only)
├── README.md
├── .gitignore
└── lib/
    ├── __init__.py
    ├── abs_client.py       # AudiobookShelf REST API client
    ├── chronicle_client.py # Chronicle REST API client
    ├── config.py           # Config loader (configparser)
    ├── logger.py           # Logging wrapper
    ├── media_info.py       # Immutable playback snapshot dataclass
    ├── progress_tracker.py # Three-rule scrobble decision logic
    └── webhook_server.py   # HTTP webhook listener
```

---

## See also

- [`Chronicle.Service.Scrobbler.Kodi`](../Chronicle.Service.Scrobbler.Kodi/) — Kodi addon counterpart
- [Chronicle API docs](../Chronicle/docs/API_SPECIFICATION.md)
- [AudiobookShelf API](https://api.audiobookshelf.org/)
