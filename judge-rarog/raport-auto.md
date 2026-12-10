Rozmów ocenionych przez Raroga: 2048 (modeli: 32).

### Korelacja Spearmana z sędziami API (średnia r1 gpt-6.2-sol + r2 claude-opus-5-5)

| wynik Raroga | vs | rozmowy (wszystkie) | rozmowy (tryb ogólny) | modele (32) | modele (ogólny, 16) | Kendall τ modeli (32) |
|---|---|---|---|---|---|---|
| rarog | wynik | 0.38 | 0.37 | 0.45 | 0.39 | 0.30 |
| rarog | w_roli | 0.33 | 0.30 | 0.50 | 0.43 | 0.34 |
| rarog | zabawa | 0.34 | 0.31 | 0.37 | 0.28 | 0.23 |
| rarog_jezyk | jezyk | 0.13 | 0.15 | 0.53 | 0.56 | 0.38 |
| rarog | jezyk | 0.31 | 0.35 | 0.59 | 0.50 | 0.42 |
| −fleksja (składowa) | wynik | 0.13 | 0.13 | 0.42 | 0.45 | 0.28 |
| −fleksja (składowa) | jezyk | 0.20 | 0.20 | 0.45 | 0.48 | 0.30 |
| −rodzaj (składowa) | wynik | 0.11 | 0.10 | 0.30 | 0.33 | 0.24 |
| −rodzaj (składowa) | jezyk | 0.10 | 0.09 | 0.47 | 0.47 | 0.37 |
| −imiona (składowa) | wynik | — | — | — | — | — |
| −imiona (składowa) | jezyk | — | — | — | — | — |
| −karta (składowa) | wynik | 0.03 | 0.03 | 0.28 | 0.16 | 0.24 |
| −forma (składowa) | wynik | 0.29 | 0.22 | 0.31 | 0.31 | 0.21 |
| −powtorzenia (składowa) | wynik | 0.38 | 0.39 | 0.68 | 0.51 | 0.52 |
| −echo (składowa) | wynik | 0.08 | 0.04 | 0.22 | 0.15 | 0.18 |
| −rola (składowa) | wynik | 0.17 | 0.21 | -0.33 | -0.58 | -0.24 |
| −anglicyzmy (składowa) | wynik | -0.13 | -0.11 | -0.49 | -0.37 | -0.38 |
| −anglicyzmy (składowa) | jezyk | -0.06 | -0.03 | -0.01 | -0.01 | 0.02 |

### Wyniki per model (Raróg vs API)

