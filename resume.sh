#!/bin/zsh
# launchd calls this every 5 minutes. Two jobs:
# 1. Catch up: no complete daily run since the last 9:00 (the laptop was shut or in a dark wake)
#    and someone is using the laptop now. oa.catch_up decides; see its docstring.
# 2. Resume: rerun the tracker after a rate-limit stop, once the quota window has reset.
#    oa.sort writes the wanted epoch time to logs/resume_at.
cd "${0:A:h}"
if .venv/bin/python -m oa.catch_up; then
  exec /bin/zsh run_daily.sh
fi
[[ -f logs/resume_at ]] || exit 0
(( $(date +%s) >= $(<logs/resume_at) )) || exit 0
rm -f logs/resume_at
# --no-push: the scheduled daily run pushes; a resume only needs to sort and rebuild locally.
exec /bin/zsh run_daily.sh --no-push
