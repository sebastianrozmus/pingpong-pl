#!/bin/bash
# Osobna instancja Ollamy 0.40.21 dla sędziego Bielik: port 11440, magazyn E:\ollama-judge\models (kopie blobów, bez D:).
# Użycie (source): start_judge_server [cpu]; stop_judge_server.  CPU: CUDA_VISIBLE_DEVICES=-1, bez Vulkana.
OLLAMA=/mnt/c/Users/prow13r/AppData/Local/Programs/Ollama/ollama.exe
JPORT=11440
GWIP=$(ip route | awk '/^default/ {print $3; exit}')
export OLLAMA_URL=http://$GWIP:$JPORT
JLOG=/mnt/d/dev/pingpong-pl/judge-rarog/out/ollama-judge.log
api_up() { curl -sf -m 5 "$1/api/version" > /dev/null; }
start_judge_server() {
  local extra="" wsl="OLLAMA_HOST:OLLAMA_MODELS:OLLAMA_FLASH_ATTENTION:OLLAMA_KV_CACHE_TYPE:OLLAMA_KEEP_ALIVE:OLLAMA_NUM_PARALLEL:OLLAMA_MAX_LOADED_MODELS"
  if api_up $OLLAMA_URL; then echo "port $JPORT już zajęty — przerywam"; return 1; fi
  if [ "${1:-}" = cpu ]; then extra="CUDA_VISIBLE_DEVICES=-1 OLLAMA_VULKAN=0"; wsl="$wsl:CUDA_VISIBLE_DEVICES:OLLAMA_VULKAN"; fi
  env OLLAMA_HOST=0.0.0.0:$JPORT OLLAMA_MODELS='E:\ollama-judge\models' OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 \
      OLLAMA_KEEP_ALIVE=30m OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 $extra WSLENV="${WSLENV:+$WSLENV:}$wsl" \
      setsid nohup "$OLLAMA" serve >> $JLOG 2>&1 < /dev/null &
  for i in $(seq 40); do sleep 3; api_up $OLLAMA_URL && break; done
  api_up $OLLAMA_URL || { echo "instancja :$JPORT nie wstała"; return 1; }
  echo "$(date '+%F %T') instancja :$JPORT $(curl -sf $OLLAMA_URL/api/version) ${1:-gpu}"
}
stop_judge_server() {
  powershell.exe -NoProfile -Command "Get-NetTCPConnection -LocalPort $JPORT -State Listen -ErrorAction SilentlyContinue | ForEach-Object { \$o=\$_.OwningProcess; Get-CimInstance Win32_Process -Filter \"ParentProcessId=\$o\" | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }; Stop-Process -Id \$o -Force }" > /dev/null 2>&1 || true
  echo "$(date '+%F %T') instancja :$JPORT zatrzymana"
}
