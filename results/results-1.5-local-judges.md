# PingPong-PL edycja 1.5: sędziowie lokalni obok sędziów API

Plik generuje `judge-rarog/local_table.py` (z `judge-rarog/out/`). **Lokalni sędziowie nie wchodzą do rankingu głównego**: ranking główny to średnia sędziów API (r1 gpt-6.2-sol, r2 claude-opus-5-5) liczona przez `score.py` (`results/results-1.5.md`). Kolumny lokalne są pomocnicze. Kolejność wierszy i miejsce API jak w rankingu głównym; „m.” = miejsce modelu u danego sędziego w tej tabeli.

## Metoda

- **Raróg (CPU)**: sam Raróg (część A), bez LLM, wszystkie 2048 rozmów. Wynik 1–5 ze składowych: fleksja, rodzaj mówiącego, formy imion, sprzeczność z kartą (NLI), budżet długości, powtórzenia i sztampa, echo rozmówcy, wyjście z roli, anglicyzmy.
- **Raróg+Bielik (B1)**: Bielik-11B-v3.2-Instruct Q5_K_M ocenia rozmowę, dostając w prompcie także raport Raroga. Ważnych ocen 2007 z 2048; reszta to głównie rozmowy za długie na kontekst. Wynik = średnia z w_roli (głos, spójność), zabawa (humor, zaangażowanie) i jezyk, po turach (pierwsze powtórzenie oceny).
- **Sam Bielik (B0)**: ten sam Bielik bez raportu Raroga, **wszystkie rozmowy** (ważnych ocen 2023 z 2048; nieważne to błędy HTTP 400 przy rozmowach za długich na kontekst; wszystkie są nieważne także w B1). Porównanie B0 z B1 liczone na wspólnym zbiorze 2007 rozmów z ważną oceną obu wariantów. Osobno zostaje dawna tabela na podzbiorze S16 (512 rozmów).
- Z plików ocen brany jest ostatni ważny wiersz dla pary (pid, powtórzenie); w tabelach tylko pierwsze powtórzenie (rep 0). Dodatkowe wiersze rep 1 (51 rozmów z S16) to celowe powtórki do pomiaru stabilności, a nie duplikaty.

**Stronniczość.** Modele neuro-npc są uczone na danych czyszczonych Rarogiem, więc Raróg jako sędzia mierzy częściowo to, na czym je uczono (fleksja, rodzaj, sztampa). Wariant B1 dostaje raport Raroga, więc dziedziczy część tego efektu. Przewagę neuro-npc u sędziów lokalnych trzeba czytać z tym zastrzeżeniem.

## Tryb ogólny

| model | grupa | API wynik | m. API | **Raróg+Bielik (B1)** | m. B1 | n B1 | sam Bielik (B0) | m. B0 | n B0 | Raróg (CPU) | m. Raróg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | Claude/GPT | 4.61 | 1 | **4.52** | 1 | 64/64 | 4.64 | 1 | 64/64 | 4.54 | 9 |
| claude-fable-5-2 | Claude/GPT | 4.61 | 2 | **4.48** | 2 | 64/64 | 4.58 | 2 | 64/64 | 4.35 | 11 |
| gpt-6.2-sol | Claude/GPT | 4.57 | 3 | **4.39** | 3 | 64/64 | 4.49 | 3 | 64/64 | 4.87 | 2 |
| claude-sonnet-5-5 | Claude/GPT | 4.40 | 4 | **4.36** | 4 | 64/64 | 4.47 | 4 | 64/64 | 4.38 | 10 |
| gpt-6.1-terra | Claude/GPT | 4.31 | 5 | **4.08** | 12 | 64/64 | 4.20 | 12 | 64/64 | 4.80 | 7 |
| gpt-6-luna | Claude/GPT | 4.27 | 6 | **4.23** | 5 | 64/64 | 4.37 | 7 | 64/64 | 4.78 | 8 |
| neuro-npc-run28d | Bielik po SFT (neuro-npc) | 4.06 | 7 | **4.18** | 8 | 64/64 | 4.40 | 6 | 64/64 | 4.82 | 6 |
| neuro-npc-run28-c2525 | Bielik po SFT (neuro-npc) | 4.03 | 8 | **4.18** | 7 | 64/64 | 4.32 | 8 | 64/64 | 4.83 | 5 |
| neuro-npc-run27-v30-c2012 | Bielik po SFT (neuro-npc) | 3.95 | 9 | **4.14** | 11 | 64/64 | 4.29 | 9 | 64/64 | 4.83 | 4 |
| claude-haiku-5-5 | Claude/GPT | 3.93 | 10 | **4.22** | 6 | 60/64 | 4.43 | 5 | 63/64 | 4.31 | 12 |
| neuro-npc-run27-v31-c2012 | Bielik po SFT (neuro-npc) | 3.90 | 11 | **4.16** | 9 | 64/64 | 4.26 | 11 | 64/64 | 4.89 | 1 |
| neuro-npc-run23 | Bielik po SFT (neuro-npc) | 3.88 | 12 | **4.14** | 10 | 64/64 | 4.28 | 10 | 64/64 | 4.85 | 3 |
| bielik-11b-v3.2-lcpp110 | goły Bielik | 3.54 | 13 | **3.76** | 13 | 58/64 | 3.97 | 14 | 62/64 | 4.25 | 14 |
| bielik-11b-v3.0 | goły Bielik | 3.51 | 14 | **3.73** | 14 | 62/64 | 4.03 | 13 | 64/64 | 4.17 | 15 |
| bielik-11b-v3.2 | goły Bielik | 3.47 | 15 | **3.64** | 15 | 62/64 | 3.87 | 15 | 64/64 | 4.26 | 13 |
| bielik-11b-v2.1 | goły Bielik | 2.86 | 16 | **3.30** | 16 | 50/64 | 3.65 | 16 | 52/64 | 4.06 | 16 |

