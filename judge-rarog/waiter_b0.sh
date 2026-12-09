#!/bin/bash
# Pełna edycja B0 (sam Bielik) — zgoda użytkownika 9.12: koniec kolejki, NIE wcześniej niż 9.12 18:00.
J=/mnt/d/dev/pingpong-pl/judge-rarog; R=/mnt/d/neuro-train/run37; BUSY=/mnt/d/neuro-train/RAM-BUSY.txt
cut -d" " -f5 /proc/$$/stat > $J/out/waiter_b0.pgid
alive() { local g; g=$(cat $1 2>/dev/null) || return 1; [ -n "$g" ] && ps -eo pgid= | grep -qw "$g"; }
while true; do
  first=$(head -n1 $BUSY | tr -d '\r')
  now=$(date +%s); t18=$(date -d '2026-12-09 18:00' +%s)
  if [ $now -ge $t18 ] && [ -e $R/CONT_END ] && ! alive $R/cont37.pgid && [ "${first#free}" != "$first" ]; then break; fi
  sleep 300
done
echo "$(date '+%F %T') start B0"
exec bash $J/run_b0.sh
