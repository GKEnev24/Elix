#!/usr/bin/env bash
# Packs the source code of the last commit (no .env, keys or untracked files) for the submission.
set -euo pipefail
cd "$(dirname "$0")/.."
git archive --format=zip --prefix=Elix/ -o submission/01_project/Elix-source.zip HEAD -- . ':(exclude)submission'
echo "Created submission/01_project/Elix-source.zip"
unzip -l submission/01_project/Elix-source.zip | tail -1
