#!/usr/bin/env bash
# AdGlance desktop launcher for Linux and WSL2.
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
fail() { printf '\n%s\n' "$*" >&2; exit 1; }
[[ "$(uname -s)" == Linux ]] || fail "Run this in Linux or Ubuntu on WSL2. See SETUP.md."
case "${1:-}" in
  ""|--stop|--check|--participant-rewards) ;;
  *) fail "Usage: bash start.sh [--check | --stop | --participant-rewards]" ;;
esac
[[ -f backend/server.py && -f web/index.html ]] || fail "Run from a complete checkout. The server or the built dashboard is missing."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null ||
  fail "Install Python 3.10 or later inside Linux. See SETUP.md."

# WSL launches non-interactive shells. Load nvm only when needed.
has_node() {
  node -e 'process.exit((process.platform !== "linux" || Number(process.versions.node.split(".")[0]) < 22) ? 1 : 0)' 2>/dev/null &&
    command -v npm >/dev/null
}
if ! has_node && [[ -s "${NVM_DIR:-$HOME/.nvm}/nvm.sh" ]]; then
  export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
  set +eu
  # shellcheck disable=SC1091
  source "$NVM_DIR/nvm.sh"
  set -eu
fi
has_node || fail "Install Linux Node.js 22 or newer with npm inside your Linux environment. See SETUP.md."

# OffCKB 0.5.1 resolves Linux paths via XDG. Keep keys and data outside the checkout.
runtime="$HOME/.local/share/adglance"
# Scope these overrides to OffCKB and the server. The browser keeps its usual profile.
local_env=(env "XDG_DATA_HOME=$runtime/data" "XDG_CONFIG_HOME=$runtime/config"
           "XDG_CACHE_HOME=$runtime/cache" "XDG_STATE_HOME=$runtime/state"
           "PATH=$runtime/tools/node_modules/.bin:$PATH")
cli="$runtime/tools/node_modules/.bin/offckb"
devnet="$runtime/data/offckb-nodejs/devnet"

if [[ "${1:-}" == --stop ]]; then
  [[ -x "$cli" && -f "$devnet/data/logs/daemon.pid" ]] || fail "No AdGlance daemon found."
  exec "${local_env[@]}" "$cli" node stop
fi

# Abort if the standard local ports are occupied. Never take over another chain.
python3 - <<'PY'
import socket
busy = []
for port in (8767, 8114, 8115, 18114, 28114, 21714, 21715, 8344, 8345):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            busy.append(str(port))
if busy:
    raise SystemExit("Local port(s) in use: " + ", ".join(busy) +
                     ". Close the other session before starting. See SETUP.md.")
PY
[[ ! -f "$devnet/fork.json" ]] || fail "This folder contains a chain fork. AdGlance requires a plain, isolated devnet."
if [[ "${1:-}" == --check ]]; then
  printf 'Runtime and port checks passed. No services started.\n'
  exit 0
fi
mkdir -p "$runtime/tools" "$runtime/app"
if [[ ! -x "$cli" ]] || [[ "$("${local_env[@]}" "$cli" --version 2>/dev/null || true)" != 0.5.1 ]]; then
  printf 'Installing OffCKB 0.5.1 in the AdGlance tools folder…\n'
  npm install --prefix "$runtime/tools" --ignore-scripts --no-audit --no-fund --save-exact @offckb/cli@0.5.1 ||
      fail "Could not install OffCKB. Check internet access in Linux and try again."
fi
[[ "$("${local_env[@]}" "$cli" --version)" == 0.5.1 ]] || fail "Expected OffCKB 0.5.1. Check the local tools folder in SETUP.md."

server=""
started=0
stop_adglance() {
  trap - EXIT INT TERM HUP
  if [[ -n "$server" ]]; then
    kill -TERM "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
  fi
  if [[ "$started" == 1 ]]; then
    printf '\nStopping the local AdGlance nodes…\n'
    "${local_env[@]}" "$cli" node stop || printf 'If nodes remain, run bash start.sh --stop in this folder.\n' >&2
  fi
}
trap stop_adglance EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
printf 'Starting two local Fiber nodes. The first run downloads the development binaries.\n'
"${local_env[@]}" "$cli" node --fiber --daemon || fail "The development network could not start. Check the message above and SETUP.md."
started=1
extra=()
if [[ "${1:-}" == --participant-rewards ]]; then extra+=(--participant-rewards); fi
if [[ -n "${ADGLANCE_PARTICIPANT_ORIGIN:-}" ]]; then
  extra+=(--participant-origin "$ADGLANCE_PARTICIPANT_ORIGIN")
fi
if [[ -n "${ADGLANCE_PUBLISHER_ORIGIN:-}" ]]; then
  extra+=(--publisher-origin "$ADGLANCE_PUBLISHER_ORIGIN")
fi
"${local_env[@]}" python3 -u backend/server.py --port 8767 --open-channel --data "$runtime/app" "${extra[@]}" &
server=$!
python3 - <<'PY'
import http.client
import json
import os
import shutil
import subprocess
import time
import webbrowser

print("Waiting for the local Fiber channel. Press Ctrl+C here to stop.", flush=True)
for _ in range(600):
    client = http.client.HTTPConnection("127.0.0.1", 8767, timeout=2)
    try:
        client.request("GET", "/api/status", headers={"Host": "127.0.0.1:8767"})
        response = client.getresponse()
        status = json.loads(response.read()) if response.status == 200 else {}
        if isinstance(status, dict) and status.get("network") == "devnet" and status.get("ready") is True:
            break
    except (OSError, ValueError, http.client.HTTPException):
        pass
    finally:
        client.close()
    time.sleep(0.5)
else:
    raise SystemExit("The local devnet did not become ready. Check the server output above.")
url = "http://127.0.0.1:8767/"
print("\nOpen", url, "in your browser. Keep this window open.")
print("The local devnet is ready. Press Ctrl+C here to stop.\n", flush=True)
try:
    if os.getenv("WSL_DISTRO_NAME") and shutil.which("cmd.exe"):
        subprocess.Popen(["cmd.exe", "/d", "/c", "start", "", url],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        webbrowser.open(url)
except (OSError, webbrowser.Error):
    pass
PY
wait "$server"
server=""