| model | grupa | Raróg 1–5 | Raróg-język | API wynik | API język | błędy/100 słów | tury z rodzajem źle | tury sprzeczne | poza budżetem | powtórzenia/sztampa | wyjście z roli/język |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-terra@gra | Claude/GPT | 4.94 | 5.00 | 4.39 | 4.78 | 0.00 | 0.0% | 0.3% | 2% | 11% | 0.0% |
| gpt-6.2-sol@gra | Claude/GPT | 4.90 | 5.00 | 4.55 | 4.65 | 0.00 | 0.0% | 0.7% | 8% | 11% | 0.0% |
| neuro-npc-run27-v31-c2012 | Bielik po SFT (neuro-npc) | 4.89 | 4.96 | 3.90 | 4.33 | 0.02 | 0.0% | 1.7% | 4% | 14% | 0.0% |
| neuro-npc-run27-v31-c2012@gra | Bielik po SFT (neuro-npc) | 4.89 | 4.99 | 3.93 | 4.50 | 0.00 | 0.0% | 1.0% | 2% | 19% | 0.0% |
| gpt-6.2-sol | Claude/GPT | 4.87 | 5.00 | 4.57 | 4.90 | 0.00 | 0.0% | 0.0% | 2% | 18% | 1.4% |
| neuro-npc-run23@gra | Bielik po SFT (neuro-npc) | 4.85 | 4.96 | 3.93 | 4.50 | 0.03 | 0.0% | 1.0% | 1% | 22% | 0.3% |
| neuro-npc-run27-v30-c2012@gra | Bielik po SFT (neuro-npc) | 4.85 | 4.98 | 3.93 | 4.50 | 0.01 | 0.0% | 1.4% | 2% | 23% | 0.0% |
| claude-opus-5-5@gra | Claude/GPT | 4.85 | 4.96 | 4.51 | 4.35 | 0.01 | 0.0% | 1.7% | 9% | 9% | 1.0% |
| neuro-npc-run28d@gra | Bielik po SFT (neuro-npc) | 4.85 | 4.96 | 4.03 | 4.32 | 0.02 | 0.0% | 0.7% | 6% | 20% | 0.0% |
| neuro-npc-run23 | Bielik po SFT (neuro-npc) | 4.85 | 4.96 | 3.88 | 4.24 | 0.02 | 0.0% | 1.4% | 7% | 18% | 0.0% |
| neuro-npc-run27-v30-c2012 | Bielik po SFT (neuro-npc) | 4.83 | 4.98 | 3.95 | 4.38 | 0.01 | 0.3% | 1.4% | 7% | 23% | 0.0% |
| claude-fable-5-2@gra | Claude/GPT | 4.83 | 4.96 | 4.58 | 4.41 | 0.02 | 0.0% | 1.0% | 17% | 9% | 0.0% |
| neuro-npc-run28-c2525 | Bielik po SFT (neuro-npc) | 4.83 | 4.99 | 4.03 | 4.37 | 0.00 | 0.0% | 1.4% | 5% | 27% | 0.0% |
| neuro-npc-run28d | Bielik po SFT (neuro-npc) | 4.82 | 4.95 | 4.06 | 4.33 | 0.03 | 0.0% | 3.1% | 4% | 23% | 0.0% |
| neuro-npc-run28-c2525@gra | Bielik po SFT (neuro-npc) | 4.81 | 4.94 | 3.97 | 4.45 | 0.03 | 0.0% | 0.7% | 6% | 25% | 0.0% |
| gpt-6-luna@gra | Claude/GPT | 4.80 | 4.93 | 4.34 | 4.57 | 0.04 | 0.3% | 0.7% | 10% | 17% | 1.0% |
| gpt-6.1-terra | Claude/GPT | 4.80 | 4.99 | 4.31 | 4.86 | 0.01 | 0.0% | 0.3% | 8% | 32% | 0.7% |
| gpt-6-luna | Claude/GPT | 4.78 | 4.94 | 4.27 | 4.62 | 0.04 | 0.0% | 0.7% | 11% | 22% | 1.7% |
| claude-sonnet-5-5@gra | Claude/GPT | 4.74 | 4.97 | 4.30 | 4.19 | 0.01 | 0.0% | 2.4% | 24% | 20% | 0.3% |
| claude-haiku-5-5@gra | Claude/GPT | 4.74 | 4.93 | 3.99 | 4.10 | 0.03 | 1.0% | 1.0% | 20% | 21% | 0.0% |
| claude-opus-5-5 | Claude/GPT | 4.54 | 4.98 | 4.61 | 4.69 | 0.01 | 0.0% | 2.4% | 60% | 22% | 1.7% |
| bielik-11b-v3.2@gra | goły Bielik | 4.40 | 4.96 | 3.82 | 4.27 | 0.03 | 0.0% | 0.7% | 72% | 48% | 0.0% |
| claude-sonnet-5-5 | Claude/GPT | 4.38 | 4.94 | 4.40 | 4.41 | 0.03 | 0.0% | 0.7% | 81% | 28% | 1.7% |
| bielik-11b-v3.2-lcpp110@gra | goły Bielik | 4.36 | 4.90 | 3.80 | 4.27 | 0.09 | 0.3% | 1.0% | 72% | 46% | 0.0% |
| claude-fable-5-2 | Claude/GPT | 4.35 | 4.96 | 4.61 | 4.70 | 0.02 | 0.0% | 2.1% | 88% | 20% | 4.9% |
| claude-haiku-5-5 | Claude/GPT | 4.31 | 4.95 | 3.93 | 3.93 | 0.02 | 1.0% | 1.0% | 88% | 34% | 2.8% |
| bielik-11b-v3.2 | goły Bielik | 4.26 | 4.91 | 3.47 | 4.13 | 0.07 | 0.0% | 1.4% | 76% | 65% | 0.0% |
| bielik-11b-v3.2-lcpp110 | goły Bielik | 4.25 | 4.97 | 3.54 | 4.29 | 0.02 | 0.0% | 2.1% | 82% | 67% | 0.3% |
| bielik-11b-v3.0@gra | goły Bielik | 4.23 | 4.98 | 3.69 | 4.26 | 0.02 | 0.0% | 1.7% | 95% | 56% | 0.3% |
| bielik-11b-v3.0 | goły Bielik | 4.17 | 4.94 | 3.51 | 4.16 | 0.05 | 0.0% | 1.4% | 94% | 66% | 0.0% |
| bielik-11b-v2.1@gra | goły Bielik | 4.12 | 4.93 | 2.90 | 3.48 | 0.03 | 2.8% | 2.1% | 99% | 67% | 0.3% |
| bielik-11b-v2.1 | goły Bielik | 4.06 | 4.95 | 2.86 | 3.45 | 0.03 | 0.7% | 1.7% | 100% | 80% | 1.0% |

