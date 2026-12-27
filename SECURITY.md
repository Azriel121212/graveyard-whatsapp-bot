# Security

## Reporting a problem

Do not open a public issue for a security problem. Use the Security tab, then
"Report a vulnerability" in the GitHub repository. If that is not possible,
message the repository owner directly.

Include: reproduction steps, the commit version, and the impact. Do not
include tokens, keys, or the contents of `auth-state/`.

## Files that must never enter the repository

This list is also guarded by `.gitignore` and by `scripts/push-wabridge.sh`:

- `.env` and `.env.*` holding router keys, worker tokens, and phone numbers.
- `auth-state/` holding WhatsApp session credentials. Anyone holding this
  folder can take over the session. Never upload it, copy it into chat, or
  put it in a public archive.
- `node_modules/`, `*.bak`, `.mp3/`, `*.log`, `*.db*`, `tmp/`, `*.DANGEROUS`.

## Key handling

- Keys are stored in `~/.secrets/` with directory mode 700 and file mode 600.
- Git uses `GIT_ASKPASS` to fetch the token. The token is not written into the
  remote URL and does not enter `.git/config`.
- Never paste a token into chat, an issue, or a commit message. A token that
  has appeared in the open must be revoked and replaced.

## Trust boundaries

- Master commands are served only for the master number. Other group members
  get only the public functions: menu, download, sticker, split.
- AI answers in groups are for the master only.
- Input from WhatsApp, group titles, and sender names is treated as data, not
  as commands.

## Supported versions

Only the latest commit on `main`. Old versions are kept as archive tags and
receive no fixes.
