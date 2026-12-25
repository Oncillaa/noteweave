<div align="center">

**[Open the app online →](https://oncillaa.github.io/apps/noteweave/)** · [Downloads](https://github.com/Oncillaa/noteweave/releases) · [All 15 portable tools](https://github.com/Oncillaa/oncilla-offline-studio/releases/tag/v1.1.0)

<img src="docs/banner.svg" width="100%" alt="NoteWeave · Keep the work, keep the words">

[Русский](README.ru.md) · [Run locally](#run-locally) · [Example vault](examples/notebook-en.json) · [Mobile screenshot](docs/mobile.png) · [MIT](LICENSE)

</div>

**A quiet place for plans, notes, and working code.** NoteWeave is a local Markdown notebook with a live preview, search, tags, and portable JSON backups. No account, upload, hosted database, analytics, or runtime dependencies.

[![NoteWeave desktop with release-checklist Markdown and the rendered preview](docs/desktop.png)](docs/desktop.png)

## Workflow

- Create notes, write Markdown, and add comma-separated tags. Sort by last edit or title, and search titles, body text and tags.
- Switch between editor, live preview, and split view. On a small screen the notes library can collapse to leave more room to write. Both RU and EN interfaces are built in; the language switch never rewrites your notes.
- Notes are saved in this browser when local storage is available. The indicator shows pending, saved, or memory-only mode. The fictional first-run examples help you discover the features.
- Download one note as original Markdown, or save the complete notebook as a compact JSON backup. Import a NoteWeave backup to merge notes or replace the notebook, with an explicit replacement confirmation.

The included [English](examples/notebook-en.json) and [Russian](examples/notebook-ru.json) sample backups are synthetic and contain no private information.

## The preview is a safe Markdown subset

| Supported | Rendered as literal text / outside scope |
| :--- | :--- |
| Headings 1–6, paragraphs, ordered and bullet lists | Arbitrary raw HTML or scripts |
| **Bold**, *italic*, inline code, fenced code, quotes and horizontal rules | Remote image embeds and rich media |
| Visual task-list markers, explicit HTTP(S) text links | Nested list/formatting engines, Markdown tables, footnotes, active task checkboxes |

The preview creates text nodes and a fixed set of DOM elements, never interprets note contents as HTML, and never fetches image URLs. Invalid, local-file, credential-bearing and non-HTTP(S) URLs stay literal. Clicking an allowed link intentionally asks the browser to open that destination in a new tab; the destination may observe the visit. This is not a full CommonMark implementation. Downloaded Markdown retains the source text; a different Markdown renderer may handle it differently.

## Backups and privacy

JSON backups include note IDs, timestamps, titles, Markdown, and tags. Merging preserves current notes: exact matching copies are skipped, conflicting IDs receive a fresh ID, and other notes are added. Replacement and deletion require an explicit action inside the app. A failed parse or oversized import does not replace the notebook.

Local storage is **not encrypted** and is tied to the browser profile and web origin. Other scripts from that origin or someone with access to the profile could read stored text. The app attempts to detect another tab changing the stored notebook and pauses local saving rather than blindly overwriting that copy. Avoid editing several tabs at once; browser storage is not a transactional shared database. If storage is unavailable or unreadable, work can continue in memory and be exported. The recovery dialog can download unreadable stored text or explicitly replace it. Keep backups before clearing browser data or switching browsers/devices.

Limits: **2 MiB** of UTF-8 compact vault JSON, **200 notes**, **160 UTF-16 code units** per title, **60,000 code units** per Markdown body, up to **16 tags** of **40 code units** each. The preview has separate rendering ceilings and may shorten an unusually large document without changing the saved source.

## Run locally

Requires Node.js 20+ for the included server or tests:

```bash
npm start
```

Open [http://127.0.0.1:8789/](http://127.0.0.1:8789/). The server binds to loopback and serves only the app's static allowlist. No install or build step. Any other local static server also works; opening `index.html` directly as a file is not supported because the browser loads JavaScript modules.

For static hosting publish **only** `index.html`, `src/`, and `assets/mark.svg`. Paths are relative and work below a nested GitHub Pages directory. There is no backend or service worker.

## Verify

```bash
npm test                        # No npm install
# Optional real Chromium desktop + mobile acceptance test:
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/browser_smoke.py
```

Use `--screenshots docs` to refresh actual app captures; `--chromium /path/to/chromium` selects an existing browser. The browser suite verifies real local saving and reload, cross-tab conflict handling, corrupt-store recovery, actual Markdown/JSON downloads, merge and replace flows, inert markup, both languages, narrow screens and the nested `/apps/noteweave/` path. Physical devices and Safari were not tested.

[MIT license](LICENSE)
