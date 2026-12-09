#!/bin/bash
# Osobna instancja Ollamy 0.40.21 dla gracza Bielik-Minitron-7B: port 11441, magazyn E:\ollama-minitron\models (GGUF nie na D:).
# Te same ustawienia co domyślna instancja :11434, na której grały gołe Bieliki w ed. 1.5 (FA=1, KV q8_0, keep-alive 30m).
# Użycie (source): start_mini_server; stop_mini_server.
OLLAMA=/mnt/c/Users/prow13r/AppData/Local/Programs/Ollama/ollama.exe
MPORT=11441
GWIP=$(ip route | awk '/^default/ {print $3; exit}')
export MINI_URL=http://$GWIP:$MPORT
MLOG=/mnt/d/dev/pingpong-pl/work-minitron/logs/ollama-minitron.log
mkdir -p "$(dirname $MLOG)"
mini_up() { curl -sf -m 5 "$MINI_URL/api/version" > /dev/null; }
start_mini_server() {
  local wsl="OLLAMA_HOST:OLLAMA_MODELS:OLLAMA_FLASH_ATTENTION:OLLAMA_KV_CACHE_TYPE:OLLAMA_KEEP_ALIVE:OLLAMA_NUM_PARALLEL:OLLAMA_MAX_LOADED_MODELS"
  if mini_up; then echo "port $MPORT już zajęty — przerywam"; return 1; fi
  env OLLAMA_HOST=0.0.0.0:$MPORT OLLAMA_MODELS='E:\ollama-minitron\models' OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 \
      OLLAMA_KEEP_ALIVE=30m OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 WSLENV="${WSLENV:+$WSLENV:}$wsl" \
      setsid nohup "$OLLAMA" serve >> $MLOG 2>&1 < /dev/null &
  for i in $(seq 40); do sleep 3; mini_up && break; done
  mini_up || { echo "instancja :$MPORT nie wstała"; return 1; }
  echo "$(date '+%F %T') instancja :$MPORT $(curl -sf $MINI_URL/api/version)"
}
stop_mini_server() {
  powershell.exe -NoProfile -Command "Get-NetTCPConnection -LocalPort $MPORT -State Listen -ErrorAction SilentlyContinue | ForEach-Object { \$o=\$_.OwningProcess; Get-CimInstance Win32_Process -Filter \"ParentProcessId=\$o\" | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }; Stop-Process -Id \$o -Force }" > /dev/null 2>&1 || true
  echo "$(date '+%F %T') instancja :$MPORT zatrzymana"
}