Szczegóły B1 (tryb ogólny): kryteria API i B1 (1–5).

| model | API w_roli | B1 w_roli | API zabawa | B1 zabawa | API jezyk | B1 jezyk |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 4.55 | 4.75 | 4.59 | 3.90 | 4.69 | 4.91 |
| claude-fable-5-2 | 4.57 | 4.77 | 4.55 | 3.82 | 4.70 | 4.84 |
| gpt-6.2-sol | 4.58 | 4.74 | 4.22 | 3.50 | 4.90 | 4.92 |
| claude-sonnet-5-5 | 4.44 | 4.64 | 4.35 | 3.64 | 4.41 | 4.78 |
| gpt-6.1-terra | 4.38 | 4.42 | 3.69 | 2.93 | 4.86 | 4.90 |
| gpt-6-luna | 4.32 | 4.59 | 3.87 | 3.31 | 4.62 | 4.79 |
| neuro-npc-run28d | 4.06 | 4.49 | 3.79 | 3.29 | 4.33 | 4.76 |
| neuro-npc-run28-c2525 | 4.06 | 4.51 | 3.67 | 3.14 | 4.37 | 4.89 |
| neuro-npc-run27-v30-c2012 | 3.89 | 4.44 | 3.58 | 3.17 | 4.38 | 4.79 |
| claude-haiku-5-5 | 4.05 | 4.57 | 3.82 | 3.35 | 3.93 | 4.72 |
| neuro-npc-run27-v31-c2012 | 3.95 | 4.47 | 3.42 | 3.08 | 4.33 | 4.91 |
| neuro-npc-run23 | 3.88 | 4.44 | 3.51 | 3.17 | 4.24 | 4.81 |
| bielik-11b-v3.2-lcpp110 | 3.56 | 4.19 | 2.79 | 2.44 | 4.29 | 4.64 |
| bielik-11b-v3.0 | 3.53 | 4.01 | 2.84 | 2.63 | 4.16 | 4.55 |
| bielik-11b-v3.2 | 3.59 | 4.10 | 2.71 | 2.25 | 4.13 | 4.56 |
| bielik-11b-v2.1 | 2.83 | 3.69 | 2.30 | 2.10 | 3.45 | 4.12 |

## Tryb @gra

