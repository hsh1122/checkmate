#!/bin/zsh
cd "${0:A:h}" || exit 1
if [[ -x .venv/bin/python3 ]]; then
  exec .venv/bin/python3 server.py --course-dir .. --open
else
  exec python3 server.py --course-dir .. --open
fi
