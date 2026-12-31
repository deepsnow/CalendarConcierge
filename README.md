# CalendarConcierge

A planned web app that helps parents keep up with their children's extracurricular schedules. It gathers updates from the email, text messages, social media, and team apps that coaches and instructors use, and shows one current calendar for the household.

This project currently holds the product concept, suggested names, and the recommended architecture.

## Contents

- `docs/app-names.md`: suggested names for the app.
- `docs/architecture.md`: the recommended architecture, security design, and compliance targets.
- `prompt-history/`: a timestamped record of each prompt and its response.
- `AGENTS.md`: instructions for agents working in this project.
- `.cursor/hooks.json` and `.cursor/hooks/record-prompt.mjs`: automatic recording of prompts and responses.

## Prompt history

Each exchange is saved as one Markdown file in `prompt-history/`, named with its Eastern Time timestamp, for example `2026-12-28_15-44-00-EST.md`. The file contains the prompt followed by the response.

The automatic recorder needs Node.js on your PATH. If Node.js is unavailable, `AGENTS.md` directs the agent to write the record itself.

## Running locally

There is no application code to run yet. The canonical local copy of this project is `C:\doug\ai_code\grok\calendarconcierge`. Open that folder in Grok Build to continue.
