#!/bin/sh
# Wrapper: low priority always; CPU pinning to cores 6,7 only when the machine has >= 8 CPUs
# and taskset exists (CI runners with 4 CPUs run unpinned).
# Usage: ingest/run.sh targets.csv OUTDIR [fetch.py options...]
here=$(cd "$(dirname "$0")" && pwd)
pin=""
if command -v taskset >/dev/null 2>&1 && [ "$(nproc 2>/dev/null || echo 1)" -ge 8 ]; then
  pin="taskset -c ${LABEL_CPUS:-6,7}"
fi
exec nice -n 19 $pin python3 -I "$here/fetch.py" "$@"
