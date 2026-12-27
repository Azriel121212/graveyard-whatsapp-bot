# WhatsApp Bot (Graveyard BOT)

A personal WhatsApp bot for a single number. Node.js 22, Baileys 7, SQLite.
Runs as a pm2 service on a VPS, or as a Docker container. Hermes Agent is the
answer engine for the AI features.

Repository: https://github.com/lukmannurh/graveyard-whatsapp-bot
The old bot history is kept as the `arsip-bot-2025` tag, not a branch.

## Features

Public commands, anyone in a group can use them:

- `.menu` / `.help` — command list.
- `.dl <link>` — download from TikTok, Instagram Reels, Facebook, YouTube, X. The result goes to DM.
- `.split` — cut a video into 90-second parts. `.split 30` or `.split 90 <link>` also work.
- `.s` / `.sticker` — turn a photo or video into a sticker. Video is cut to 10 seconds and compressed. `-pad` keeps the full frame, `-noaudio` makes a silent sticker.
- Voice note replied with `.s` — the audio is attached to the sticker.

Master only: AI answers in groups (other members do not trigger the AI), and
`.status` / `.health`.

Background behavior: a queue of 4 concurrent answers, 60-second question
dedupe, dead-link validation (404, 410, DNS failure), PDF and DOCX reading up
to 8,000 characters, message history in SQLite with a search index, image and
video cache, and long replies split at line boundaries without breaking links.

## Where the bot can run

Two proven paths: Linux with Node directly, and Docker on Linux x86_64.

**1. Linux VPS, Node directly — current setup.** Proven, 24 hours. Ubuntu
24.04, 2 vCPU, 7.6 GB RAM, kept alive by pm2; after a reboot the bot comes
back on its own.

**2. Docker — the move-to-another-machine path.** Proven on Linux x86_64. Two
targets: `runtime` 547 MB (with ffmpeg and yt-dlp), `runtime-slim` 318 MB
(without them). Verified inside a container: build, `--self-test`, pure tests
13/13, real ffmpeg encode, pairing code from an empty volume, clean SIGTERM,
healthcheck, `docker compose`, watchdog recovery, and a real WhatsApp session.
The arm64 build passes in CI through qemu emulation.

**3. macOS and Windows through Docker Desktop.** The container stays Linux;
only networking differs, so use `docker-compose.desktop.yml`. Steps:
[docs/DOCKER-DESKTOP.md](docs/DOCKER-DESKTOP.md).

**4. Linux laptop or WSL, without Docker.** Tested on clean Ubuntu 24.04 and
clean Alpine 3.21 inside containers: `install.sh` completes, `--self-test`
`ok:true`, pure tests 13/13. Fine for trying it out; for production, a sleeping
laptop and dropped connections kill the WhatsApp session.

**5. Native Windows without WSL.** Not supported. The code uses Unix-style
shell commands and Linux binaries. Use WSL or Docker Desktop.

**6. Raspberry Pi.** The arm64 build passes in CI. ffmpeg is heavy for a small
CPU; 1 GB RAM is probably not enough for video.

OpenClaw is not required. The AI answer engine is Hermes Agent through the
`hermes` CLI.

Without Hermes, `.menu`, `.help`, `.dl`, `.split`, `.s`, stickers, and
downloads keep working. What stops: AI answers, link summaries, web search.

## Requirements

- Node.js 22 (Baileys 7 needs a modern Node). The install script accepts Node 20.
- An active WhatsApp account for the bot number. An eight-letter pairing code is printed at startup.
- `ffmpeg` and `ffprobe` for video stickers, compression, and `.split`.
- Python 3.12 with `yt-dlp` (downloads) and `ddgs` (web search).
- `pdftotext` from `poppler-utils` for reading PDFs.
- `sharp` and `better-sqlite3` through `npm ci`; both are native modules, so `build-essential` and `python3` are needed when no prebuild is available.

Optional: Hermes Agent and a model router for the AI features, pm2 or systemd
for process supervision, Luke worker tokens if used.

## Install

**Linux without Docker.**

```bash
git clone https://github.com/lukmannurh/graveyard-whatsapp-bot.git
cd graveyard-whatsapp-bot
bash scripts/install.sh      # check tools, npm ci, self-test
cp .env.example .env         # fill in ROUTER_API_KEY
node index.js                # or: pm2 start index.js --name wa-bridge
```

The script checks two things before installing dependencies and prints the
fix command when something is missing:

- Node below 20. The Ubuntu 24.04 repository still ships Node 18.
- Build tools: `make`, `g++`, `python3`. Native modules (`better-sqlite3`, `sharp`) are compiled when no prebuild is available.

**Docker.**

