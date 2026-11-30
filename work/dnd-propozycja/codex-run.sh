#!/bin/bash -l
cd /mnt/d/dev/pingpong-pl/work/dnd-propozycja || exit 1
~/.local/bin/codex exec -m gpt-6.2-astra -c model_reasoning_effort=high -c features.code_mode_host=false \
  -s read-only --skip-git-repo-check --ephemeral --color never -o recenzja-codex.md - < PAKIET.md > codex.log 2>&1
echo "exit $?" >> codex.log