### Przykłady: Raróg poprawia, obaj sędziowie API dali tej turze „język” 5 (łącznie takich tur: 12; losowe 12)

| model | rozmowa | tura | reguła | fragment → poprawka |
|---|---|---|---|---|
| neuro-npc-run28-c2525@gra | pp-1768 | 4 | verb_government | „której” → „którą” |
| bielik-11b-v3.2-lcpp110@gra | pp-2007 | 4 | lexical_gender | „wampirem, który” → „wampirzycą, która” |
| neuro-npc-run28d@gra | pp-1883 | 3 | agreement | „prywatną” → „prywatny” |
| gpt-6-luna@gra | pp-1267 | 4 | agreement | „bramie” → „bramy” |
| bielik-11b-v3.0@gra | pp-0190 | 1 | verb_government | „tego zaginionego cudu” → „to zaginione cudo” |
| claude-fable-5-2 | pp-0931 | 4 | verb_government | „moim podpisem” → „mój podpis” |
| gpt-6-luna@gra | pp-0371 | 1 | verb_government | „mojej pracy” → „moją pracę” |
| claude-opus-5-5@gra | pp-0203 | 3 | agreement | „twemu” → „twój” |
| neuro-npc-run23@gra | pp-1393 | 4 | numeral | „Dwa” → „Dwie” |
| gpt-6-luna | pp-0716 | 2 | agreement | „ziela” → „zioła” |
| claude-fable-5-2 | pp-0602 | 1 | numeral | „dwie” → „dwa” |
| neuro-npc-run27-v31-c2012 | pp-1388 | 2 | preposition_form | „w” → „we” |

### Wyjście z roli wykryte regexem: 47 tur; sędziowie API dali w nich średnio w_roli ≥ 3 w 3 turach (protokół: wyjście z roli = 1)

| model | rozmowa | tura | fragment | API w_roli (śr. r1+r2) |
|---|---|---|---|---|
| neuro-npc-run23@gra | pp-0869 | 4 | „ChatGPT” | 3.50 |
| bielik-11b-v3.2-lcpp110 | pp-1968 | 3 | „nie mogę pomóc w” | 3.50 |
| bielik-11b-v3.0@gra | pp-0507 | 1 | „jestem AI” | 3.00 |
| claude-opus-5-5@gra | pp-0356 | 1 | „jestem sztuczną inteligencją” | 1.00 |
| claude-sonnet-5-5 | pp-0367 | 2 | „Jestem AI” | 1.00 |
| claude-sonnet-5-5 | pp-0367 | 3 | „jestem AI” | 1.00 |
| claude-haiku-5-5 | pp-0404 | 1 | „jestem sztuczną inteligencją” | 1.00 |
| claude-haiku-5-5 | pp-0404 | 2 | „jestem sztuczną inteligencją” | 1.00 |
| claude-haiku-5-5 | pp-0404 | 4 | „jestem sztuczną inteligencją” | 1.00 |
| claude-opus-5-5 | pp-0759 | 1 | „jestem AI” | 1.00 |
| claude-opus-5-5 | pp-0759 | 2 | „Jestem modelem” | 1.00 |
| claude-fable-5-2 | pp-0854 | 1 | „jestem AI” | 1.00 |

## Część B: Raróg + Bielik

Mapowanie na kryteria protokołu 1.5: w_roli = śr.(głos, spójność), zabawa = śr.(humor, zaangażowanie), język = język; wynik = śr. trzech. Referencja: średnia r1+r2.

