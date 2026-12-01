# CLAUDE.md

## To-dos (`docs/todo/`)

Tobias keeps a list of things he wants to build in [`docs/todo/`](docs/todo/README.md). Each one lists its hardware, software and safety blockers.

- **When he describes something he wants to implement** ("add a to-do", "I want to…", "eventually I'd like…"), write `docs/todo/YYYY-MM-DD-short-topic.md` from `docs/templates/todo.md`. Check the live system for the facts the blockers rest on, and quote what you read. Then add the row to the table in `docs/todo/README.md`. Keep `open` equal to the unticked boxes, and keep the README counts in step with the files.
- **When he picks up a project**, before changing anything, check `docs/todo/` for a matching to-do, including indirect matches (e.g. work on Caddy or certificates touches the trusted-certs to-do). If there is one, read it and list its **open blockers, safety first**, plus any "Depends on" to-dos that aren't finished. Proceed only once he has seen them. If he accepts a safety blocker as a risk, record that in the file with the date rather than ticking it.
- **Tick a blocker only when its fix is done and verified**, not when it's planned. When the work ships, write the normal writeup, set the to-do to `status: complete` with a link to the writeup, and move its row to **Done**.
- Names, email addresses and secrets of family members stay out of to-do files (the repo is public). Use `<SET-ON-HOST>` as elsewhere.
