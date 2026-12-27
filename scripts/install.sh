#!/usr/bin/env bash

set -euo pipefail

script_directory="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
skills_directory="$(dirname -- "$script_directory")/skills"
bin_directory="${SKILLS_BIN_DIR:-$HOME/.local/bin}"

declare -a skill_names=()

if (( $# > 0 )); then
  skill_names=("$@")
else
  shopt -s nullglob
  for skill_file in "$skills_directory"/*/SKILL.md; do
    skill_names+=("$(basename -- "$(dirname -- "$skill_file")")")
  done
fi

if (( ${#skill_names[@]} == 0 )); then
  printf '%s\n' "No skills found."
  exit 0
fi

declare -a command_sources=()
shopt -s nullglob
for skill_name in "${skill_names[@]}"; do
  for command_path in "$skills_directory/$skill_name"/bin/*; do
    if [[ -f $command_path && -x $command_path ]]; then
      command_sources+=("$command_path")
    fi
  done
done

# Check commands before linking skills, so a conflict leaves nothing half installed.
has_error=0
for command_path in "${command_sources[@]}"; do
  destination="$bin_directory/$(basename -- "$command_path")"
  if [[ -L $destination ]] && [[ $(readlink -- "$destination") == "$command_path" ]]; then
    continue
  fi
  if [[ -e $destination || -L $destination ]]; then
    printf 'error: destination already exists: %s\n' "$destination" >&2
    has_error=1
  fi
done

if (( has_error != 0 )); then
  exit 1
fi

"$script_directory/link-skills.sh" "${skill_names[@]}"

if (( ${#command_sources[@]} == 0 )); then
  exit 0
fi

mkdir -p -- "$bin_directory"

for command_path in "${command_sources[@]}"; do
  command_name="$(basename -- "$command_path")"
  destination="$bin_directory/$command_name"

  if [[ -L $destination ]] && [[ $(readlink -- "$destination") == "$command_path" ]]; then
    printf 'already linked %s in %s\n' "$command_name" "$bin_directory"
    continue
  fi

  ln -s -- "$command_path" "$destination"
  printf 'linked %s in %s\n' "$command_name" "$bin_directory"
done

case ":${PATH}:" in
  *":$bin_directory:"*) ;;
  *) printf 'warning: %s is not in PATH\n' "$bin_directory" >&2 ;;
esac