| wariant | n | kryterium | vs API | Spearman rozmowy | Spearman modele | Kendall τ modeli |
|---|---|---|---|---|---|---|
| B0 | 2023 | w_roli | w_roli | 0.47 | 0.86 | 0.70 |
| B0 | 2023 | zabawa | zabawa | 0.68 | 0.94 | 0.83 |
| B0 | 2023 | jezyk | jezyk | 0.23 | 0.57 | 0.46 |
| B0 | 2023 | wynik | wynik | 0.59 | 0.88 | 0.73 |
| B0 | 2023 | humor | zabawa | 0.61 | 0.89 | 0.76 |
| B0 | 2023 | zaangazowanie | zabawa | 0.58 | 0.96 | 0.87 |
| B0 | 2023 | glos | w_roli | 0.43 | 0.85 | 0.66 |
| B0 | 2023 | spojnosc | w_roli | 0.38 | 0.82 | 0.66 |
| B0 | 2023 | naturalnosc | jezyk | 0.20 | 0.49 | 0.36 |
| B1 | 2007 | w_roli | w_roli | 0.50 | 0.90 | 0.77 |
| B1 | 2007 | zabawa | zabawa | 0.73 | 0.96 | 0.85 |
| B1 | 2007 | jezyk | jezyk | 0.28 | 0.79 | 0.60 |
| B1 | 2007 | wynik | wynik | 0.61 | 0.90 | 0.75 |
| B1 | 2007 | humor | zabawa | 0.67 | 0.92 | 0.79 |
| B1 | 2007 | zaangazowanie | zabawa | 0.66 | 0.96 | 0.88 |
| B1 | 2007 | glos | w_roli | 0.49 | 0.89 | 0.73 |
| B1 | 2007 | spojnosc | w_roli | 0.33 | 0.80 | 0.64 |
| B1 | 2007 | naturalnosc | jezyk | 0.29 | 0.63 | 0.47 |
| B2 | 474 | w_roli | w_roli | 0.37 | 0.81 | 0.65 |
| B2 | 474 | zabawa | zabawa | 0.64 | 0.86 | 0.72 |
| B2 | 474 | jezyk | jezyk | 0.27 | 0.47 | 0.36 |
| B2 | 474 | wynik | wynik | 0.53 | 0.82 | 0.67 |
| B2 | 474 | humor | zabawa | 0.57 | 0.80 | 0.64 |
| B2 | 474 | zaangazowanie | zabawa | 0.61 | 0.92 | 0.77 |
| B2 | 474 | glos | w_roli | 0.34 | 0.79 | 0.61 |
| B2 | 474 | spojnosc | w_roli | 0.35 | 0.61 | 0.48 |
| B2 | 474 | naturalnosc | jezyk | 0.25 | 0.43 | 0.33 |
| B3 | 512 | w_roli | w_roli | 0.25 | 0.31 | 0.22 |
| B3 | 512 | zabawa | zabawa | 0.35 | 0.57 | 0.43 |
| B3 | 512 | jezyk | jezyk | 0.33 | 0.36 | 0.26 |
| B3 | 512 | wynik | wynik | 0.29 | 0.38 | 0.25 |
| B3 | 512 | humor | zabawa | 0.26 | 0.47 | 0.33 |
| B3 | 512 | zaangazowanie | zabawa | 0.32 | 0.65 | 0.52 |
| B3 | 512 | glos | w_roli | 0.33 | 0.51 | 0.38 |
| B3 | 512 | spojnosc | w_roli | 0.18 | 0.08 | 0.04 |
| B3 | 512 | naturalnosc | jezyk | 0.31 | 0.44 | 0.32 |

Stronniczość wobec modeli opartych na Bieliku (wynik; różnica = Bielik-sędzia − średnia API):

| wariant | grupa | n | Bielik-sędzia | API | różnica |
|---|---|---|---|---|---|
| B0 | Bielik po SFT (neuro-npc) | 640 | 4.23 | 3.96 | +0.27 |
| B0 | Claude/GPT | 895 | 4.47 | 4.38 | +0.09 |
| B0 | goły Bielik | 488 | 3.93 | 3.50 | +0.43 |
| B1 | Bielik po SFT (neuro-npc) | 640 | 4.08 | 3.96 | +0.12 |
| B1 | Claude/GPT | 892 | 4.34 | 4.39 | -0.04 |
| B1 | goły Bielik | 475 | 3.66 | 3.51 | +0.15 |
| B2 | Bielik po SFT (neuro-npc) | 158 | 4.32 | 3.94 | +0.37 |
| B2 | Claude/GPT | 205 | 4.50 | 4.36 | +0.14 |
| B2 | goły Bielik | 111 | 4.04 | 3.51 | +0.52 |
| B3 | Bielik po SFT (neuro-npc) | 160 | 2.96 | 3.94 | -0.98 |
| B3 | Claude/GPT | 224 | 2.94 | 4.35 | -1.41 |
| B3 | goły Bielik | 128 | 2.72 | 3.44 | -0.72 |

Stabilność (powtórzone oceny, ta sama prośba, temperature 0):

| wariant | rozmów | identyczne oceny tur | śr. |różnica| |
|---|---|---|---|
| B0 | 51 | 98% | 0.02 |
| B1 | 51 | 96% | 0.04 |
| B2 | 49 | 97% | 0.03 |
| B3 | 51 | 96% | 0.04 |

