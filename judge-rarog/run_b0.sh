#!/bin/bash
# Część B (GPU): sędzia Raróg+Bielik. Uruchamiać TYLKO, gdy linia 1 D:\neuro-train\RAM-BUSY.txt zaczyna się od "free"
# (zwykle przez waiter_b.sh). Etap 1: ablacja B0–B3 na S16 (512 rozmów) + 10% powtórek; etap 2: pełna edycja 1.5 dla
# najlepszego wariantu (najwyższa średnia Spearmana per rozmowa z sędziami API po w_roli/zabawa/jezyk/wynik); analiza.
# Zatrzymanie: kill -TERM -- -$(cat /mnt/d/dev/pingpong-pl/judge-rarog/out/run_b0.pgid)
set -u
J=/mnt/d/dev/pingpong-pl/judge-rarog
BUSY=/mnt/d/neuro-train/RAM-BUSY.txt
OWNER="pingpong-judge-B0:$$"
NVSMI=/usr/lib/wsl/lib/nvidia-smi
cut -d" " -f5 /proc/$$/stat > $J/out/run_b0.pgid
ts() { date '+%Y-%m-%d %H:%M'; }
prepend() { local tmp; tmp=$(mktemp "$BUSY.XXXX"); { printf '%s\n' "$1"; cat "$BUSY"; } > "$tmp" && mv "$tmp" "$BUSY"; }
source $J/ollama_judge.sh
CLAIMED=0; RC_NOTE=""
release() {
  local rc=$1
  stop_judge_server
  if [ "$CLAIMED" = 1 ]; then prepend "free $(ts) (pingpong judge B0 (sam Bielik) done, rc=$rc$RC_NOTE) [owner=$OWNER]"; CLAIMED=0; fi
}
trap 'rc=$?; release $rc; exit $rc' EXIT
trap 'exit 143' TERM INT
first=$(head -n 1 "$BUSY" | tr -d '\r')
case "$first" in free*) ;; *) echo "$(ts) RAM-BUSY zajęty: $first — koniec"; exit 3 ;; esac
prepend "busy $(ts) pingpong judge B0 sam Bielik, pełna edycja 1.5 (WSL judge-rarog/run_b0.sh: Ollama :11440, ~5-8 h) [owner=$OWNER]"
CLAIMED=1
echo "$(ts) zajęto RAM-BUSY"
for i in $(seq 30); do
  u=$($NVSMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ')
  [ "${u:-99999}" -lt 4000 ] && break
  echo "$(ts) GPU zajęte (${u} MiB), czekam"; sleep 120
done
[ "${u:-99999}" -lt 4000 ] || { RC_NOTE=", GPU nie zwolniło się"; exit 4; }
start_judge_server || exit 5
cd $J
source ~/straznik-venv/bin/activate
python bielik_judge.py --variants B0 --all >> $J/out/run_b0_calls.log 2>&1 || exit 7
python $J/analyze.py > $J/out/analyze_b0.txt 2>&1
date '+%F %T' > $J/out/B0_END
echo "$(ts) koniec B0"