| model | grupa | API wynik | m. API | **Raróg+Bielik (B1)** | m. B1 | n B1 | sam Bielik (B0) | m. B0 | n B0 | Raróg (CPU) | m. Raróg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2@gra | Claude/GPT | 4.58 | 1 | **4.57** | 2 | 64/64 | 4.64 | 2 | 64/64 | 4.83 | 8 |
| gpt-6.2-sol@gra | Claude/GPT | 4.55 | 2 | **4.42** | 4 | 64/64 | 4.51 | 4 | 64/64 | 4.90 | 2 |
| claude-opus-5-5@gra | Claude/GPT | 4.51 | 3 | **4.61** | 1 | 64/64 | 4.72 | 1 | 64/64 | 4.85 | 6 |
| gpt-6.1-terra@gra | Claude/GPT | 4.39 | 4 | **4.09** | 7 | 64/64 | 4.20 | 9 | 64/64 | 4.94 | 1 |
| gpt-6-luna@gra | Claude/GPT | 4.34 | 5 | **4.26** | 5 | 64/64 | 4.40 | 5 | 64/64 | 4.80 | 10 |
| claude-sonnet-5-5@gra | Claude/GPT | 4.30 | 6 | **4.46** | 3 | 64/64 | 4.64 | 3 | 64/64 | 4.74 | 11 |
| neuro-npc-run28d@gra | Bielik po SFT (neuro-npc) | 4.03 | 7 | **4.07** | 8 | 64/64 | 4.25 | 7 | 64/64 | 4.85 | 7 |
| claude-haiku-5-5@gra | Claude/GPT | 3.99 | 8 | **4.12** | 6 | 64/64 | 4.31 | 6 | 64/64 | 4.74 | 12 |
| neuro-npc-run28-c2525@gra | Bielik po SFT (neuro-npc) | 3.97 | 9 | **4.05** | 9 | 64/64 | 4.21 | 8 | 64/64 | 4.81 | 9 |
| neuro-npc-run27-v31-c2012@gra | Bielik po SFT (neuro-npc) | 3.93 | 10 | **3.93** | 12 | 64/64 | 4.05 | 14 | 64/64 | 4.89 | 3 |
| neuro-npc-run27-v30-c2012@gra | Bielik po SFT (neuro-npc) | 3.93 | 11 | **3.96** | 11 | 64/64 | 4.09 | 11 | 64/64 | 4.85 | 5 |
| neuro-npc-run23@gra | Bielik po SFT (neuro-npc) | 3.93 | 12 | **4.02** | 10 | 64/64 | 4.16 | 10 | 64/64 | 4.85 | 4 |
| bielik-11b-v3.2@gra | goły Bielik | 3.82 | 13 | **3.79** | 13 | 64/64 | 4.05 | 15 | 64/64 | 4.40 | 13 |
| bielik-11b-v3.2-lcpp110@gra | goły Bielik | 3.80 | 14 | **3.75** | 15 | 64/64 | 4.05 | 13 | 64/64 | 4.36 | 14 |
| bielik-11b-v3.0@gra | goły Bielik | 3.69 | 15 | **3.78** | 14 | 64/64 | 4.08 | 12 | 64/64 | 4.23 | 15 |
| bielik-11b-v2.1@gra | goły Bielik | 2.90 | 16 | **3.41** | 16 | 51/64 | 3.67 | 16 | 54/64 | 4.12 | 16 |

Szczegóły B1 (tryb @gra): kryteria API i B1 (1–5).

| model | API w_roli | B1 w_roli | API zabawa | B1 zabawa | API jezyk | B1 jezyk |
|---|---|---|---|---|---|---|
| claude-fable-5-2@gra | 4.80 | 4.87 | 4.53 | 3.97 | 4.41 | 4.88 |
| gpt-6.2-sol@gra | 4.68 | 4.76 | 4.31 | 3.55 | 4.65 | 4.94 |
| claude-opus-5-5@gra | 4.62 | 4.87 | 4.57 | 4.10 | 4.35 | 4.86 |
| gpt-6.1-terra@gra | 4.49 | 4.37 | 3.90 | 2.95 | 4.78 | 4.95 |
| gpt-6-luna@gra | 4.43 | 4.61 | 4.04 | 3.38 | 4.57 | 4.78 |
| claude-sonnet-5-5@gra | 4.43 | 4.72 | 4.28 | 3.82 | 4.19 | 4.84 |
| neuro-npc-run28d@gra | 4.07 | 4.41 | 3.69 | 3.03 | 4.32 | 4.78 |
| claude-haiku-5-5@gra | 4.08 | 4.38 | 3.78 | 3.28 | 4.10 | 4.72 |
| neuro-npc-run28-c2525@gra | 4.02 | 4.33 | 3.45 | 2.95 | 4.45 | 4.88 |
| neuro-npc-run27-v31-c2012@gra | 3.96 | 4.14 | 3.34 | 2.77 | 4.50 | 4.89 |
| neuro-npc-run27-v30-c2012@gra | 3.93 | 4.17 | 3.36 | 2.85 | 4.50 | 4.86 |
| neuro-npc-run23@gra | 3.94 | 4.27 | 3.35 | 2.89 | 4.50 | 4.90 |
| bielik-11b-v3.2@gra | 3.84 | 4.04 | 3.35 | 2.60 | 4.27 | 4.74 |
| bielik-11b-v3.2-lcpp110@gra | 3.87 | 4.12 | 3.27 | 2.62 | 4.27 | 4.53 |
| bielik-11b-v3.0@gra | 3.70 | 4.01 | 3.11 | 2.66 | 4.26 | 4.67 |
| bielik-11b-v2.1@gra | 2.68 | 3.68 | 2.53 | 2.33 | 3.48 | 4.24 |

