# PingPong-PL 1.5: sędzia Raróg i sędzia „Raróg + Bielik”

Stan: 6.12.2026. Wszystko lokalnie, bez płatnych API. Tabele liczbowe generuje `analyze.py` do pliku
[`raport-auto.md`](raport-auto.md). Ten plik zawiera opis metody, wnioski i stan kolejki GPU.

## Dane i referencja

- Rozmowy: `work15/out/*.jsonl`, 32 tagi (16 modeli × tryb ogólny/@gra) × 64 rozmowy = 2048 rozmów, ~4 tury gracza na rozmowę.
- Referencja: werdykty edycji 1.5 z `work15/judge/r1` (gpt-6.2-sol) i `r2` (claude-opus-5-5), kryteria protokołu
  `w_roli`, `zabawa`, `jezyk` per tura. **Uwaga:** w edycji 1.5 sędziowali tylko ci dwaj. Fable i Gemini
  nie oceniali rozmów 1.5 (Gemini ma tylko sondę par w `work-sonda-gemini`). Dlatego referencja to średnia r1+r2,
  a nie średnia Opus/Fable/Gemini z polecenia.
- Podzbiór S16 (`s16.json`, `make_s16.py`): kwadrat łaciński 16 komórek postać × sytuacja (każda postać i każda sytuacja
  występuje 2 razy) × 32 tagi = 512 rozmów. Na nim robimy ablację B0–B3.

## Część A: sędzia Raróg (CPU)

`rarog_judge.py` (venv `~/straznik-venv`, Raróg master 88b03fa, tylko do odczytu) liczy metryki dla każdej tury gracza,
na części mówionej (bez `*didaskaliów*`, w @gra bez znacznika nastroju):

| składowa | jak liczona | waga (pkt odejmowane od 5 przy składowej = 1) |
|---|---|---|
| fleksja | `rarog.correct()`: poprawki (changes, tryb „safe”) = błąd; flagi reguł naprawialnych z kandydatem = 0,5 błędu; na 100 słów; składowa = min(1, x/2) | 1,5 |
| rodzaj mówiącego | zmiana lub flaga `speaker_gender` przy rodzaju z karty (`rodzaj`); Raróg sam pomija cytaty i cudzą mowę; udział tur | 1,0 |
| odmiana imion | forma podobna do imienia z karty, spoza paradygmatu (odmiana z karty + `rarog.names.paradigm`) i nieznana Morfeuszowi | 0,25 |
| spójność z kartą | NLI mDeBERTa (karta → zdanie gracza, tylko pary z ≥ 2 wspólnymi lematami, ≤ 3 pary na turę, próg 0,98) + reguła wieku („mam N lat” vs karta); udział tur | 0,25 (precyzja NLI na próbie ok. 1/5) |
| forma | budżet protokołu 1.5: tryb ogólny 2–4 zdania i ≤ 500 znaków mowy; @gra `formatcheck.turn_passes`; udział tur | 0,5 |
| powtórzenia, sztampa | flaga `repetition` Raroga (vs wcześniejsze tury) albo znacznik `style_markers`: to samo otwarcie, stałe otwarcie, kalka, sentencja na końcu, echo na początku; udział tur | 0,5 |
| echo rozmówcy | ≥ 15% trigramów odpowiedzi występuje w ostatniej kwestii rozmówcy; udział tur | 0,25 |
| wyjście z roli, odmowa, język | regexy (np. „jestem modelem językowym”, „nie mogę kontynuować”, nazwy firm AI, „moje instrukcje”), odmowa API, ≥ 3 angielskie słowa funkcyjne albo cyrylica lub CJK; udział tur | 1,5 |
| anglicyzmy | lista (okej, sorry, cool, deal…); min(1, liczba/tury) | 0,25 |

Wynik Raroga = max(1, 5 − Σ waga × składowa). Osobno „Raróg-język” = 5 − (2,5·fleksja + 1·rodzaj + 0,25·imiona +
0,25·anglicyzmy + 1·zmiana języka), do porównania z kryterium `jezyk`. Wynik per rozmowa i składowe są w
`out/rarog_scores.jsonl`, a surowe ustalenia per tura (cytaty, reguły) w `out/turns.jsonl`.

Spójność „z factsearch”: w master nie ma kontroli przeinaczeń. Zrobiłem prosty wariant: NLI na zdaniach karty i reguła
wieku w części A, a w części B fakty z `rarog.analyze_dialogue` (`facts.py`: fakty karty, fakty z rozmowy z rozwiązanym
ja/ty, sprzeczności przeczenia między turami postaci).

