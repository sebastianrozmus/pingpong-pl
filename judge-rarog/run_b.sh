#!/bin/bash
# Część B (GPU): sędzia Raróg+Bielik. Uruchamiać TYLKO, gdy linia 1 D:\neuro-train\RAM-BUSY.txt zaczyna się od "free"
# (zwykle przez waiter_b.sh). Etap 1: ablacja B0–B3 na S16 (512 rozmów) + 10% powtórek; etap 2: pełna edycja 1.5 dla
# najlepszego wariantu (najwyższa średnia Spearmana per rozmowa z sędziami API po w_roli/zabawa/jezyk/wynik); analiza.
# Zatrzymanie: kill -TERM -- -$(cat /mnt/d/dev/pingpong-pl/judge-rarog/out/run_b.pgid)
set -u
J=/mnt/d/dev/pingpong-pl/judge-rarog
BUSY=/mnt/d/neuro-train/RAM-BUSY.txt
OWNER="pingpong-judge-bielik:$$"
NVSMI=/usr/lib/wsl/lib/nvidia-smi
cut -d" " -f5 /proc/$$/stat > $J/out/run_b.pgid
ts() { date '+%Y-%m-%d %H:%M'; }
prepend() { local tmp; tmp=$(mktemp "$BUSY.XXXX"); { printf '%s\n' "$1"; cat "$BUSY"; } > "$tmp" && mv "$tmp" "$BUSY"; }
source $J/ollama_judge.sh
CLAIMED=0; RC_NOTE=""
release() {
  local rc=$1
  stop_judge_server
  if [ "$CLAIMED" = 1 ]; then prepend "free $(ts) (pingpong judge Raróg+Bielik done, rc=$rc$RC_NOTE) [owner=$OWNER]"; CLAIMED=0; fi
}
trap 'rc=$?; release $rc; exit $rc' EXIT
trap 'exit 143' TERM INT
first=$(head -n 1 "$BUSY" | tr -d '\r')
case "$first" in free*) ;; *) echo "$(ts) RAM-BUSY zajęty: $first — koniec"; exit 3 ;; esac
prepend "busy $(ts) pingpong judge Raróg+Bielik (WSL /mnt/d/dev/pingpong-pl/judge-rarog/run_b.sh: Ollama :11440 E:\ollama-judge, Bielik-11B v3.2 Q5_K_M; ablacja B0–B3 na S16 ~8-11 h, potem pełna edycja 1.5 najlepszego wariantu ~5-8 h) [owner=$OWNER]"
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
python bielik_judge.py --variants ${VARIANTS:-B0,B1,B2,B3} --pids $J/s16.txt --repeat 0.1 >> $J/out/run_b_calls.log 2>&1 || exit 6
python $J/analyze.py > $J/out/analyze_stage1.txt 2>&1
BEST=$(python3 -c "
import json; a=json.load(open('$J/out/analysis.json'))['bielik']
sc={n:sum(v[k][0] for k in ('w_roli','zabawa','jezyk','wynik'))/4 for n,v in a.items() if not n.endswith('cpu15b') and n in ('B0','B1','B2','B3')}
print(max(sc,key=sc.get))")
echo "$(ts) najlepszy wariant: $BEST"; echo "$BEST" > $J/out/best_variant.txt
python bielik_judge.py --variants $BEST --all >> $J/out/run_b_calls.log 2>&1 || exit 7
python $J/analyze.py > $J/out/analyze_final.txt 2>&1
date '+%F %T' > $J/out/B_END
echo "$(ts) koniec"