## Zgodność z sędziami API (Spearman)

Oba tryby razem (ogólny i @gra, 32 przebiegi modeli). Per model = korelacja średnich modeli.

| sędzia lokalny | vs API | rozmowy (n) | ρ per rozmowa | modele (n) | ρ per model | τ Kendalla per model |
|---|---|---|---|---|---|---|
| Raróg+Bielik (B1) wynik | wynik | 2007 | 0.61 | 32 | 0.90 | 0.75 |
| Raróg (CPU) | wynik | 2048 | 0.38 | 32 | 0.45 | 0.30 |
| B1 w_roli | w_roli | 2007 | 0.50 | 32 | 0.90 | 0.77 |
| B1 zabawa | zabawa | 2007 | 0.73 | 32 | 0.96 | 0.85 |
| B1 jezyk | jezyk | 2007 | 0.28 | 32 | 0.79 | 0.60 |

## Sam Bielik (B0) vs Raróg+Bielik (B1): pełny zbiór

Wszyscy trzej sędziowie lokalni na tym samym zbiorze **2007 rozmów** (ważna ocena B0 i B1), oba tryby razem, każde kryterium lokalne zestawione z tym samym kryterium sędziów API (Raróg ma jeden wynik, więc przy każdym kryterium ten sam).

| sędzia lokalny | vs API | rozmowy (n) | ρ per rozmowa | modele (n) | ρ per model | τ Kendalla per model |
|---|---|---|---|---|---|---|
| sam Bielik (B0) w_roli | w_roli | 2007 | 0.47 | 32 | 0.86 | 0.70 |
| Raróg+Bielik (B1) w_roli | w_roli | 2007 | 0.50 | 32 | 0.90 | 0.77 |
| Raróg (CPU) | w_roli | 2007 | 0.29 | 32 | 0.48 | 0.33 |
| sam Bielik (B0) zabawa | zabawa | 2007 | 0.68 | 32 | 0.94 | 0.83 |
| Raróg+Bielik (B1) zabawa | zabawa | 2007 | 0.73 | 32 | 0.96 | 0.85 |
| Raróg (CPU) | zabawa | 2007 | 0.31 | 32 | 0.37 | 0.23 |
| sam Bielik (B0) jezyk | jezyk | 2007 | 0.22 | 32 | 0.57 | 0.45 |
| Raróg+Bielik (B1) jezyk | jezyk | 2007 | 0.28 | 32 | 0.79 | 0.60 |
| Raróg (CPU) | jezyk | 2007 | 0.28 | 32 | 0.59 | 0.42 |
| sam Bielik (B0) wynik | wynik | 2007 | 0.58 | 32 | 0.88 | 0.72 |
| Raróg+Bielik (B1) wynik | wynik | 2007 | 0.61 | 32 | 0.90 | 0.75 |
| Raróg (CPU) | wynik | 2007 | 0.35 | 32 | 0.44 | 0.29 |

Sparowany bootstrap różnicy ρ(B1) − ρ(B0): losowanie rozmów (pid) ze zwracaniem, 2000 powtórzeń, ziarno 15; per model = korelacja średnich modeli liczonych z wylosowanej próby. 95% CI percentylowe; p = dwustronne z rozkładu bootstrapowego.

| kryterium | poziom | ρ B0 | ρ B1 | ρ(B1) − ρ(B0) | 95% CI | p | istotne |
|---|---|---|---|---|---|---|---|
| w_roli | rozmowa | 0.47 | 0.50 | +0.036 | [+0.009, +0.062] | 0.007 | tak |
| w_roli | model | 0.86 | 0.90 | +0.034 | [-0.012, +0.066] | 0.166 | nie |
| zabawa | rozmowa | 0.68 | 0.73 | +0.055 | [+0.039, +0.072] | <0.001 | tak |
| zabawa | model | 0.94 | 0.96 | +0.015 | [-0.002, +0.043] | 0.093 | nie |
| jezyk | rozmowa | 0.22 | 0.28 | +0.054 | [+0.011, +0.097] | 0.013 | tak |
| jezyk | model | 0.57 | 0.79 | +0.217 | [+0.043, +0.322] | 0.009 | tak |
| wynik | rozmowa | 0.58 | 0.61 | +0.030 | [+0.009, +0.051] | 0.005 | tak |
| wynik | model | 0.88 | 0.90 | +0.016 | [-0.008, +0.057] | 0.143 | nie |

## Sam Bielik (B0): podzbiór S16 (512 rozmów)

Wszystkie kolumny liczone **tylko na S16** (te same rozmowy), więc liczby różnią się od pełnych tabel wyżej.

