#!/bin/bash
# Krok 4 kolejki GPU: szybki test gołego Bielik-Minitron-7B-v3.0 w PingPong-PL 1.5 (bez treningu), porównanie z gołym
# Bielikiem 11B v3.0 i v3.2 z ed. 1.5. Rozmówca claude-haiku-5-5 przez llm_proxy (jak w ed. 1.5; zgoda użytkownika na
# koszt, bezpiecznik 10 $). Sędziowie tylko lokalni: Raróg A (CPU, flock + systemd-run) i B1 (Bielik-11B-v3.2 + Raróg).
# Uruchamia waiter_minitron.sh. Zatrzymanie: kill -TERM -- -$(cat /mnt/d/dev/pingpong-pl/work-minitron/logs/run.pgid)
set -u
P=/mnt/d/dev/pingpong-pl; W=$P/work-minitron; J=$P/judge-rarog
BUSY=/mnt/d/neuro-train/RAM-BUSY.txt; K=/mnt/d/neuro-train/KOLEJKA
OWNER="minitron-pp:$$"
MODEL=hf.co/speakleash/Bielik-Minitron-7B-v3.0-Instruct-GGUF:Q5_K_M
TAG=bielik-minitron-7b-v3.0
PXP=11504; PX=http://localhost:$PXP
NVSMI=/usr/lib/wsl/lib/nvidia-smi
COST_MAX=10
mkdir -p $W/logs $K
cut -d" " -f5 /proc/$$/stat > $W/logs/run.pgid
ts() { date '+%Y-%m-%d %H:%M'; }
prepend() { local tmp; tmp=$(mktemp "$BUSY.XXXX"); { printf '%s\n' "$1"; cat "$BUSY"; } > "$tmp" && mv "$tmp" "$BUSY"; }
source $W/ollama_minitron.sh
source $J/ollama_judge.sh
CLAIMED=0; RC_NOTE=""; SM=0; SJ=0; PXPID=""; RUNPID=""
release() {
  local rc=$1
  [ -n "$RUNPID" ] && kill -TERM $RUNPID 2>/dev/null
  [ -n "$PXPID" ] && kill -TERM -- -$PXPID 2>/dev/null
  [ "$SM" = 1 ] && stop_mini_server
  [ "$SJ" = 1 ] && stop_judge_server
  if [ "$CLAIMED" = 1 ]; then prepend "free $(ts) (minitron-pp done, rc=$rc$RC_NOTE) [owner=$OWNER]"; CLAIMED=0; fi
  printf '%s rc=%s%s (minitron-pp, log work-minitron/logs/run.log)\n' "$(date '+%F %T')" "$rc" "$RC_NOTE" > $K/K4_END
}
trap 'rc=$?; release $rc; exit $rc' EXIT
trap 'exit 143' TERM INT
first=$(head -n 1 "$BUSY" | tr -d '\r')
case "$first" in free*) ;; *) RC_NOTE=", RAM-BUSY zajęty"; echo "$(ts) RAM-BUSY zajęty: $first — koniec"; exit 3 ;; esac
prepend "busy $(ts) minitron-pp: goły Bielik-Minitron-7B w PingPong 1.5 (WSL work-minitron/run_minitron.sh: Ollama :11441 E:, rozmówca Haiku API, potem Raróg A + sędzia B1 :11440, ~2,5 h) [owner=$OWNER]"
CLAIMED=1
echo "$(ts) zajęto RAM-BUSY"
for i in $(seq 30); do
  u=$($NVSMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ')
  [ "${u:-99999}" -lt 4000 ] && break
  echo "$(ts) GPU zajęte (${u} MiB), czekam"; sleep 120
done
[ "${u:-99999}" -lt 4000 ] || { RC_NOTE=", GPU nie zwolniło się"; exit 4; }
GPU0=$u
start_mini_server || { RC_NOTE=", instancja :11441"; exit 5; }
SM=1
PP_ANTHROPIC_KEY_FILE=/mnt/d/neuro-train/.anthropic-key OLLAMA_UPSTREAM=$MINI_URL \
  setsid nohup ~/pp-venv/bin/python $P/llm_proxy.py --port $PXP >> $W/logs/proxy.log 2>&1 < /dev/null &
PXPID=$!
for i in $(seq 20); do sleep 2; curl -sf -m 5 $PX/usage > /dev/null && break; done
curl -sf -m 5 $PX/usage > /dev/null || { RC_NOTE=", proxy"; exit 6; }
cost() { curl -sf -m 10 $PX/usage | python3 -c 'import json,sys; u=json.load(sys.stdin).get("claude-haiku-5-5",[0,0,0]); print(f"{u[0]*0.10/1e6+u[1]*0.50/1e6:.3f} {u[0]} {u[1]} {u[2]}")' 2>/dev/null || echo "0 0 0 0"; }
PEAK=0
gen() {   # gen MODE TAG
  cd $P
  OLLAMA_URL=$PX ~/pp-venv/bin/python run.py --protocol 1.5 --interrogator-model claude-haiku-5-5 --workdir $W \
    --backend ollama --player "$MODEL" --tag "$2" --mode "$1" >> $W/logs/gen-$2.log 2>&1 &
  RUNPID=$!
  while kill -0 $RUNPID 2>/dev/null; do
    sleep 30
    u=$($NVSMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ')
    [ "${u:-0}" -gt "$PEAK" ] && PEAK=$u
    set -- "$1" "$2" $(cost)
    if python3 -c "import sys; sys.exit(0 if float('$3') > $COST_MAX else 1)"; then
      echo "$(ts) koszt rozmówcy $3 \$ > $COST_MAX \$ — STOP"; RC_NOTE=", koszt rozmówcy > $COST_MAX \$"; kill -TERM $RUNPID; wait $RUNPID; RUNPID=""; exit 9
    fi
  done
  wait $RUNPID; local rc=$?; RUNPID=""
  echo "$(ts) gen $2 rc=$rc, $(wc -l < $W/out/$2.jsonl)/64 rozmów, koszt [\$ in out wywołań]: $(cost)"
  [ $rc = 0 ] || { RC_NOTE=", run.py $2 rc=$rc"; exit 8; }
}
gen ogolny $TAG
gen gra "$TAG@gra"
VM=$(curl -sf $MINI_URL/api/ps | python3 -c 'import json,sys; m=json.load(sys.stdin)["models"]; print("%.1f GB" % (m[0]["size_vram"]/2**30))' 2>/dev/null)
echo "$(ts) VRAM Minitron (api/ps, num_ctx 8192): $VM; szczyt nvidia-smi ${PEAK} MiB (przed startem ${GPU0} MiB); koszt końcowy: $(cost)"
cost > $W/logs/cost.txt
kill -TERM -- -$PXPID 2>/dev/null; PXPID=""
stop_mini_server; SM=0
~/pp-venv/bin/python $W/mk_judge_input.py || { RC_NOTE=", mk_judge_input"; exit 10; }
echo "$(ts) Raróg A (CPU)"
cd /mnt/d/dev/rarog
flock /mnt/d/dev/rarog-data/.cpu-heavy.lock systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=1G \
  nice -n 19 env PP_WORK=work-minitron JR_OUT=$W/jr-out ~/straznik-venv/bin/python $J/rarog_judge.py --threads 4 \
  >> $W/logs/rarog_a.log 2>&1 || { RC_NOTE=", Raróg A"; exit 11; }
echo "$(ts) sędzia B1 (GPU)"
start_judge_server || { RC_NOTE=", instancja :11440"; exit 12; }
SJ=1
cd $J
PP_WORK=work-minitron JR_OUT=$W/jr-out ~/straznik-venv/bin/python $J/bielik_judge.py --variants B1 --all \
  >> $W/logs/b1_calls.log 2>&1 || { RC_NOTE=", B1"; exit 13; }
VJ=$(curl -sf $OLLAMA_URL/api/ps | python3 -c 'import json,sys; m=json.load(sys.stdin)["models"]; print("%.1f GB" % (m[0]["size_vram"]/2**30))' 2>/dev/null)
stop_judge_server; SJ=0
printf '{"bielik-minitron-7b-v3.0": "%s", "bielik-11b-v3.2": "%s (instancja sędziego)"}\n' "${VM:-?}" "${VJ:-?}" > $W/logs/vram.json
~/straznik-venv/bin/python $W/minitron_table.py > $W/logs/table.txt 2>&1 || { RC_NOTE=", tabela"; exit 14; }
date '+%F %T' > $W/MINITRON_END
echo "$(ts) koniec testu Minitrona"