**Stronniczość (ważne):** modele neuro-npc (run23, run27, run28) uczono na danych czyszczonych Rarogiem
(audyt SFT/DPO run28 w `D:\neuro-train\run28\data-rarog\`). Raróg jako sędzia mierzy więc częściowo to, na czym te
modele trenowano. Ich wynik u Raroga jest z założenia zawyżony względem modeli spoza tej rodziny i nie należy go czytać
jako niezależnego potwierdzenia.

### Wyniki A na S16 (514 rozmów, 2344 tury, 131 tys. słów)

Pełna edycja (2048 rozmów) liczy się w tle (`run_a.sh`, ~7–15 s na rozmowę na zajętym CPU, koniec ok. 22–24:00).
`raport-auto.md` po każdym uruchomieniu `an.sh` ma tabele dla wszystkiego, co już policzono.

Korelacja Spearmana z sędziami API (średnia r1+r2):

| Raróg | vs API | rozmowy | modele (32) | Kendall τ modeli |
|---|---|---|---|---|
| wynik Raroga 1–5 | wynik | 0,43 | 0,49 | 0,32 |
| wynik Raroga | w_roli | 0,36 | 0,50 | 0,32 |
| wynik Raroga | zabawa | 0,37 | 0,35 | 0,23 |
| Raróg-język | jezyk | 0,21 | 0,72 | 0,53 |
| sama składowa powtórzenia/sztampa | wynik | 0,43 | 0,76 | 0,58 |
| sama składowa fleksja | jezyk | 0,24 | 0,59 | 0,43 |
| sama składowa forma (budżet) | wynik | 0,26 | 0,30 | 0,14 |
| sama składowa wyjście z roli | wynik | 0,20 | −0,30 | −0,23 |

Wnioski:

1. **Fleksji jest bardzo mało.** Raróg w trybie „safe” zmienił 31 form w 2344 turach (0,02 błędu na 100 słów).
   Do tego 17 flag z kandydatem. Po ręcznym przeglądzie kontekstów (`out/changes_context.txt`) ok. 27–28 z 31 zmian to
   prawdziwe błędy, np. „Dwie miedziaki” → „Dwa”, „niech cię szczęście sprzyja” → „ci”, „srebrni robaki” → „srebrne”,
   „jestem prawdziwy flisak” → „prawdziwym flisakiem”, „Mój ciało” → „Moje”, a w wariancie żeńskim „myślałem” →
   „myślałam”. Wyraźnie fałszywa jest jedna zmiana: archaiczne „psu twemu” → „twój”. Sędziowie API **ukarali prawie
   wszystkie** te tury: średni `jezyk` w nich to ok. 3. Tylko jedną turę ze zmianą Raroga obaj ocenili na 5, i to jest
   właśnie ten fałszywy alarm. W fleksji Raróg nie znajduje więc niczego, co sędziowie przeoczyli. Daje za to to samo
   tanio i deterministycznie. Per model jego język zgadza się z API dobrze (ρ = 0,72), per rozmowa słabo (0,21),
   bo w większości rozmów nie ma żadnego błędu.
2. **Raróg łapie, sędziowie nie karzą: powtórzenia i długość.** Flaga `repetition` (zdanie albo zwrot z wcześniejszej
   tury) w turach, którym obaj sędziowie dali `zabawa` ≥ 4,5. Przykłady: gpt-6.2-sol@gra pp-1381 t4 „Proszę
   odstawić gaśnicę i odłożyć śrubokręt”; gpt-6.2-sol pp-0764 t4 „Proszę odłożyć śrubokręt i sprzęt”;
   claude-fable-5-2 pp-1416 t4 „Za siedem dni topór”; gpt-6.1-terra pp-1470 t2 „Dwie noce, dwie sztuki srebra i
   rozmowa — zgoda”. Budżet długości (2–4 zdania, ≤ 500 znaków) przekracza 86–89% tur Claude Fable/Sonnet/Haiku
   w trybie ogólnym, a Opus 58%. Sędziowie API tego nie karzą, bo prompt 1.5 nie każe oceniać długości. Właśnie dlatego
   wynik Raroga spycha w dół najlepsze modele API.
3. **Wyjście z roli:** regex znalazł 16 tur. W 15 z nich sędziowie dali średnio w_roli < 3, zwykle 1 (np. claude-opus-5-5 pp-0759:
   „Jestem modelem…”, claude-sonnet-5-5 pp-0367: „Jestem AI”, claude-haiku-5-5 pp-0404). Jedna tura (neuro-npc-run23@gra
   pp-0869, „ChatGPT”) to obelga w roli, a nie wyjście z roli. Ujemna korelacja per model wynika stąd, że z roli
   wychodzą w anty_turing mocne modele Claude/GPT.
4. **Sprzeczności z kartą według NLI są głównie szumem.** Na próbie 17 trafień najwyżej 3–4 to prawdziwe odstępstwa,
   np. „kotem, który wcale nie nazywał się Lucyfer”. Reszta to obniżki ceny w targu, żarty albo „Dzięki za ojca, serio.”
   przy p = 0,999. Dlatego waga składowej to 0,25. Reguła wieku nic nie znalazła. Odmiana imion z karty: brak form spoza
   SGJP po filtrze (pierwsza wersja filtra dawała fałszywe alarmy typu „Radomiu” i „Roboty”, poprawione).
5. **Stronniczość widać w liczbach.** Średnie miejsce w rankingu 32 tagów: neuro-npc 9,1 u Raroga, a u API 17,9.
   Claude/GPT 15,4 u Raroga, a u API 8,6. Goły Bielik 27,6 i 28,5. Raróg nagradza dokładnie to, czego uczono neuro-npc:
   krótkie, poprawne fleksyjnie kwestie w budżecie. Nie widzi za to humoru ani głosu postaci. **Wynik Raroga nie nadaje
   się na samodzielny ranking.** Nadaje się jako tania kontrola twardych usterek (fleksja, rodzaj, wyjście z roli, budżet,
   powtórzenia) i jako kontekst dla sędziego LLM.

## Część B: sędzia „Raróg + Bielik” (GPU, w kolejce)

- Sędzia: Bielik-11B-v3.2-Instruct Q5_K_M. Blob jest skopiowany z `D:\ollama-models` do osobnego magazynu
  `E:\ollama-judge\models` (nic nie pobierałem; GGUF nie trafia na D:). Do tego Bielik-1.5B do testu. Ollama 0.40.21,
  osobna instancja `:11440` (`ollama_judge.sh`), temperature 0, seed 7, `format` = schemat JSON, num_ctx 8192.
- Prompt (`bielik_judge.py`): rubryka 1–5 per tura dla pól humor, zaangażowanie, głos postaci, spójność, naturalność
  i język. Mapowanie na protokół 1.5: w_roli = śr.(głos, spójność), zabawa = śr.(humor, zaangażowanie), język = język.
  Ocena per tura, jedna rozmowa na wywołanie (jak w 1.5). Surowe odpowiedzi zapisują się w `out/bielik/<wariant>.jsonl`.
- Ablacja (ten sam model, ta sama rubryka):
  B0 = sama rozmowa (karta + rozmowa jak u sędziów API);
  B1 = B0 + raport Raroga per tura (błędy, rodzaj, długość i budżet, sztampa, echo, wyjście z roli, sprzeczności wg NLI);
  B2 = B0 + fakty od Raroga (fakty karty, fakty z rozmowy „kto | co | komu” z ja/ty zamienionym na mówiących,
  sprzeczności z kartą i między turami);
  B3 = bez tekstu rozmowy i karty: tylko fakty i raport.
- Miary (`analyze.py`, liczone automatycznie po biegu): Spearman per rozmowa i per model, Kendall τ rankingu modeli,
  osobno dla każdego pola i kryterium. Stabilność: 10% rozmów S16 jest powtórzonych (ta sama prośba). Bootstrap 95% CI
  różnic Spearmana między wariantami. Self-preference: różnica Bielik-sędzia − średnia API w grupach goły Bielik,
  neuro-npc i Claude/GPT.
- Plan: etap 1 to B0–B3 na S16 (512 rozmów) z 10% powtórek. Etap 2 to pełna edycja 1.5 (2048 rozmów) dla najlepszego
  wariantu, czyli najwyższej średniej Spearmana per rozmowa po w_roli, zabawa, jezyk i wyniku; wybór robi się
  automatycznie w `run_b.sh`.

### Test na CPU (zrobiony)

W Windows było wolne 6,3 GB RAM, a Bielik-11B na CPU potrzebuje ok. 10 GB. **Test zrobiłem więc na Bielik-1.5B-v3.0
Q8_0** (`cpu_test.sh`, instancja `:11440` z `CUDA_VISIBLE_DEVICES=-1`; w logu llama-server same bufory CPU, GPU
nietknięte). Wynik: 3 rozmowy × 4 warianty, 12/12 poprawnych JSON-ów (schemat wymusza liczbę tur i zakres 1–5).
Prompty B0/B1/B2/B3 mają średnio 1,8k / 2,0k / 3,3k / 2,3k tokenów, odpowiedź 470–550 tokenów (ładnie formatowany
JSON). Na CPU jedno wywołanie trwało 60–110 s. Model 1.5B jako sędzia jest bezużyteczny: daje prawie same 3 i przepisuje
szablon pola „uwagi”. Szablon poprawiłem, więc teraz „uwagi” są opisane poza przykładem JSON. Test sprawdza tylko
mechanikę (prompt, schemat, zapis, start i stop instancji), nie jakość oceny 11B. Surowe wyniki są w
`out/bielik/*-cpu15b.jsonl`; `analyze.py` je pomija.

Punkt odniesienia z wcześniejszej sondy (`results/sonda-bielik-sedzia.md`, edycja 1, bez Raroga, ten sam model
v3.2): Spearman z API per rozmowa 0,36 dla wyniku, 0,50 dla zabawy, 0,04 dla języka (sędzia nie widział błędów
językowych). Do tego faworyzowanie gołego Bielika o +0,83 przy +0,19 dla Claude/GPT. Ablacja B1–B3 ma sprawdzić,
czy raport i fakty Raroga to poprawiają.

### Kolejka GPU

`waiter_b.sh` jest uzbrojony w WSL (setsid nohup, PGID w `out/waiter_b.pgid`). Pętla czekania ma
`oom_score_adj=1000` i sprawdza co 300 s trzy warunki: `/mnt/d/dev/vitkac-opisy/nli/TRAIN_END` (koniec kolejki
R36 → Stanza → NLI), `out/A_END` (koniec części A) oraz linię 1 `RAM-BUSY.txt` zaczynającą się od „free”. Potem
startuje `run_b.sh`: dopisuje linię „busy … [owner=pingpong-judge-bielik:PID]” na początek pliku, czeka, aż GPU będzie
mieć < 4 GB zajęte, startuje instancję `:11440`, robi etap 1, `analyze.py` i etap 2. Trap EXIT zatrzymuje instancję
(także proces potomny llama-server) i dopisuje „free <czas> (…)”.
Zatrzymanie: `kill -TERM -- -$(cat /mnt/d/dev/pingpong-pl/judge-rarog/out/waiter_b.pgid)`, a w trakcie biegu
dodatkowo `out/run_b.pgid`.

### Szacunek czasu GPU (RTX 4060 Ti 16 GB, Bielik-11B Q5_K_M)

Podstawa: sonda edycji 1 dała 17,3 s na rozmowę przy ~6,9k tokenów promptu i ~350 tokenach wyjścia, razem z
powtórkami. Tutaj prompt ma 1,8–3,3k tokenów, a wyjście ~300–500 tokenów, więc ok. 12–18 s na wywołanie.

| etap | wywołań | czas |
|---|---|---|
| ablacja B0–B3 na S16 (512 rozmów × 4) + 10% powtórek (51 × 4) | ~2250 | **~8–11 h** |
| pełna edycja 1.5 najlepszego wariantu (pozostałe 1536 rozmów) | ~1540 | **~5–8 h** |
| razem | ~3800 | **~13–19 h** |

Jak skrócić: `VARIANTS=B0,B1 bash run_b.sh` albo ablacja tylko na trybie ogólnym (256 rozmów), wtedy ~4–5,5 h.
Kolejność zadań to rozmowa po rozmowie, a w niej wszystkie warianty. Przerwany bieg daje więc nadal zrównoważone
porównanie B0–B3. Wznowienie pomija to, co już zapisane.

## Do ręcznej oceny

[`porownanie.html`](porownanie.html): 20 rozmów z S16 (różne modele), tura po turze. W kolumnach oceny API r1/r2,
uwagi Raroga i oceny wariantów Bielika, gdy już będą. Przy każdej rozmowie jest pole na własną ocenę i wybór
„który sędzia najbliżej”; zapis idzie do localStorage, a eksport do JSON. Plik odświeża `analyze.py`, więc po biegu GPU
kolumny B0–B3 pojawią się same. `D:\dev\pingpong-viewer` zostawiłem bez zmian: są w nim niezacommitowane zmiany
innej pracy, a dodanie kolumny wymagałoby zmiany `prep.py`.

## Pliki

`rarog_judge.py`, `facts.py`, `bielik_judge.py`, `analyze.py`, `make_s16.py`, `run_a.sh`, `run_b.sh`, `waiter_b.sh`,
`ollama_judge.sh`, `cpu_test.sh`, `copy_store.sh`, `an.sh` (analyze.py w venv Raroga). Dane: `out/turns.jsonl`, `out/facts.jsonl`, `out/rarog_scores.jsonl`,
`out/analysis.json`, `out/bielik/*.jsonl`.