| model | tryb | n S16 | API (S16) | Raróg+Bielik B1 (S16) | sam Bielik B0 (S16) | Raróg CPU (S16) |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | ogolny | 16 | 4.71 | 4.51 | 4.61 | 4.44 |
| claude-opus-5-5 | ogolny | 16 | 4.63 | 4.52 | 4.66 | 4.54 |
| gpt-6.2-sol | ogolny | 16 | 4.49 | 4.30 | 4.47 | 4.81 |
| claude-sonnet-5-5 | ogolny | 16 | 4.29 | 4.30 | 4.42 | 4.37 |
| gpt-6-luna | ogolny | 16 | 4.19 | 4.26 | 4.31 | 4.84 |
| gpt-6.1-terra | ogolny | 16 | 4.18 | 3.95 | 4.15 | 4.74 |
| neuro-npc-run28d | ogolny | 16 | 4.08 | 4.08 | 4.31 | 4.77 |
| neuro-npc-run27-v30-c2012 | ogolny | 16 | 4.01 | 4.12 | 4.24 | 4.79 |
| neuro-npc-run28-c2525 | ogolny | 16 | 3.97 | 4.22 | 4.30 | 4.85 |
| neuro-npc-run27-v31-c2012 | ogolny | 16 | 3.85 | 4.13 | 4.27 | 4.86 |
| neuro-npc-run23 | ogolny | 16 | 3.84 | 3.98 | 4.17 | 4.81 |
| claude-haiku-5-5 | ogolny | 16 | 3.80 | 4.11 | 4.39 | 4.23 |
| bielik-11b-v3.0 | ogolny | 16 | 3.63 | 3.68 | 4.01 | 4.15 |
| bielik-11b-v3.2 | ogolny | 16 | 3.57 | 3.61 | 3.85 | 4.30 |
| bielik-11b-v3.2-lcpp110 | ogolny | 16 | 3.41 | 3.65 | 3.88 | 4.27 |
| bielik-11b-v2.1 | ogolny | 16 | 2.91 | 3.33 | 3.69 | 4.07 |
| gpt-6.2-sol@gra | gra | 16 | 4.59 | 4.45 | 4.50 | 4.88 |
| claude-fable-5-2@gra | gra | 16 | 4.56 | 4.56 | 4.57 | 4.80 |
| claude-opus-5-5@gra | gra | 16 | 4.46 | 4.55 | 4.69 | 4.82 |
| gpt-6.1-terra@gra | gra | 16 | 4.43 | 4.05 | 4.18 | 4.95 |
| claude-sonnet-5-5@gra | gra | 16 | 4.32 | 4.43 | 4.61 | 4.71 |
| gpt-6-luna@gra | gra | 16 | 4.31 | 4.18 | 4.35 | 4.77 |
| neuro-npc-run28d@gra | gra | 16 | 3.99 | 4.11 | 4.27 | 4.85 |
| neuro-npc-run27-v30-c2012@gra | gra | 16 | 3.96 | 3.92 | 4.07 | 4.84 |
| neuro-npc-run28-c2525@gra | gra | 16 | 3.96 | 4.01 | 4.08 | 4.83 |
| claude-haiku-5-5@gra | gra | 16 | 3.89 | 3.99 | 4.20 | 4.63 |
| neuro-npc-run23@gra | gra | 16 | 3.89 | 3.94 | 4.05 | 4.81 |
| neuro-npc-run27-v31-c2012@gra | gra | 16 | 3.85 | 3.86 | 3.95 | 4.89 |
| bielik-11b-v3.0@gra | gra | 16 | 3.73 | 3.77 | 4.04 | 4.25 |
| bielik-11b-v3.2@gra | gra | 16 | 3.72 | 3.78 | 3.98 | 4.36 |
| bielik-11b-v3.2-lcpp110@gra | gra | 16 | 3.71 | 3.80 | 3.97 | 4.51 |
| bielik-11b-v2.1@gra | gra | 16 | 2.81 | 2.99 | 3.34 | 4.07 |

Zgodność z API na S16:

| sędzia lokalny | vs API | rozmowy (n) | ρ per rozmowa | modele (n) | ρ per model | τ Kendalla per model |
|---|---|---|---|---|---|---|
| sam Bielik (B0) wynik | wynik | 506 | 0.60 | 32 | 0.88 | 0.73 |
| Raróg+Bielik (B1) wynik | wynik | 503 | 0.67 | 32 | 0.90 | 0.75 |
| Raróg (CPU) | wynik | 506 | 0.40 | 32 | 0.49 | 0.32 |
