#!/bin/bash
# Waiter kroku 4 kolejki GPU (Minitron w PingPong): start, gdy istnieje D:\neuro-train\KOLEJKA\K3_END ORAZ linia 1
# RAM-BUSY.txt zaczyna się od "free". Zatrzymanie: kill -TERM -- -$(cat /mnt/d/dev/pingpong-pl/work-minitron/logs/waiter.pgid)
W=/mnt/d/dev/pingpong-pl/work-minitron; K=/mnt/d/neuro-train/KOLEJKA; BUSY=/mnt/d/neuro-train/RAM-BUSY.txt
mkdir -p $W/logs $K
cut -d" " -f5 /proc/$$/stat > $W/logs/waiter.pgid
echo "$(date '+%F %T') waiter start (czekam na K3_END + free)"
while true; do
  first=$(head -n1 $BUSY | tr -d '\r')
  if [ -e $K/K3_END ] && [ "${first#free}" != "$first" ]; then break; fi
  sleep 300
done
echo "$(date '+%F %T') start run_minitron.sh"
exec bash $W/run_minitron.sh
