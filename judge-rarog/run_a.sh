#!/bin/bash
# Część A (CPU): sędzia Raróg na całej edycji 1.5 (najpierw podzbiór S16), potem fakty Raroga (S16, potem reszta).
# Start: setsid nohup bash run_a.sh > out/run_a.log 2>&1 &   Stop: kill -TERM -- -$(cat out/run_a.pgid)
J=/mnt/d/dev/pingpong-pl/judge-rarog
cut -d" " -f5 /proc/$$/stat > $J/out/run_a.pgid
source ~/straznik-venv/bin/activate
cd /mnt/d/dev/rarog
waitmem() { while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 3072 ]; do echo "$(date '+%T') MemAvailable < 3 GB, czekam"; sleep 60; done; }
waitmem
nice -n 10 python $J/rarog_judge.py --pids $J/s16.txt --threads 4
echo "$(date '+%F %T') rarog_judge rc=$?"
waitmem
nice -n 10 python $J/facts.py --pids $J/s16.txt --all
echo "$(date '+%F %T') facts rc=$?"
date '+%F %T' > $J/out/A_END
