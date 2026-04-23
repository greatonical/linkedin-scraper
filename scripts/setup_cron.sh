#!/usr/bin/env bash
# Install/update a cron entry for the LinkedIn bot.
#
# Usage:
#   bash scripts/setup_cron.sh             # default: every 2 hours
#   bash scripts/setup_cron.sh 90          # every 90 minutes (uses :00 and :30 heuristic)
#   bash scripts/setup_cron.sh remove      # remove the entry
#
# The script is idempotent — it replaces any existing LinkedIn-bot entry.

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_PY="${PROJECT_DIR}/.venv/bin/python"
LOG_FILE="${PROJECT_DIR}/logs/run.log"
MARKER="# linkedin-scraper-bot"

if [[ ! -x "${VENV_PY}" ]]; then
  echo "ERROR: venv python not found at ${VENV_PY}" >&2
  echo "Create venv first: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt" >&2
  exit 1
fi

mkdir -p "${PROJECT_DIR}/logs"

# --- Arg parsing ---
MODE="${1:-120}"

remove_existing() {
  local current
  current="$(crontab -l 2>/dev/null || true)"
  if grep -q "${MARKER}" <<<"${current}" 2>/dev/null; then
    echo "${current}" | grep -v "${MARKER}" | crontab -
    echo "Removed existing LinkedIn bot cron entry."
  else
    echo "No existing LinkedIn bot cron entry found."
  fi
}

if [[ "${MODE}" == "remove" ]]; then
  remove_existing
  exit 0
fi

# --- Build cron expression ---
case "${MODE}" in
  60)   CRON_EXPR="0 * * * *" ;;          # top of every hour
  90)   CRON_EXPR="0,30 */3 * * *" ;;     # :00 and :30, every 3 hours (approx 90min)
  120)  CRON_EXPR="0 */2 * * *" ;;        # every 2 hours (recommended default)
  180)  CRON_EXPR="0 */3 * * *" ;;        # every 3 hours
  240)  CRON_EXPR="0 */4 * * *" ;;        # every 4 hours
  *)
    echo "Unknown interval: ${MODE}" >&2
    echo "Supported: 60, 90, 120, 180, 240 (minutes), or 'remove'" >&2
    exit 1
    ;;
esac

CRON_LINE="${CRON_EXPR} cd ${PROJECT_DIR} && ${VENV_PY} -m src.main >> ${LOG_FILE} 2>&1 ${MARKER}"

remove_existing
(crontab -l 2>/dev/null || true; echo "${CRON_LINE}") | crontab -

echo
echo "Installed cron entry:"
echo "  ${CRON_LINE}"
echo
echo "View current crontab:  crontab -l"
echo "Tail the log:          tail -f ${LOG_FILE}"
echo
if [[ "$(uname)" == "Darwin" ]]; then
  cat <<'HINT'
macOS note:
  Cron may need Full Disk Access to read your session file and launch Chromium.
  System Settings → Privacy & Security → Full Disk Access → add /usr/sbin/cron
  (Click +, then Cmd+Shift+G, paste /usr/sbin/cron, Open, toggle on.)

  Also: set "scraper.headless": true in config.json before relying on cron,
  and consider using caffeinate/pmset so your Mac doesn't sleep.
HINT
fi
