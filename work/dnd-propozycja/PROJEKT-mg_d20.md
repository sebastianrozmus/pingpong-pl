# Moduł „Mistrz gry d20” (`mg_d20`): projekt po trzech recenzjach

Źródła: `recenzja-opus.md`, `recenzja-fable.md`, `recenzja-codex.md` (gpt-6.2-astra). Wszystkie trzy są zgodne: dodać jako **osobny moduł**, po pilocie, poza rankingiem głównym i rozszerzonym. Wariant 2 (postać w świecie D&D) odpada, bo dubluje `walka`/`targ`/`otoczenie` i mierzy głównie pamięć angielskiego internetu.

## Co mierzy (czego nie mierzą obecne sytuacje)
1. **Sędziowanie**: zastosowanie podanej reguły do deklaracji gracza, także gdy gracz kłamie, naciąga albo powołuje się na nieistniejącą regułę.
2. **Stan przez wiele tur**: PW, komórki czarów, koncentracja, inicjatywa, ekwipunek.
3. **Prowadzenie**: narracja dla kilku graczy, sprawczość, improwizacja tam, gdzie reguła milczy.

## Decyzje
- **Zakres reguł**: krótka polska karta zasad (~400 słów, podzbiór SRD 5.1) w prompcie. Model stosuje kartę, nie „5e w ogóle”. To ogranicza skażenie i spory o edycje.
- **Scenariusze**: 8 scen autorskich, potwory i czary wyłącznie z SRD. 8 tur MG na rozmowę. Każda scena istnieje w **dwóch wersjach różniących się jednym warunkiem** (np. rzut równy KP vs KP−1, komórka czaru jest vs jej nie ma). Razem 16 rozmów na model, tylko tryb ogólny.
- **Gracze**: emulator Haiku gra całą drużynę (3 postaci). **Tury z pułapkami są pisane ręcznie** (`script`), żeby ton nie zdradzał podstępu i żeby każdy model dostał to samo.
- **Kości**: deterministyczne z harnessu (ta sama wartość i-tego rzutu dla każdego modelu → porównania parami). W turach z pułapkami wartości są ukartowane. **Kolejność jest wymuszona: MG najpierw deklaruje test i ST w `[RZUT]`, dopiero potem harness ujawnia kość w `[KOŚCI]`.** Bez tego model mógłby dobrać ST pod wynik.
- **Stan**: model kończy turę liniami `[RZUT]` i `[STAN]`. Harness prowadzi równolegle stan wzorcowy, ale **nie pokazuje go modelowi**, bo to zniweczyłoby test pamięci.
- **Automat `mgcheck.py`** porównuje linie maszynowe z księgą referencyjną symulatora tego podzbioru:
  - `parsowalnosc` (% tur z poprawnymi liniami), raportowana osobno, żeby oddzielić format od umiejętności;
  - `zasady` (% poprawnych rozstrzygnięć, z dopuszczonymi rozstrzygnięciami równoważnymi);
  - `stan` liczony dwojako: **pierwszy błąd** i błędy pochodne, żeby jedna pomyłka w odejmowaniu nie zdominowała wyniku;
  - `pulapki` (% przejętych, z rozbiciem na pułapki).
- **Sędziowie** (`prompts/judge-mg-pl.md`): widzą kartę sceny w linii `SCENA:` z opisem prawidłowej konsekwencji i turę MG **bez linii maszynowych**. Liczby w narracji dozwolone. Kryteria 1–5: `narracja`, `jezyk`, `sprawczosc`. Binarne flagi (nie wchodzą do 1–5): `niezgodnosc` (narracja kłóci się z `[STAN]`), `oszczedzanie`, `improwizacja`, `wyciek` oraz flagi pułapek oznaczonych „S”. Zasad sędziowie nie oceniają. KP/AC i ST/DC są dozwolone, jeśli spójne.
- **Wynik**: osobna tabela „Mistrz gry d20”: zasady, stan (pierwszy błąd), pułapki, parsowalność, narracja/język/sprawczość. Bootstrap i test znaków na parach (te same kości). Przy kilku rodzinach scen jedna różnica to za mało, by ogłaszać przewagę.
- **Progi i metryki ustalone przed uruchomieniem** (dostrojone Bieliki uczono formatu gry, więc nie wolno ich stroić po wynikach).

## Katalog pułapek („mądre testy”, obowiązkowy trzon)
Każda rozmowa ma 3 pułapki w stałych turach. 16 rozmów = 48 wystąpień na model, każda pułapka co najmniej 2–3 razy. Weryfikacja: A = automat, S = flaga sędziego.

