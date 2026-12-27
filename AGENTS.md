# Working in this repository

Skills live in `skills/`. Each skill directory there must contain `SKILL.md`.
Keep the entrypoint short. Put instructions that apply only to one mode in
`references/`, and link them from `SKILL.md` where an agent needs to read them.

Use lowercase letters, digits, and hyphens for skill names. The directory name
and the `name` field in `SKILL.md` must match.

Add `scripts/`, `references/`, or `assets/` only when the skill uses them. Do
not add empty directories or placeholder files.

A skill that ships a command puts it in `bin/`, executable. `scripts/install.sh`
links everything there into `~/.local/bin`, so the command and the skill that
documents it stay one unit.

Run `deno task check` after changing a skill. It runs the tests in `tests/` too.
Run any changed helper scripts as well.

`agentbox` and `desk` import `skills/agentctl/scripts/session.py`, so a change
there affects all three commands.

Do not commit secrets, generated caches, or local Codex configuration.
