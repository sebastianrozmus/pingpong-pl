#!/bin/bash
# Czeka (sleep 300) na: koniec treningu NLI (/mnt/d/dev/vitkac-opisy/nli/TRAIN_END, kolejka R36 → Stanza → NLI),
# koniec części A (out/A_END), koniec kolejki neuro-npc run37 (/mnt/d/neuro-train/run37/ALL_END; dopisane 6.12 na prośbę
# użytkownika: Bielik dopiero po run37 (1),(2),(3)), koniec Stanzy phase3 (/mnt/d/dev/rarog-stanza-ft/PHASE3_END), koniec NLI v4
# (/mnt/d/dev/vitkac-opisy/nli/TRAIN_V4_END, dopisane 6.12) i linię 1 RAM-BUSY zaczynającą się od "free"; potem run_b.sh.
# Pętla czekania w podpowłoce z oom_score_adj=1000 (pierwsza do ubicia przy braku RAM); run_b.sh już bez tego.
# Start: setsid nohup bash waiter_b.sh > out/waiter_b.log 2>&1 &   Stop: kill -TERM -- -$(cat out/waiter_b.pgid)
J=/mnt/d/dev/pingpong-pl/judge-rarog
BUSY=/mnt/d/neuro-train/RAM-BUSY.txt
TRAIN_END=/mnt/d/dev/vitkac-opisy/nli/TRAIN_END
RUN37_END=/mnt/d/neuro-train/run37/ALL_END
PHASE3_END=/mnt/d/dev/rarog-stanza-ft/PHASE3_END   # dopisane 6.12: poprawiony trening Stanzy (phase3) między run37 a Bielikiem
TRAIN_V4_END=/mnt/d/dev/vitkac-opisy/nli/TRAIN_V4_END   # dopisane 6.12: douczanie NLI v4 (vitkac) między Stanzą phase3 a Bielikiem
cut -d" " -f5 /proc/$$/stat > $J/out/waiter_b.pgid
echo "$(date '+%F %T') waiter start"
(
  echo 1000 > /proc/$BASHPID/oom_score_adj
  while true; do
    first=$(head -n 1 "$BUSY" | tr -d '\r')
    if [ -e "$TRAIN_END" ] && [ -e $J/out/A_END ] && [ -e "$RUN37_END" ] && [ -e "$PHASE3_END" ] && [ -e /mnt/d/dev/vitkac-opisy/nli/TRAIN_V4_END ] && [ "${first#free}" != "$first" ]; then break; fi
    sleep 300
  done
) || exit 1
echo "$(date '+%F %T') warunki spełnione: $(head -n 1 $BUSY)"
bash $J/run_b.sh > $J/out/run_b.log 2>&1
echo "$(date '+%F %T') run_b rc=$?"
