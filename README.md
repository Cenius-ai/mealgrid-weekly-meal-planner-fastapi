# Mealgrid Weekly Meal Planner — complete FastAPI recipe manager example app

**Mealgrid Weekly Meal Planner** gives you two paths: self-host the Apache-2.0-licensed FastAPI source as your own recipe manager, or [open it on cenius.ai](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi), describe the changes you want, and receive a new Mealgrid Weekly Meal Planner build with full rebrand rights. Mealgrid is a self-hosted, single-household web app built with FastAPI, uvicorn, Jinja2, SQLite, and server-rendered forms. Everything ships in this repo — no paywall, no hidden features, no separate Mealgrid Weekly Meal Planner download.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-FastAPI-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Mealgrid Weekly Meal Planner demo — recipe manager built with FastAPI](.github/media/hero.gif)

▶ **[See it in action](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi)** — full demo on the project page · [MP4](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Mealgrid Weekly Meal Planner recipe manager screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="Mealgrid Weekly Meal Planner recipe manager screenshot 2"/> <img src=".github/media/shot-3.png" width="32%" alt="Mealgrid Weekly Meal Planner recipe manager screenshot 3"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Sign in at `/login` with the seeded demo account (`cenius@cenius.ai` /
`cenius`), or create your own account — a new household starts with the same
10-meal library, an empty week and an empty pantry.

### Check the dashboard

`/dashboard` is the at-a-glance view of the current week: planned meals out of
21 slots (compared with last week), servings on the grid, shopping items per
aisle, skipped pantry staples, and the next few meals coming up. Each panel
links to the detailed screen behind it.

### Plan the week

1. `/` opens the current week: seven day columns, three meal rows.
2. In any empty cell, pick a meal from the dropdown. The servings box fills in
   with that recipe's base servings; change it if you are feeding more or fewer
   people. Press **Add**.
3. The cell now shows the meal, its servings and the scale factor (for example
   `×1½` when a 4-serving recipe is planned for 6).
4. Change the number in a filled cell and press **Save** to rescale it — the
   value survives a reload.
5. **Remove** clears the cell. Adding a second meal to the same day and slot
   replaces the first one (a slot holds one meal).
6. **Previous week** / **Next week** move through the calendar; the selected
   week is always in the URL (`/?week=2026-11-23`), so a week can be
   bookmarked or shared.

### Shop from the list

_Full guide: [`USAGE.md`](USAGE.md)_

## Features

- Local household authentication
- Shared weekly meal grid
- Per-meal servings scaling
- Auto shopping list by aisle
- Pantry staples exclusion

## Architecture

Open the repo and you'll find a complete FastAPI application (56 files). Top-level layout: `app/`, `tests/`, `tools/`. `install.sh` takes care of packages and initial data in a single pass; nothing else is required before launching. For environment-specific setup, see [`INSTALL.md`](INSTALL.md).

## FAQ

### What does it take to self-host Mealgrid Weekly Meal Planner?

Pull the repo, run `./install.sh`, and you are up — the script installs packages and pre-seeds the database. [`INSTALL.md`](INSTALL.md) covers any platform-specific tweaks.

### What is Mealgrid Weekly Meal Planner built with?

Powered by FastAPI. This repo is the real thing — full source, seed data, and all — ready to clone and start up. Highlights include local household authentication.

### How do I make Mealgrid Weekly Meal Planner my own brand?

White-labeling is supported: fork the MIT-licensed source and rebrand it yourself, or use [cenius.ai](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi) to make changes in a guided workspace — platform modifications come with full rebrand rights.

### Can I build a business on Mealgrid Weekly Meal Planner?

Yes — Apache-2.0-licensed, so commercial use, modification, and distribution are all permitted. Read the full terms in [LICENSE](LICENSE).

### How can I customize Mealgrid Weekly Meal Planner without editing code?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Mealgrid Weekly Meal Planner on the marketplace](https://cenius.ai/marketplace/p/mealgrid-weekly-meal-planner?ref=gh&utm_campaign=mealgrid-weekly-meal-planner-fastapi) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
