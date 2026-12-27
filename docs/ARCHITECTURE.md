# Architecture

## Overall shape

This bot is a modular monolith, not a set of services. One Node process holds
one WhatsApp session, one SQLite file, and one AI subprocess per request.

Why not microservices:

- One WhatsApp number may have only one active socket. A second socket with
  the same credentials disconnects the first session.
- SQLite is written by one process. A second writer in another process would
  lock it.
- Peak load is one message every few seconds. Networking between services
  would only add failure points.

## Layers

```
WhatsApp  ->  Baileys socket  ->  index.js (bootstrap + router)
                                        |
          +-----------------------------+---------------------------+
          |                             |                           |
      src/handlers (commands)      src/sports-utils.js         AI path
      stickers, download, split,   scores, standings,          Hermes CLI
      summarize, export, delete    schedules                   then 9Router
          |                             |                           |
          +-----------------------------+---------------------------+
                                        |
                               SQLite ~/wa-data/messages.db
```

### `index.js`

The entry point. It currently contains: configuration loading, socket setup,
listener registration, message routing, the AI path, and send code. The file
is still large (about 5,100 lines) and is being split up gradually. pm2 calls
this path, so its name stays at the repository root.

### `src/`

Feature modules. Each module exports functions; none runs side effects when
`require`d.

- `reply.js` — reply shaping: truncation, markdown stripping, language
  guessing, CLI output extraction.
- `time-wib.js` — the single source for WIB time formatting.
- `sticker-command.js` — parser for the `.s` command.
- `sticker.js`, `sound-sticker.js`, `webp-duration.cjs` — sticker creation.
- `split-handler.js`, `menu-download-handler.js` — media download and split.
- `sports-utils.js` — football questions and answers. Still 1,900 lines; the
  next candidate for splitting.
- `link-utils.js`, `media-naming.js`, `media-verify.js` — link and media
  context.
- `group-rename.js`, `countdown-ticker.js`, `memory-utils.js`,
  `backtest-prediction.js` — group and memory features.

### `src/python/`

Helper scripts called via `child_process`: `downloader.py` for downloads,
`doc-text.py` for document text extraction, `web_tools.py` for search.

### `scripts/`

Install scripts that patch Baileys in `node_modules` (status ack, stream
guard, status observation) and the push wrapper.

## Flow of one message

1. `messages.upsert` arrives. Duplicate messages within 60 seconds are
   dropped. The queue is capped at 4.
2. The message type is determined: group or DM, master or not, media or text,
   command or chat.
3. Public commands are served to everyone: `.menu`, `.help`, `.dl`, `.s`,
   `.split`. Master commands are only for the master number.
4. Football questions go to `sports-utils.js`, which calls FIFA, LiveScore,
   then TheSportsDB.
5. Chat goes to the AI. Primary path: the `hermes` subprocess. If it returns
   empty or fails: 9Router. If both fail: a fixed reply, not silence.
6. Replies are sent with `{ quoted: msg }` so the tag context stays visible.

## State and storage

- `~/wa-data/messages.db` — message history and memory. Indexes
  `idx_messages_chat_ts` and `idx_messages_ts`.
- `~/wa-data/bridge-cmd/` — commands from outside the process.
- `auth-state/` — session credentials. Never committed to the repository.
- `.env` — keys and numbers. Never committed to the repository.

## Rules that must not be broken

- One socket per number. Media recovery must not open a second socket.
- The `node_modules` patches (status ack, stream guard, status observation)
  must stay installed. `postinstall` reinstalls all four.
- Group replies must use `quoted`.
- AI answers in groups are for the master only.
- Dangerous commands (restart, delete session) are not served by the bot.
  That is the owner's authority, via the main channel.

## Tests

`node tests/run.js` runs all test files in sequence. `--murni` limits it to
files that need no ffmpeg, sharp, or Python. Tests that call a model or need
sample files print `SKIP` when their requirements are not met, rather than
failing.
