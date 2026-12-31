# CalendarConcierge project instructions

## Prompt history

Every prompt issued in this project and the response to it must be saved together in one file in `prompt-history/`.

The project hook in `.cursor/hooks.json` creates that file when a prompt is submitted and fills in the response when the agent finishes. Before ending a turn, check that the current prompt has a record.

- If a record exists and still says `_Waiting for response..._`, and you are in a cloud session or committing or pushing work in this turn, replace that placeholder with your final response and add `<!-- recorded-by:agent -->` on its own line directly below the first line of the file. Then commit and push the record with the rest of your work.
- If no record exists for the current prompt, create one named with the Eastern Time timestamp, such as `2026-12-28_15-44-00-EST.md`, using the same layout as the existing records, and include `<!-- recorded-by:agent -->`. In a cloud session, commit and push it.
- If a record exists in a local session and you are not committing anything, leave it for the hook to complete.
- Keep the prompt verbatim. Do not edit or delete earlier records.
- Record every prompt and response, even when the user asks for no changes to project files. Such a request covers every file except the prompt history.

## Terminology and technology

- "Canonical calendar" means the built-in CalendarConcierge calendar, not a household's preferred calendar.
- Custom server-side and edge components are written in Python.

## Project purpose

This project is a distributed web app that helps parents track their children's extracurricular schedules and catch changes announced by teams, coaches, and instructors across different channels. The recommended design is in `docs/architecture.md`. Protecting the privacy of parents and children is a core requirement for every change.
