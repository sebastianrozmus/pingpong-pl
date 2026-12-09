#!/bin/bash
# Bramka etapu 2 sędziego B (decyzja użytkownika 8.12): pełna edycja tylko, gdy najlepszy wariant Raróg+Bielik
# jest wyraźnie lepszy od samego Raroga (część A): średnia Spearmana per rozmowa (w_roli, zabawa, jezyk, wynik)
# best_B >= A + 0.05. Inaczej: zapisuje out/B_END (rc=skip) i kończy etap 2 (zabija tylko bielik_judge.py --all).
J=/mnt/d/dev/pingpong-pl/judge-rarog; O=$J/out; MARGIN=0.05
ts() { date '+%F %T'; }
echo "$(ts) bramka start" >> $O/gate_b.log
while [ ! -s $O/best_variant.txt ]; do
  [ -e $O/B_END ] && { echo "$(ts) B_END już jest — koniec bramki" >> $O/gate_b.log; exit 0; }
  sleep 120
done
sleep 30
R=$(python3 - <<PY
import json
a=json.load(open("$O/analysis.json"))
K=('w_roli','zabawa','jezyk','wynik')
sc={n:sum(v[k][0] for k in K)/4 for n,v in a['bielik'].items() if n in ('B0','B1','B2','B3')}
best=max(sc,key=sc.get)
ra={c['ref']:c['vals'][0] for c in a['corr'] if c['rarog']=='rarog'}
A=sum(ra[k] for k in K)/4
print(best, round(sc[best],4), round(A,4), 'TAK' if sc[best]>=A+$MARGIN else 'NIE', ' '.join(f'{n}={s:.3f}' for n,s in sorted(sc.items())))
PY
)
echo "$(ts) wynik etapu 1: $R" >> $O/gate_b.log
set -- $R
if [ "$4" = "TAK" ]; then echo "$(ts) etap 2 dozwolony (best $1=$2 vs Raróg A=$3)" >> $O/gate_b.log; exit 0; fi
printf 'rc=skip %s (etap 2 pominięty: best %s=%s < Raróg A %s + %s)\n' "$(ts)" "$1" "$2" "$3" "$MARGIN" > $O/B_END
for i in $(seq 60); do
  P=$(ps -eo pid,cmd | grep "[b]ielik_judge.py --variants .* --all" | awk '{print $1}')
  [ -n "$P" ] && { kill -TERM $P; echo "$(ts) etap 2 przerwany (pid $P)" >> $O/gate_b.log; exit 0; }
  sleep 10
done
echo "$(ts) nie znaleziono procesu etapu 2" >> $O/gate_b.log
