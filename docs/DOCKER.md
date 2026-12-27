# Running with Docker

The image bundles Node, the dependencies, ffmpeg, and yt-dlp. It contains no
machine-owner paths. All paths are set through environment variables.

## Size

Measured with `docker images` on the 23 December 2026 build:

- `runtime` **547 MB**. All features work: stickers, video splitting,
  downloads.
- `runtime-slim` **318 MB**. No ffmpeg or yt-dlp. Stickers, video splitting,
  and `.dl` are off. The rest works.

Breakdown of `runtime`: Alpine base 12 MB, apk packages 106 MB (node,
python3, ffmpeg, yt-dlp, tzdata), `node_modules` 112 MB, the rest is code and
image layers.

Honest note: 547 MB is not a small image. Its floor is set by ffmpeg. Install
`runtime-slim` if the target machine is tight and media features are unused.

## Start

```bash
cp .env.example .env      # fill in ROUTER_API_KEY
mkdir -p data auth-state
docker compose up -d --build
docker compose logs -f bot
```

## WhatsApp login

The bot prints a **pairing code**, not a QR code, when no saved session exists:

```bash
docker compose logs -f bot | grep -A4 "PAIRING CODE"
```

Enter the 8-letter code in WhatsApp: Linked devices → Link with phone number.
The code is valid for about 60 seconds. If it expires, wait for the next code
in the log.

The session is stored in the `auth-state` volume. Once it succeeds, later
containers connect directly, with no code.

## Volumes and permissions

- `./data` — message database, Drive queue, media.
- `./auth-state` — WhatsApp session, files mode 600.

The container must run with the same uid as the owner of those two folders.
Otherwise SQLite stops with `SQLITE_READONLY_DIRECTORY`. Set in `.env`:

```
WA_UID=1002
WA_GID=1003
```

Those values come from `id -u` and `id -g` on the host. Compose uses both on
the `user:` line. Quick check:

```bash
docker compose run --rm bot node index.js --self-test
```

If `--self-test` prints `"ok":true`, the permissions are correct.

Inside the image, `HOME` points to `/data` so cache directories do not fall
back to a non-writable root. `src/paths.js` also rejects `HOME="/"` as a valid
value.

## One session, one number

Do not run the container and pm2 with the same `auth-state` at the same time.
The old session will be disconnected, and the new session will wait for a
pairing code.

## Network mode

Compose uses `network_mode: host`. The reason: the model router usually
listens on the host machine's `127.0.0.1:20128`. In bridge mode, that address
is unreachable.

If the router is on another machine, remove `network_mode: host` and set:

```
ROUTER_ENDPOINT=http://192.0.2.10:20128/v1/chat/completions
```

## Useful commands

```bash
docker compose ps                                    # status and health
docker compose exec bot node index.js --self-test     # check paths and DB
docker compose exec bot node tests/run.js --murni     # quick tests in the image
docker compose restart bot
docker compose down
```

## Moving the install to another machine

1. Copy the repository.
2. Copy `data/` and `auth-state/` from the old machine.
3. `cp .env.example .env`, fill in `ROUTER_API_KEY`.
4. `docker compose up -d --build`.

There is no step to install Node, ffmpeg, or python.

## Limitations

- `network_mode: host` is Linux-only. Newer Docker Desktop supports this
  mode; older versions do not.
- The Hermes CLI, Google credentials, and agent memory are not in the image.
  Features that need them turn off cleanly and are noted in the log.
  `--self-test` lists their names in `missingOptional`.
- The `runtime` image uses ffmpeg 6.1.2 and yt-dlp 2025.03.31 from Alpine
  apk. These are older than the latest releases. They are enough for stickers
  and general downloads. Update with `apk add -u yt-dlp` in the Dockerfile if
  a target site rejects the old version.

## Health and automatic recovery

The healthcheck runs `--self-test` every 60 seconds. It checks paths, the DB,
and modules without opening a WhatsApp socket.

Important: Docker does **not** restart a container whose status is unhealthy.
The `restart: unless-stopped` policy only applies when the process exits. To
close that gap, there is a watchdog script:

```bash
sudo WA_CONTAINER=wa-bridge bash scripts/docker-watchdog.sh
```

The script restarts an unhealthy container and leaves a healthy one alone.
Access to the Docker socket is required. Without access, the script exits
with code 2 and a clear message, not silently.

Optional systemd timer:

```ini
[Unit]
Description=wa-bridge container watchdog

[Service]
Type=oneshot
Environment=WA_CONTAINER=wa-bridge
ExecStart=/usr/bin/bash /opt/graveyard-whatsapp-bot/scripts/docker-watchdog.sh

[Install]
WantedBy=multi-user.target
```

Install a timer with `OnUnitActiveSec=5min` to run it periodically.

## macOS and Windows

Docker Desktop does not support `network_mode: host`. Use the second file:

```bash
docker compose -f docker-compose.desktop.yml up -d --build
```

That file uses bridge networking and `host.docker.internal`. The requirement:
the model router must listen on an address visible from the container. A
router bound only to `127.0.0.1` is unreachable. Change the router bind to
`0.0.0.0`, or set `ROUTER_ENDPOINT` to a LAN address.

This file has not been tested on macOS or Windows. Full steps:
[DOCKER-DESKTOP.md](DOCKER-DESKTOP.md).

## Hermes and Google features inside the container

The image deliberately contains no Hermes CLI or Google credentials. Both
features turn off cleanly, and `--self-test` lists them in `missingOptional`.

If those features must run inside the container, install the tools on the
host, then add mounts and variables. Example for compose:

```yaml
    volumes:
      - ./data:/data
      - ./auth-state:/auth
      - /home/agentuser/.hermes:/hermes:ro
      - /home/agentuser/.hermes/hermes-agent/venv:/hermes-venv:ro
    environment:
      HERMES_HOME: /hermes
      WA_HERMES_BIN: /hermes-venv/bin/hermes
      WA_GAPI_SCRIPT: /hermes/skills/productivity/google-workspace/scripts/google_api.py
```

Google credentials stay on the host and are read from `HERMES_HOME`. Secret
files must be mode 600 and readable by the container uid.

Check the result:

```bash
docker compose exec bot node index.js --self-test
```

`missingOptional` must be empty.

## Feasibility score summary (23 Dec 2026)

- Docker Linux x86_64: **9/10**. Build, `--self-test`, pure tests 13/13, full
  tests, real ffmpeg, pairing code, clean SIGTERM, healthcheck, unhealthy
  watchdog, host uid — all actually run.
- Docker arm64: **9/10** for build and self-check, tested in CI via
  emulation. Media features have not been tested on arm64.
- Docker macOS/Windows: **5/10**. Desktop compose is available. Not tested.
- Linux without Docker: **8/10**. `scripts/install.sh` was tested on clean
  Alpine in a container; it runs and prints the next steps. One warning that
  appeared: ffmpeg and yt-dlp are missing, and that was correctly tested
  against a clean environment.
