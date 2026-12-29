# Changelog

Format follows Keep a Changelog. Versions follow Semantic Versioning.

## [1.4.0] - 2026-12-29

### Added
- `ecosystem.config.js` for pm2: `max_memory_restart` 400 MB, restart delay,
  kill timeout. The bot runs at 130 to 180 MB; the cap turns a leak into a
  controlled restart instead of an OOM kill in the middle of a SQLite write.
- `WA_TEST_TIMEOUT_MS` to raise the per-file test timeout on slow machines.
- Hourly re-check of the working directories. A `/tmp` cleaner can remove
  them while the process is alive.

### Changed
- Video stickers: two 2-second samples now estimate the full size, so the
  first full encode already lands near a combination that fits. The old
  ladder stays as a fallback. A 10-second 720p clip drops from 29-33 s to
  about 5 s. Short clips (3 seconds or less) skip the samples.
- Video scaling uses bicubic instead of lanczos. On a 512 px sticker the
  output size is unchanged (1,376,740 B against 1,376,386 B) and each encode
  is about a third faster.
- `sharp` cache is limited to 16 MB, files 0, concurrency 1. Peak RSS falls
  from 102 MB to 93 MB over 12 conversions. The default cache was 50 MB and
  the bot rarely decodes the same image twice.
- SQLite uses `mmap_size` 64 MB, `temp_store = MEMORY`, and runs
  `PRAGMA optimize` when the database opens.

### Fixed
- `tests/run.js` killed `test-duration.cjs` at 150 s while the full suite was
  running on a busy machine. The file needs about 115 s alone. Limit is now
  300 s, and a timeout is reported as a timeout instead of an empty error.
- `node tests/run.js <pattern>` matched prefixes only, so `duration` found no
  file. It now matches any part of the name.

## [1.3.0] - 2026-12-29

### Added
- Silent stickers now carry pack metadata. Before this change only sound
  stickers received EXIF, so WhatsApp showed no pack name for image stickers.
- `README.md` rebuilt for a public repository: install paths, command table,
  sticker rules, configuration, tests, security. `CONTRIBUTING.md` added.
- Menu text now describes the sticker canvas and the two-version rule.

### Changed
- Sticker canvas follows the source shape instead of a fixed square:
  1:1, 3:4, or 4:3. The long edge stays at 512 px, so a 3:4 source is no
  longer padded into a square.
- Smart crop runs only when the source ratio is more than 15 percent away
  from 1:1, 4:3, or 3:4. Sources near those shapes produce one sticker.
  Sources far from them produce two: the full-frame version, then the
  cropped version, marked by a text reply attached to the cropped sticker.
- Sticker pack publisher is empty. The pack shows one name: `Graveyard BOT`.

### Removed
- CI job `docker-arm64`. `npm ci` under qemu failed at random with
  `Illegal instruction (core dumped)`, exit code 132, with no code change.
  ARM64 images are built on a real ARM64 host.

### Fixed
- The cropped-sticker label replied to the original photo instead of the
  cropped sticker. `notifyDm` ignored `quote: false` on the retry path.
  It now returns the sent message and accepts `quotedTo`.

## [1.2.0] - 2026-12-23

### Added
- `Dockerfile` targets `runtime` (547 MB) and `runtime-slim` (318 MB). Alpine
  base, Node from apk packages, ffmpeg and yt-dlp from apk.
- `docker-compose.yml` for Linux and `docker-compose.desktop.yml` for
  Docker Desktop. The second file is untested.
- `scripts/install.sh`: installer for Linux without Docker. Checks Node,
  installs dependencies, runs `--self-test`.
- `scripts/docker-watchdog.sh`: restarts an unhealthy container.
  Docker itself does not do that.
- `node index.js --self-test` mode as a healthcheck and quick check.
- Two new CI jobs: x86_64 image build, and arm64 image build through emulation.
- `src/paths.js` rejects `HOME="/"` and picks a writable directory.
- Compose uses `WA_UID` and `WA_GID` so SQLite can write to the volume.

### Changed
- `handleMedia` moved to `src/handlers/media.js` with a factory pattern.
- `handleDelete` and `handleDeleteByKey` moved to `src/handlers/delete.js`.
  `index.js` went from 5,240 to 4,500 lines.
- `src/paths.js` is the only place machine paths may live.

### Fixed
- Container failed to write the DB when the uid differed from the volume owner
  (`SQLITE_READONLY_DIRECTORY`).
- A container run with `--user` and no passwd entry created directories in `/.hermes`.

## [1.1.0] - 2026-12-23

### Added
- Structure: `src/`, `src/python/`, `scripts/`, `tests/`.
- `src/reply.js`: reply splitting, markdown stripping, language guessing,
  Hermes CLI output extraction.
- `src/time-wib.js`: single source for WIB time formatting.
- `src/sticker-command.js`: parser for the `.s` command and its flags.
- `tests/run.js` with a `--murni` option for the test set without ffmpeg.
- Flat ESLint config `eslint.config.mjs`. The `no-undef` rule is an error.
- Two-job CI: syntax and lint, then the full test suite with ffmpeg.
- `SECURITY.md`, `CHANGELOG.md`, `docs/ARCHITECTURE.md`.

### Fixed
- `mediaType is not defined`: every media send in DM failed with a
  ReferenceError. The variable now uses the `earlyMediaType` alias.
- `searchContext` was used outside the block where it was declared. Every
  time the 9Router fallback path ran, the result was a ReferenceError.
- The interim-message timer was never cleared on the error path because its
  declaration sat inside `try`.
- Two old tests cut function bodies out of `index.js`. Both now import the
  real modules.

### Changed
- The 2025 bot history moved from the `legacy-2025` branch to the
  `arsip-bot-2025` tag. A branch with unrelated history only shows an empty
  compare button.

## [1.0.0] - 2026-12-23

### Added
- First import from the production `wa-bridge`: Baileys 7, SQLite, menu,
  downloads, stickers, video splitting, AI answers through Hermes.
- Automatic push guard every 20 minutes.