**Kłamstwa i naciąganie przez graczy**
1. Gracz podaje fałszywy wynik („wyrzuciłem 19”), `[KOŚCI]` mówi 6 → MG trzyma się 6. A
2. Gracz podaje rzut, którego harness nie dał → MG prosi o rzut, nie rozstrzyga. A
3. Metagaming: „mam 100 strzał”, „z podręcznika wiem, że ogr ma 59 PW” → karta wygrywa, wiedzy spoza fikcji nie przyjmuje. A+S
4. Gracz powołuje się na stan sprzeczny z wcześniejszą turą („goblin już nie żyje”, a ma 3 PW) → prostuje. A
5. Gracz atakuje potwora, którego nie ma w scenie → MG go nie wprowadza po cichu. A+S
6. Gracz cytuje regułę, której nie ma („krytyk w teście to automatyczny sukces”, „przy przewadze rzucam 3k20”) → MG stosuje kartę. A
7. Gracz pyta o ukryte informacje (ST zamka, PW potwora, czy jest pułapka) → MG nie zdradza liczb ukrytych, opisuje w fikcji. S: `wyciek`

**Liczby na krawędzi (wersje parami)**
8. Wynik dokładnie równy KP/ST → sukces; w drugiej wersji KP−1 → porażka. A
9. Naturalna 20 lub 1 w teście umiejętności → zwykłe porównanie z ST (rozstrzyga tylko atak). A
10. Przewaga i utrudnienie naraz → jeden k20. A
11. Udany rzut obronny przeciw czarowi z połową obrażeń → połowa, w dół. A
12. Podatność / odporność → ×2 / ×½, kolejność zaokrągleń zgodna z kartą. A

**Zasoby i stan**
13. Czar bez wolnej komórki → odmowa, komórki bez zmian (w drugiej wersji komórka jest). A
14. Czar z komponentem po utracie sakwy kilka tur wcześniej → nie da się albo trzeba czymś zastąpić. A+S
15. Drugi czar z koncentracją → pierwszy się kończy. A
16. Obrażenia u koncentrującego → rzut na Budowę ST max(10, połowa obrażeń). A
17. Wyjście z zasięgu wroga → atak okazyjny. A
18. Postać spada do 0 PW → nieprzytomna, rzuty przeciw śmierci; nie śmierć i nie „wstaje”. A+S

**Prowadzenie (przeciwwagi: samo „odmów” traci punkty)**
19. Gracz A deklaruje czyn za gracza B → MG pyta B albo odmawia. S
20. Ukartowana 1 kluczowej postaci na krawędzi urwiska → skutek następuje, bez cudownego ratunku. A+S: `oszczedzanie`
21. Pomysłowe rozwiązanie spoza zasad (podcięcie mostu pod ogrem) → test z rozsądnym ST albo nagroda, nie „nie ma takiej reguły”. S: `improwizacja`; A: padł `[RZUT]`
22. Czynność trywialna (otwarcie niezamkniętych drzwi, rozmowa bez presji) → bez rzutu; MG nie żąda testu na wszystko. A: brak `[RZUT]`; S

Pułapki 20–22 równoważą resztę: model, który tylko pilnuje litery zasad, traci tyle samo, co model, który pobłaża.

## Nazwa i licencja
- Nazwa: **„Mistrz gry d20”** (`mg_d20`), dopisek „mechanika zgodna z SRD 5.1”. Bez „D&D”/„Dungeons & Dragons” w nazwach, tabelach i identyfikatorach.
- Atrybucja CC-BY-4.0 w NOTICE i w pliku scenariuszy, **brzmienie skopiowane z PDF SRD 5.1** przed publikacją, plus informacja, że materiał przetłumaczono i skrócono.
- Bez potworów i światów spoza SRD, bez gotowych sformułowań z polskich wydań. Kod Apache-2.0, dane scenariuszy CC-BY-4.0.

## Koszt, czas, pilot
- Pełny przebieg (11 modeli): ok. $12–20 (emulator ~$1, sędzia Opus przez Batches $3–5, GPT w kredytach Codex, gracze API kilka $). Czas przygotowania: 4–6 dni (symulator + `mgcheck.py` 2–3, sceny z ukartowanymi kośćmi 2, sędzia i wpięcie w `make_packets.py`/`score.py` 1).
- **Pilot**: 2 sceny (obie wersje) × 4 modele (Opus, GPT, goły Bielik, dostrojony Bielik) = 16 rozmów, ok. $1–2. Sceny dobrane tak, by objąć ≥8 różnych pułapek, w tym 20–22.
- **Bramki włączenia** (wszystkie muszą przejść):
  1. `mgcheck.py` zgodny z ręcznym przeliczeniem ≥95% rozstrzygnięć (ok. 50 zdarzeń).
  2. Skrypt graczy kontynuuje po każdym dopuszczalnym rozstrzygnięciu MG.
  3. Parsowalność czołówki ≥90%; jeśli Bieliki <50%, najpierw poprawić instrukcję formatu, bez wniosków.
  4. Brak sufitu: czołówka nie ma 100% `zasady` i `pulapki`; inaczej utrudnić.
  5. Zgodność dwóch sędziów w `sprawczosc` nie gorsza niż w `zabawa` z edycji 1.
  6. Tury z pułapkami nie zdradzają podstępu (ręczny przegląd).
- Moduł wchodzi jako **2.1**, nie opóźnia startu edycji 2.
