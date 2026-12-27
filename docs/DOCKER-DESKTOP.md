# Docker on macOS and Windows

The bot runs in a Linux container. Docker Desktop provides that Linux
machine. No Node, ffmpeg, or python needs to be installed on macOS or Windows.

One important difference: Docker Desktop does not support
`network_mode: host`, so use `docker-compose.desktop.yml`, not
`docker-compose.yml`.

## What to prepare

1. Docker Desktop. Download from https://www.docker.com/products/docker-desktop/
   - macOS: choose Apple Silicon (M1 or later) or Intel, matching the machine.
   - Windows: WSL2 is required. Docker Desktop offers to install it.
2. Git, or download the repository zip from GitHub.
3. A model address reachable from the container. See "Language model" below.

## macOS

```bash
# 1. Install Docker Desktop, open it, wait for the whale icon to stop blinking.
docker --version

# 2. Get the code.
git clone https://github.com/lukmannurh/graveyard-whatsapp-bot.git
cd graveyard-whatsapp-bot

# 3. Prepare the env.
cp .env.example .env
```

Open `.env` and fill in at least:

```
ROUTER_API_KEY=<redacted>
ROUTER_ENDPOINT=http://host.docker.internal:20128/v1/chat/completions
ROUTER_MODEL=model-name
```

```bash
# 4. Start it.
docker compose -f docker-compose.desktop.yml up -d --build

# 5. Get the pairing code.
docker compose -f docker-compose.desktop.yml logs -f bot | grep -A4 "PAIRING CODE"
```

Enter the eight-letter code in WhatsApp: Linked devices → Link with phone
number. The code is valid for about 60 seconds.

## Windows

Use PowerShell. Docker Desktop must use the WSL2 backend.

```powershell
# 1. Install Docker Desktop, open it, wait for "Engine running".
docker --version

# 2. Get the code.
git clone https://github.com/lukmannurh/graveyard-whatsapp-bot.git
cd graveyard-whatsapp-bot

# 3. Prepare the env.
Copy-Item .env.example .env
notepad .env      # fill in ROUTER_API_KEY, ROUTER_ENDPOINT, ROUTER_MODEL

# 4. Start it.
docker compose -f docker-compose.desktop.yml up -d --build

# 5. Pairing code.
docker compose -f docker-compose.desktop.yml logs -f bot | Select-String -Pattern "PAIRING CODE" -Context 0,4
```

If `docker compose` is not recognized, use `docker-compose` (the old version).
Updating Docker Desktop is recommended.

## Language model

The bot needs one OpenAI-compatible endpoint. Three options:

1. **Router on this machine (9Router)** — only works if the router binds
   `0.0.0.0`, not `127.0.0.1`. Address from the container:
   `http://host.docker.internal:20128/v1/chat/completions`
2. **Router on another machine** — set `ROUTER_ENDPOINT` to its LAN address,
   for example `http://192.168.1.10:20128/v1/chat/completions`
3. **Cloud service** — set the URL and key from the provider.

If `ROUTER_ENDPOINT` is wrong, the bot still connects to WhatsApp but AI
answers fail. Public commands such as `.menu`, `.s`, and `.dl` still work.

Quick check before waiting for a chat:

```bash
docker compose -f docker-compose.desktop.yml exec bot node index.js --self-test
```

`"ok":true` means the paths and DB are healthy. The model address is not
checked there.

## Daily commands

```bash
docker compose -f docker-compose.desktop.yml ps         # status and health
docker compose -f docker-compose.desktop.yml logs -f    # logs
docker compose -f docker-compose.desktop.yml restart    # restart
docker compose -f docker-compose.desktop.yml down       # stop
```

To avoid typing the file name repeatedly, create an alias:

```bash
alias wabot='docker compose -f docker-compose.desktop.yml'
```

PowerShell:

```powershell
function wabot { docker compose -f docker-compose.desktop.yml @args }
```

## Data and backups

Two folders next to the repository:

- `data/` — message database, media, Drive queue.
- `auth-state/` — WhatsApp session, files mode 600.

Copy both to back up. Do not share `auth-state`. Anyone who has it can use
this number.

Moving machines: copy the repository, copy `data/` and `auth-state/`, then
`docker compose -f docker-compose.desktop.yml up -d`.

## Common problems

**`SQLITE_READONLY_DIRECTORY` or `EACCES` at startup.** The container runs as
uid 1000, and the data folder belongs to another user. Two ways out:

- macOS and Windows: remove `user:` in `docker-compose.desktop.yml` (Docker
  Desktop handles permissions via virtiofs), then restart.
- Linux: set `WA_UID` and `WA_GID` in `.env` to the output of `id -u` and
  `id -g`.

**Pairing code expired.** Wait for the next code in the log. Do not request
codes repeatedly without a pause; WhatsApp rate-limits this.

**`address already in use` for a port.** The bot opens no inbound port. If
that message appears, another service conflicts; check `docker ps`.

**Container healthy but the bot is silent.** Check `ROUTER_ENDPOINT`. Also
check that `auth-state/` belongs to the same number and is not used by
another process.

## Tests that have been run

The bridge path was tested on Linux as a stand-in for Docker Desktop, using
the script `scripts/uji-desktop-linux.sh`. Actual results:

- Model call from the container to the router on the bridge network:
  `http=200`, reply as expected.
- `node index.js --self-test` on the bridge network: `ok:true`.
- A router on the host loopback is unreachable from the container, as
  expected.

Still untouched: the Docker Desktop layer itself on macOS and Windows, namely
virtiofs file permissions, WSL2 DNS, and Docker Desktop's
`host.docker.internal` proxy. That can only be tested on the real machines.

## Linux firewall note

On Linux, a container on the bridge network contacting a service on the host
loopback is blocked by ufw (default policy: deny incoming, deny routed).
Symptom: model requests time out. Two ways out:

- Allow the Docker subnet to the router port only:
  `sudo ufw allow from 172.18.0.0/16 to any port 20128 proto tcp`
- Use `network_mode: host` (Linux only), as in `docker-compose.yml`.

Docker Desktop does not hit this problem because requests go through a proxy
inside the VM.