```bash
git clone https://github.com/lukmannurh/graveyard-whatsapp-bot.git
cd graveyard-whatsapp-bot
cp .env.example .env         # fill in ROUTER_API_KEY, WA_UID, WA_GID
docker compose up -d --build
docker compose logs -f bot | grep -A4 "PAIRING CODE"
```

Guide: [docs/DOCKER.md](docs/DOCKER.md). macOS and Windows:
[docs/DOCKER-DESKTOP.md](docs/DOCKER-DESKTOP.md).

Use a separate Python venv, not the system Python:

```bash
python3 -m venv ~/web-tools-venv
~/web-tools-venv/bin/python3 -m pip install yt-dlp ddgs
```

Process supervision: `pm2 start index.js --name wa-bridge && pm2 save && pm2 startup`.

## First run

The bot prints an eight-letter pairing code, not a QR code. Enter it through
WhatsApp -> Linked devices -> Link with phone number. The code is valid for
about 60 seconds; if it expires, a new code appears in the log. The login is
stored in `auth-state/` and is not asked again unless the session is revoked.

## Paths and environment variables

No owner-machine paths live in the code. Everything is computed in
`src/paths.js` and can be overridden through env vars.

Defaults: `WA_AUTH_DIR` = `<repo>/auth-state`, `WA_DATA_DIR` = `~/wa-data`,
`WA_DB_PATH` = `<WA_DATA_DIR>/messages.db`, `WA_MEDIA_TMP` = `/tmp/wa-media`,
`WA_VISION_DIR` = `<WA_DATA_DIR>/media`, `WA_SCRATCH_DIR` =
`<WA_DATA_DIR>/tmp_media`, `HERMES_HOME` = `~/.hermes`, `WA_YTDLP`,
`WA_HERMES_BIN`, `WA_GAPI_SCRIPT`, `WA_MEDIA_FOLDER_HELPER`, `FFMPEG_BIN`,
`FFPROBE_BIN`. Others: `WA_HOME` (rejects `/`), `WA_VIEWONCE_DIR`, `WA_CMD_DIR`,
`WA_GDRIVE_STORE`, `WA_GDRIVE_QUEUE`, `WA_PY_WEB_TOOLS`, `WA_PY_GOOGLE`.

At startup, `paths.assertReady()` checks the database directory and the web
Python. On failure the process stops with a clear message. Optional features
whose tools are missing are logged once; the bot keeps running.

Secrets are read from `.env`: `ROUTER_API_KEY`, `ROUTER_MODEL`,
`WA_HERMES_MODEL`, `LUKE_WORKER1_TOKEN`, `LUKE_WORKER3_TOKEN`,
`STICKER_TMP_DIR`, `STICKER_VERSION`, `ARCHIVE_STICKER`, `WA_PAIRING_DISABLED`,
`LOG_LEVEL`, `WA_UID`, `WA_GID`.

Router: `ROUTER_ENDPOINT` defaults to `http://127.0.0.1:20128/v1/chat/completions`.
Any other router speaking the OpenAI protocol works too.

## Tests

```bash
npm test                    # all tests
npm run test:murni          # without ffmpeg, sharp, python
node tests/run.js crop      # files whose name contains "crop"
node index.js --self-test   # paths, DB, modules; safe to repeat
npm run lint                # ESLint
```

Latest result on this machine: full suite 24 passed, 0 failed, 24 files. Pure
tests 13/13 on the host and in both images. Some tests call ffmpeg or the
network; failing on a machine without ffmpeg is not a code defect.

GitHub CI has four jobs: syntax, lint and pure tests; media tests; Docker
x86_64 image; Docker arm64 image through emulation (retried up to three times
because qemu sometimes dies with SIGILL). The `main` branch is protected by
two required status checks.

## Security

`auth-state/` is the key to this number. Anyone holding it can open the
session without a pairing code. `.env` holds tokens. Neither may enter the
repository or be shared. One number means one socket; two processes with the
same `auth-state/` will keep disconnecting each other. Details:
[SECURITY.md](SECURITY.md).

## Structure

```
index.js          entry point; pm2 and systemd call this file
src/config.js     environment values
src/paths.js      the single place paths are decided
src/logger.js     pino
src/db.js         SQLite schema and prepared statements
src/prescan.js    pre-search before the AI call
src/reply.js      reply splitting, language, Hermes output extraction
src/handlers/     media.js, delete.js
src/python/       downloader.py, doc-text.py, web_tools.py
scripts/          pasang-*.py, install.sh, docker-watchdog.sh, gdrive
tests/            run.js and test-*.cjs
docs/             ARCHITECTURE.md, DOCKER.md, DOCKER-DESKTOP.md
```

Short rule: `index.js` stays at the root because pm2 and the systemd unit
point there. Feature modules live in `src/`, Python scripts in `src/python/`,
tests are not at the root and do not ship to production.

Message flow and layering rules: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## License

ISC.
