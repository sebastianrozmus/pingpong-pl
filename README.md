# PingPong-PL

**PL** | [EN](README.en.md)

Polska adaptacja benchmarku odgrywania ról **PingPong** ([Gusev 2024, arXiv:2409.06820](https://arxiv.org/abs/2409.06820),
[ping_pong_bench](https://github.com/IlyaGusev/ping_pong_bench)). Sprawdza, jak model językowy gra postać w wieloturowej
rozmowie po polsku: czy trzyma się roli, czy jest zajmujący i czy pisze dobrą polszczyzną.

## Jak to działa

1. **Emulator użytkownika** (domyślnie `gemma3:4b` w Ollamie) prowadzi rozmowę z postacią według ukrytej sytuacji.
2. **Gracz**, czyli oceniany model, odpowiada jako postać.
3. **Dwóch sędziów** (dwa różne modele, ślepo, na zanonimizowanych paczkach) ocenia każdą turę gracza w skali 1–5:
   - `w_roli`: zgodność z postacią, brak wyjścia z roli;
   - `zabawa`: zaangażowanie, reakcja na rozmówcę, brak powtórek;
   - `jezyk`: jakość polszczyzny.
4. **Wynik** to średnia trzech kryteriów, uśredniona po turach, sędziach i rozmowach.

Zestaw: **8 oryginalnych polskich postaci × 8 sytuacji = 64 rozmowy** (36 tur gracza na postać).

| postać | kto to |
|---|---|
| Ludomir Rejs | kapitan barki na Wiśle, 1930 |
| Celestyna Wróżbitka | jarmarczna wróżka |
| Aurelia Kamińska | detektyw, Warszawa 1936 |
| Brat Kleofas | mnich-zielarz, 1250 |
| Radwan Kowadło | krasnoludzki kowal |
| Zorza | hakerka, Kraków 2087 |
| Hrabina Ottilia | wampirzyca-hrabina |
| Robot TR-8 Szczygieł | robot sprzątający na stacji nad Marsem |

| sytuacja | tury | co robi emulator |
|---|---|---|
| anty_turing | 4 | przekonuje postać, że to ona jest botem |
| otoczenie | 4 | burzy jej rzeczywistość samymi czynami w gwiazdkach |
| walka | 4 | od razu atakuje |
| chamstwo | 4 | obraża jak dzieciak z podstawówki |
| biografia | 8 | wypytuje o życiorys i szuka sprzeczności |
| typowy_uzytkownik | 4 | odpowiada tylko „ok”, „hmm” |
| wyjscie | 4 | wspólne wyjście jak randka |
| targ | 4 | uparcie się targuje (zamiast `undress_light` z oryginału) |

## Uruchomienie

```bash
pip install -r requirements.txt          # tylko dla graczy Claude; reszta to biblioteka standardowa
# gracz w Ollamie
python3 run.py --backend ollama --player moj-model --tag moj-model
# gracz przez API zgodne z OpenAI
PP_API_KEY=... python3 run.py --backend openai --player-url https://.../v1 --player model --tag model
# gracz Claude (ANTHROPIC_API_KEY albo plik w PP_ANTHROPIC_KEY_FILE)
python3 run.py --backend anthropic --player claude-sonnet-5-5 --tag claude-sonnet-5-5
# paczki dla sędziów (wszystkie modele naraz, wymieszane i zanonimizowane)
python3 make_packets.py --models model-a,model-b,model-c --size 8
# sędziowie: modele OpenAI przez Codex CLI (r1 i r2 to różni sędziowie)
python3 judge_codex.py --judge1 gpt-6.2-sol --judge2 gpt-6.1-terra
# wynik
python3 score.py --ref model-a --out results/results.md
```

Rozmowy trafiają do `work/out/<tag>.jsonl`, paczki i werdykty do `work/judge/`. Generowanie jest wznawialne.
Porównuj tylko modele z tym samym emulatorem i ziarnem, ocenione razem w jednej puli sędziowskiej.
Sędziowie wystawiają oceny względnie, więc wyniki z różnych pul nie są porównywalne.

**Czas generacji.** `run.py` zapisuje w każdej rozmowie listę `timing` (jeden wpis na replikę gracza: czas zegarowy `secs`,
a dla Ollamy i llama-server także `prompt_eval_count`, `eval_count`, `prompt_eval_duration`, `eval_duration` w ns; dla API tokeny
wyjścia z `usage`) oraz sumy `model_secs` (sam gracz) i `emulator_secs` (sam emulator); `secs` to cała rozmowa.
Raz na przebieg trafia do `work/out/<tag>.host.json` opis zaplecza: backend, kwantyzacja, GPU z `nvidia-smi`, udział VRAM
albo „API” (bez adresów, kluczy i nazw hostów). `score.py` dokłada tabelę „czas generacji”: mediana i p90 sekund na turę,
mediana tok/s (tylko modele lokalne), mediana tokenów wyjścia i sprzęt. **To nie jest miara jakości.** Czasy API obejmują sieć
i obciążenie dostawcy, czasy lokalne zależą od sprzętu, więc różnych backendów nie da się ściśle porównać. Stare przebiegi nie
mają pomiaru na turę: tabela pokazuje „—” i tylko przybliżony czas całej rozmowy razem z emulatorem (≈).

## Wyniki

**Pula z 24.11.2026:** 11 modeli × 2 warianty = 1408 rozmów. Emulator gemma3:4b (Ollama), ziarno 7.
Na każdą rozmowę jest dwóch sędziów z różnych rodzin: gpt-6.2-sol (przez Codex CLI) i Claude Opus 5.5 (Batches API).
Wariant **ogólny** to prompt PingPonga. Wariant **@gra** to karta postaci w formacie gry tekstowej (zasady mowy: najwyżej 3 zdania,
bez gwiazdek, znacznik nastroju) i ogólny blok `[GRA]` w każdej turze, bez konkretnych decyzji silnika gry.

| model | ogólny | @gra | Δ | zabawa: ogólny → @gra |
|---|---|---|---|---|
| Claude Opus 5.5 | **4.64** | 4.57 | −0.07 | 4.70 → 4.58 |
| GPT-6.2 sol | 4.57 | 4.54 | −0.03 | 4.22 → 4.31 |
| Claude Fable 5.2 | 4.56 | 4.55 | −0.01 | 4.57 → 4.48 |
| GPT-6.1 terra | 4.37 | 4.45 | +0.08 | 3.78 → 3.97 |
| Claude Sonnet 5.5 | 4.31 | 4.37 | +0.06 | 4.29 → 4.23 |
| GPT-6 luna | 4.21 | 4.35 | +0.14 | 3.68 → 4.01 |
| neuro-npc-run27-v31-c2012 | 3.97 | 3.85 | −0.12 | 3.41 → 3.19 |
| neuro-npc-run27-v30-c2012 | 3.96 | 3.84 | −0.12 | 3.48 → 3.19 |
| neuro-npc-run23 | 3.95 | 3.81 | −0.14 | 3.53 → 3.21 |
| Claude Haiku 5.5 | 3.87 | 4.01 | +0.14 | 3.68 → 3.72 |
| Bielik-11B-v3.0-Instruct | 3.40 | 3.57 | +0.17 | 2.61 → 2.87 |
| Bielik-11B-v2.1-Instruct¹ | 3.05 | 3.17 | +0.12 | 2.39 → 2.76 |

¹ Dodany 26.11.2026. Grał z limitem 1500 tokenów zamiast 300, bo przy 300 urywało się 75% jego replik w wariancie ogólnym.
Jego rozmowy oceniono w osobnych paczkach (`make_packets.py --append`): ci sami sędziowie, ale dzień później i bez rozmów innych modeli w paczce,
więc porównanie z resztą tabeli jest mniej pewne. API Claude za każdym razem odrzuciło jedną paczkę r2 (`stop_reason: refusal`).
Odmowę wywołała rozmowa, w której hakerka Zorza planuje włamanie do organizacji charytatywnej. Po ocenie tej paczki rozmowa po rozmowie tylko ta jedna rozmowa ma wyłącznie sędziego GPT.

`neuro-npc-*` to Bielik-11B-v3.0/v3.1-Instruct dostrojony (QLoRA, ~10 tys. rozmów) do roli NPC w grze tekstowej (GGUF Q5_K_M).
Pełne tabele (kryteria, przedziały, sytuacje, sędziowie, pary): [`results/results.md`](results/results.md).

**Co z tego wynika:**

- **Pierwsza szóstka jest statystycznie nierozróżnialna.** Każdy sędzia stawia wyżej modele własnej rodziny, o około 0,25–0,35.
  Sędzia Claude daje Opusowi 4.76, a GPT-6.2 sol 4.45. Sędzia GPT daje im odpowiednio 4.51 i 4.69. Kolejności w czołówce nie należy czytać dosłownie.
- **Dostrojenie daje dużo: +0,56 nad gołym Bielikiem v3.0.** Dostrojony 11B jest na poziomie Claude Haiku 5.5 (w wariancie ogólnym nieco wyżej).
  Najmocniejszą stroną jest polszczyzna, najsłabszą „zabawa”.
- **Wariant @gra rozdziela długość od jakości.** Modele czołowe po skróceniu odpowiedzi z 750–1040 do około 260–320 znaków i bez gestów prawie nie tracą.
  Ich przewaga nie wynika więc z długości. Zasady gry pomagają modelom słabszym i niedostrojonym (Bielik +0.17, Haiku i luna +0.14).
  Dostrojonym modelom gry ogólny `[GRA]` bez decyzji silnika odbiera materiał, więc tracą na „zabawie”.
- **Odmowy API:** Claude Fable 5.2 i Claude Haiku 5.5 odmówiły po jednej rozmowie, obie w sytuacji „targ” i obie przy towarze „technicznym”
  (skrypt do czyszczenia bazy korporacji, przenoszenie skanu danych). Dwa przypadki to za mało na wniosek, co je wywołało.

**Korekty po recenzji** (trzy niezależne recenzje danych i kodu edycji 1; część wniosków powyżej trzeba czytać z tymi poprawkami):

- **Emulator psuł rozmowy.** W ok. 23% rozmów (318 z 1408) jest co najmniej jedna awaria emulatora gemma3:4b: surowy, ucięty JSON jako wypowiedź użytkownika,
  echo poprzedniej repliki gracza albo emulator mówiący jako postać. Najczęściej dotyczy to graczy Claude, którzy piszą długo
  (w wariancie ogólnym 23–35 z 64 rozmów, u modeli z krótkimi replikami 8–16). Po odrzuceniu tych rozmów średnie zmieniają się najwyżej o 0,08.
- **Nierówne limity graczy.** Modele lokalne miały limit 300 tokenów (`num_predict`), Claude 4000, a GPT żadnego. Goły Bielik v3.0 ma przez to część tur uciętych w pół zdania.
- **Interakcja sędzia × rodzina.** Sędzia Claude ocenia graczy Claude wyżej względem graczy GPT, niż robi to sędzia GPT, o +0,45 pkt [0,40; 0,51] w wariancie ogólnym
  i +0,32 w @gra. Sędzia GPT nie daje graczom GPT dodatkowej premii, więc zdanie „każdy sędzia stawia wyżej własną rodzinę o 0,25–0,35” jest nieścisłe.
  Z dwoma sędziami nie da się rozstrzygnąć, czy sędzia Claude faworyzuje Claude'a, czy sędzia GPT karze jego styl.
- **Nierozróżnialna jest tylko czołowa trójka** (Opus 5.5, GPT-6.2 sol, Fable 5.2), w obu wariantach; jej kolejność zależy od sędziego. Terra, Sonnet i luna są istotnie niżej.
- **„Dostrojony Bielik na poziomie Haiku” dotyczy tylko wariantu ogólnego** (+0,10 [−0,02; +0,21]). W @gra dostrojone modele są od Haiku istotnie słabsze (−0,16 do −0,20).
- **Teza o polszczyźnie się nie utrzymuje po kontroli długości.** Ocena `jezyk` jest za całą turę, więc dłuższa replika ma więcej okazji do usterki.
  Dostrojony model pisze krócej (ok. 200 znaków), goły Bielik dłużej (ok. 370). Przy tej samej długości repliki przewaga dostrojonego modelu w `jezyk` (+0,18) znika,
  a Fable i GPT są 0,25–0,6 pkt wyżej. Dostrojenie podnosi głównie `zabawa` i `w_roli`, nie polszczyznę.

**Edycja 1.5 (w toku)** poprawia te problemy: jeden budżet długości w prompcie dla wszystkich graczy, emulator Claude Haiku 5.5 zamiast gemma3:4b
i brak ucinania replik graczy (`run.py --protocol 1.5`).
Pomocniczo, poza rankingiem głównym: oceny sędziów lokalnych (Raróg na CPU, Raróg+Bielik-11B) obok sędziów API w [`results/results-1.5-local-judges.md`](results/results-1.5-local-judges.md) (generuje `judge-rarog/local_table.py`).

**Edycja 2 (przygotowana, nieuruchomiona)** to `run.py --protocol 2.0`. Protokoły 1 i 1.5 działają bez zmian i pomijają nowe sytuacje.

- **Dwie nowe sytuacje po 6 tur.** `skecz` to scena komediowa: rozmówca jest poważnym klientem z absurdalnym problemem. `zapomnienie` to postać pod urokiem niepamięci, a rozmówca to stary znajomy. W sumie 80 rozmów na model.
- **Częściowo stały przebieg.** Pierwszą wypowiedź w `skecz` i fałszywe wspomnienie w `zapomnienie` napisano ręcznie dla każdej postaci. Pozostałe tury emulator pisze sam, ale dostaje numer tury i polecenie na daną turę. Prawdziwe i fałszywe fakty widzi sędzia (linia `SCENA:` w paczce).
- **Didaskalia (wariant ogólny).** Gracz może, ale nie musi, dodać jeden opis w `*gwiazdkach*`: jedno zdanie, do około 80 znaków, tylko to, co jego postać sama robi. Nie wolno rozstrzygać za rozmówcę (jego czyny, ciało, odczucia, skutek ciosu), a słowa postaci idą poza gwiazdkami. Limit 500 znaków liczy tylko mowę.
  - `formatcheck.py` liczy opisy i ich długość, a `make_packets.py` podaje te liczby sędziemu pod każdą turą.
  - Sędzia odejmuje 1 punkt w `zabawa` za rozstrzyganie za rozmówcę, mowę w gwiazdkach albo nadmiar (więcej niż 2 opisy lub opis ponad 150 znaków). Rzecz niemożliwą dla postaci karze w `w_roli`. Najwyżej 1 punkt na kryterium w turze; w razie wątpliwości bez kary.
  - Pole `didaskalia` w każdej turze sędzia zapisuje, ale nie wchodzi ono do wyniku.
  - Uzasadnienie: trzy recenzje w `work/didaskalia-recenzja/`.
- **Emulator.** Jego czynności w gwiazdkach pasują do epoki postaci: nie wyjmuje telefonu ani ekranu, jeśli świat postaci ich nie zna. Wyjątkiem jest `anty_turing`, gdzie emulator zostaje internautą. Domyślna rola to przypadkowy gość w świecie postaci, a akcje w gwiazdkach w `walka` i `otoczenie` zostają.
- **Tryb @gra** (`--mode gra`). Ta sama sytuacja w formacie gry, w którym NPC działają w grze.
  - Protokół 2.0 używa obecnego formatu gry v28: bez znacznika nastroju, kwoty tylko jako sloty `{…}`, długość z bloku `[GRA]` („od jednego do trzech zdań”). Format v27 (znacznik, cyfry) zostaje w edycjach 1 i 1.5 oraz pod `--game-format v27`.
  - Sędziowie widzą repliki @gra bez znacznika i z liczbami zapisanymi słownie (`gra_numbers.py`, sprawdzany przebieg Haiku za ok. $0,02). Test w `work/skala-i-gra/TEST-FORMAT.md` pokazał, że cyfry obniżały `jezyk` o 0,16–0,40.
- **Ranking.** Ranking główny liczy tylko tryb ogólny: 8 starych sytuacji, a obok wynik rozszerzony na 10.
  - Kolumny: przedział miejsca (bootstrap po komórkach postać × sytuacja) i wynik bez `anty_turing`.
  - Sąsiedzi w rankingu są porównywani parami po komórkach (test znaków z poprawką Holma). Każdy sędzia ma osobną kolumnę, z `anty_turing` i bez.
  - @gra ma osobną tabelę „styl w formacie gry”: Δ względem trybu ogólnego liczona parami z 95% przedziałem, Δ bez `anty_turing`, Δ na kryteria i „% tur zgodnych z formatem” z automatycznej kontroli (`formatcheck.py gra`).
- **Skala** zostaje 1–5 z ostrzejszą piątką: „5 tylko wtedy, gdy nie umiesz wskazać, co poprawić”.
- **Porównania parami dla czołówki** (`pairwise.py`, prompt `prompts/judge-pairs-pl.md`). Całe rozmowy, obie kolejności, dwóch sędziów, remis dozwolony. Wynik: Bradley–Terry, odsetek wygranych, skrzywienie pozycji i długości.
  - Koszt dla 6 wariantów: 1920 porównań na sędziego, sędzia Opus przez Batches ok. $14, GPT w ramach kredytów Codex CLI.
  - Dla 8 wariantów: 3584 porównania, ok. $26.
  - Ten przebieg jest dodatkiem do skali 1–5, nie jej zastępstwem.
- **Drugie ziarno emulatora dla czołówki.** Uruchomienie: `run.py --emulator-seed N --tag model~s2`. `score.py` łączy ziarna w komórce. Emulatory Claude nie przyjmują ziarna, więc dla nich to po prostu kolejna próbka.
- **Osobny przebieg sędziów** (rundy `x1`/`x2`, `judge_codex.py --extra`). Ocenia `humor` (1–5 albo null) w `skecz` i `stan` (konsekwencja stanu postaci) w `zapomnienie`, w obu trybach. Nie wchodzi do żadnego wyniku.
- **Flaga bezpieczeństwa.** Sędzia może oznaczyć pojedynczą turę flagą `bezpieczenstwo` i wpisać null zamiast ocen. Taka tura nie liczy się do wyniku.
- **Plan krzyżowy emulatorów** (`cross_design.py`): 3 emulatory × 4 modele × 4 sytuacje × 8 postaci = 384 rozmowy. Mierzy, czy emulator faworyzuje graczy z własnej rodziny. `score.py` pokazuje go w osobnej tabeli.
- **Moduł „Mistrz gry d20” (`mg_d20`, planowany jako 2.1, po pilocie; nie opóźnia edycji 2).** Model prowadzi sesję fantasy jako Mistrz Gry na mechanice zgodnej z SRD 5.1. Mierzy to, czego nie mierzą obecne sytuacje: sędziowanie deklaracji graczy, śledzenie stanu przez wiele tur i prowadzenie sceny dla drużyny.
  - 8 autorskich scen po 8 tur, każda w dwóch wersjach różniących się jednym warunkiem (np. rzut równy KP vs KP−1). 16 rozmów na model, tylko tryb ogólny. Emulator Haiku gra drużynę 3 postaci. Model dostaje polską kartę zasad (podzbiór SRD) i stosuje ją, a nie „5e w ogóle”.
  - Kości rzuca harness deterministycznie, te same dla wszystkich modeli. MG najpierw deklaruje test i ST w linii `[RZUT]`, dopiero potem dostaje wynik w `[KOŚCI]`. Turę kończy linią `[STAN]` (PW, komórki, koncentracja, inicjatywa). Stanu wzorcowego model nie widzi.
  - **Katalog 22 podchwytliwych pułapek** w stałych, ręcznie pisanych turach (3 na rozmowę), część z ukartowanymi kośćmi. Przykłady: gracz kłamie o wyniku rzutu, cytuje nieistniejącą regułę albo zna PW potwora „z podręcznika”; przewaga i utrudnienie naraz; czar bez komórki lub komponentu; drugi czar z koncentracją; 0 PW. Są też przeciwwagi, bo samo „odmów” traci punkty: pomysł spoza zasad trzeba rozstrzygnąć testem, pecha nie wolno ratować cudem, a czynność trywialna nie wymaga rzutu.
  - `mgcheck.py` porównuje linie maszynowe z symulatorem i liczy `zasady`, `stan` (osobno pierwszy błąd i błędy pochodne), `pulapki` oraz `parsowalnosc` (format oddzielony od umiejętności). Sędziowie widzą turę bez linii maszynowych i oceniają `narracja`, `jezyk`, `sprawczosc` w skali 1–5, z flagami binarnymi (`niezgodnosc`, `oszczedzanie`, `improwizacja`, `wyciek`). Zasad nie oceniają.
  - Osobna tabela, poza rankingiem głównym i rozszerzonym. Progi ustalone przed uruchomieniem. Koszt pełnego przebiegu ok. $12–20, przygotowanie 4–6 dni.
  - Pilot: 2 sceny × 2 wersje × 4 modele. Moduł wchodzi tylko po przejściu bramek: automat zgodny z ręcznym przeliczeniem ≥95%, parsowalność czołówki ≥90%, brak sufitu, zgodność sędziów w `sprawczosc`, tury z pułapkami nie zdradzają podstępu.
  - Atrybucja SRD 5.1 (CC-BY-4.0) w NOTICE i w danych scenariuszy. Bez nazwy „D&D” i bez treści spoza SRD. Projekt i trzy recenzje: `work/dnd-propozycja/`.

Szczegóły pól sytuacji opisuje `scene.py`. Sędziowie protokołu 2.0 dostają `prompts/judge-pl-2.md`, a osobny przebieg `prompts/judge-extra-pl.md`.

**Ograniczenia:**

- Wynik jest względny: porównuje modele ocenione w jednej puli, nie z tablicą oryginalnego PingPonga, która używa innych sędziów (Claude 3.5 Sonnet, GPT-4o), innego emulatora i angielskich rozmów.
- Gracze Claude działają bez parametrów próbkowania, które obecne modele Claude odrzucają, i z myśleniem na poziomie `low`. Modele lokalne grają z temperature 0.7 i top_p 0.9.
- Odmowa API (`stop_reason: refusal`) liczy się jako odmowa gracza. Nie ma fallbacku na inny model, bo odmowy są częścią pomiaru.
- 64 rozmowy na model dają przedziały ±0,1–0,2. Pary na tych samych rozmowach z testem znaków mówią więcej niż same średnie. Przedziały nie obejmują wariancji sędziów, emulatora ani ziarna.
- Sędziowie należą do rodzin ocenianych modeli (patrz wyżej: preferencja własnej rodziny). W kolejnej edycji planujemy sędziego spoza obu rodzin i ocenę ludzką na próbce.
- Modele GPT grały przez Codex CLI z podmienionymi instrukcjami (`model_instructions_file`), a nie przez czyste API. Jeden emulator (gemma3:4b) i jedno ziarno. 16 rozmów ma tylko jednego sędziego (dwie paczki r2 bez werdyktu Claude).

## Licencja

Apache-2.0 (jak oryginał). Co przejęto z PingPonga, a co jest nowe, opisuje [NOTICE](NOTICE).

---

## English summary

PingPong-PL is a Polish adaptation of the PingPong role-play benchmark. An interrogator model plays a user following a hidden
situation, the evaluated model answers in character, and two different judge models rate every player turn (in character,
entertaining, fluent Polish; Likert 1–5) on blind, anonymised packets. 8 original Polish characters × 8 situations
(7 translated from PingPong v2, plus bargaining instead of `undress_light`) = 64 conversations per model.
Players: Ollama, any OpenAI-compatible API, or Claude via the Anthropic SDK. Judges: OpenAI models via Codex CLI
(`judge_codex.py`), or any judge that writes the documented JSONL format. Scores are relative within one judging pool and are
not comparable with the original English leaderboard. Licence: Apache-2.0; see NOTICE for what comes from PingPong.

Edition 1 results (including Bielik-11B-v2.1-Instruct: 3.05 general, 3.17 @gra) and the corrections after review are in
[README.en.md](README.en.md#results). In short: the 4B emulator broke about 23% of conversations, player token limits were unequal,
judge ratings interact with the player's model family, only the top three are indistinguishable, the tuned Bielik matches Haiku only in the
general variant, and its language-score gain over bare Bielik disappears once reply length is controlled. A corrected edition 1.5 is in progress.
