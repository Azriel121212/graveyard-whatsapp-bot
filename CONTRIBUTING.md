# Contributing

This repository runs one WhatsApp number for one operator. Issues and pull
requests are reviewed, but a change is merged only when it keeps that setup
working. There is no support contract.

## Before you open a pull request

Run these three commands. Paste the output in the pull request.

```bash
npm test
npm run lint
node --check index.js
```

Tests that call ffmpeg or the network need those tools. State the tool versions
when a media or network test fails.

## Never commit

- `auth-state/` holds the WhatsApp session. Anyone with it can open the account.
- `.env` holds tokens and passwords.
- `node_modules/`, `data/`, `*.bak`, and media files.

Use `.env.example` for new variables. Add the variable name only, never a value.

## Style

- Comments explain why, in plain language. No restating the line below.
- Docs use short sentences and exact terms. No emoji, no decorative headings.
- Keep `index.js` free of new feature logic. New features go in `src/`.
- Paths come from `src/paths.js`. Do not add a second place that decides paths.

## Commit messages

Use an area prefix, in the imperative, in one line:

```
sticker: keep canvas ratio from the source
ci: drop arm64 emulation job
docs: rewrite README for a public repository
```

## Security reports

Do not open a public issue. Follow [SECURITY.md](SECURITY.md).
