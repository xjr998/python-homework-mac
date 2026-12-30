#!/bin/bash
# macOS Apple Silicon: 全程使用同目录原生运行时。
cd -- "$(dirname -- "$0")" || exit 1
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
PY="./runtime/python/bin/python3"
if [ ! -x "$PY" ]; then
  echo "Bundled Python missing/not executable. Keep the complete extracted folder."
  read -r -p "Press Return to close... "
  exit 1
fi
"$PY" tools/verify.py && "$PY" -m unittest discover -s tests -v
RESULT=$?
read -r -p "Tests finished. Press Return to close... "
if [ "$RESULT" -ne 0 ]; then
  read -r -p "Failed. Press Return to close... "
fi
exit "$RESULT"
