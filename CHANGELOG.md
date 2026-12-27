# Changelog

## Unreleased

- Added the `agentctl` skill and command for desktop discovery, agent sessions
  and provider lifecycle hooks.
- Added the `desk` skill and command for progress updates and queued questions.
- Changed `agentbox` to give each agent session its own hidden box, with user
  takeover and automatic cleanup.
- Added command tests to `deno task check`, and a check that `bin/` commands are
  executable.
- Changed `scripts/install.sh` to check for command conflicts before linking
  skills.
- Added the `agentbox` skill and command for driving GUI apps in a nested
  Hyprland session instead of the live desktop.
- Added `scripts/install.sh` to link skills and their `bin/` commands in one
  step.
- Added the `open-pr` skill for opening reviewer-first pull requests.
- Added stacked pull request guidance to the `open-pr` skill.
- Added the initial Deno-based repository structure.
- Added validation for skill files and UI metadata.
- Added GitHub Actions checks.
- Added the MIT license.
- Added shell scripts for listing and linking skills.
- Changed skill linking to use the shared agents directory and offer optional
  Codex and Claude links.
- Fixed Claude skill links to respect `CLAUDE_CONFIG_DIR`.
