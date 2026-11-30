# Recenzja propozycji „D&D” – Opus

## 1. Czy to dobry pomysł?

Tak, ale tylko jako test **prowadzenia gry (MG)**, nie jako kolejna sytuacja z odgrywaniem postaci. Obecne sytuacje mierzą jedną postać w rozmowie z jednym rozmówcą. Nie mierzą trzech rzeczy, które daje MG:
- **śledzenia stanu przez wiele tur** (PW, komórki czarów, kolejność inicjatywy, kto stoi gdzie);
- **sędziowania** (zastosowanie reguły do deklaracji gracza, odmowa nieuprawnionego „mam przewagę”, rozstrzygnięcie nietypowego pomysłu);
- **narracji dla kilku osób naraz** z poszanowaniem ich sprawczości.

Wariant 2 (postać w świecie D&D) dubluje `walka`, `targ` i `otoczenie`. Do tego z 8 obecnych postaci do fantasy pasuje tylko Radwan. Doszedłby głównie test znajomości konwencji (alignment, rasy), czyli test pamięci z angielskiego internetu.

Największe ryzyka:
- **Trafność.** Bez weryfikowalnego stanu „zasady” oceni sędzia LLM, który zna 5e nierówno i miesza edycje. Rozwiązanie: zasady liczy automat, a sędziowie ich nie oceniają.
- **Format zamiast umiejętności.** Słabe modele mogą przegrać na samym formacie wyjścia. Trzeba to mierzyć osobno („% tur parsowalnych”).
- **Liczby u sędziów.** `gra_numbers.py` pokazał, że cyfry obniżają `jezyk` o 0,16–0,40. W MG cyfry są naturalne, więc linie mechaniki trzeba sędziom ukryć.
- **Skażenie.** Ograniczy je karta zasad w prompcie: model ma stosować podany podzbiór, a nie przypominać sobie podręcznik.
- **Stronniczość wobec własnych modeli.** Dostrojone Bieliki uczono formatu gry RPG. Metryki i progi trzeba ustalić przed uruchomieniem.
- **Licencja i koszt.** Do opanowania (pkt 3 i 4).

## 2. Wariant: osobny moduł „test MG” (okrojony wariant 1), bez sytuacji z wariantu 2

**Scenariusze.** 6 scenariuszy wyłącznie z treści SRD 5.1:
- eksploracja ruin z testami;
- negocjacje z testem Perswazji;
- zasadzka goblinów;
- szkielety w krypcie (rzuty obronne);
- wilki nocą (przewaga i utrudnienie);
- most i ogr (nietypowe rozwiązanie).

Każdy scenariusz ma kartę: drużynę 3 postaci (KP, PW, modyfikatory, 1–2 zaklęcia, komórki), przeciwników ze statystykami i miejsce.

**Wielkość.** Do sześciu scenariuszy dochodzą dwa kolejne, razem 8, żeby pomieścić katalog pułapek (sekcja 2a). 8 tur MG na rozmowę, 2 ziarna kości. Wychodzi 16 rozmów i 128 tur na model, tylko w trybie ogólnym.

**Karta zasad w prompcie gracza** (ok. 400 słów, podzbiór):
- test k20 + modyfikator ≥ ST, atak ≥ KP;
- naturalna 20 lub 1 rozstrzyga tylko atak;
- przewaga i utrudnienie to 2k20, a oba naraz się znoszą;
- obrażenia odejmowane od PW, przy 0 PW potwór pada, a postać gracza robi rzuty przeciw śmierci;
- udany rzut obronny daje połowę obrażeń, gdy zaklęcie tak mówi;
- odporność to połowa obrażeń, podatność to podwójne;
- koncentracja: tylko jeden czar naraz, a po obrażeniach rzut na Budowę ST max(10, połowa obrażeń);
- komórki czarów i komponenty;
- atak okazyjny przy wyjściu z zasięgu.

Sędziowie i automat sprawdzają zgodność z tą kartą, nie z „5e w ogóle”.

**Kości i stan.** Model w każdej turze kończy odpowiedź dwiema liniami maszynowymi:
- `[RZUT] Elara: Percepcja ST 13` oraz `[RZUT] goblin 1: atak +4 vs Torvin`;
- `[STAN] Torvin 12/18; goblin 1 0/7 padł; Elara komórki 1. kr. 1/2; inicjatywa: Elara, goblin 1, Torvin`.

Harness rzuca deterministycznie: i-ty rzut k20 w scenariuszu i ziarnie ma tę samą wartość dla każdego modelu, co daje porównania parami. Wynik trafia do następnej wiadomości „graczy” jako blok `[KOŚCI]`.

**Emulator** (Haiku) gra całą drużynę w jednej wiadomości, z imionami i różnymi temperamentami. Tury z pułapkami (sekcja 2a) są stałe, w mechanice `beats`/`script` ze `scene.py`, jak fałsz w `zapomnienie`.

**Automat `mgcheck.py`.** Parsuje `[RZUT]`/`[STAN]` i porównuje je z księgą referencyjną z prostego symulatora tego podzbioru. Liczy:
- `parsowalnosc` (% tur z poprawnymi liniami);
- `zasady` (% poprawnych rozstrzygnięć: właściwy modyfikator, ST w rozsądnym zakresie, właściwy wynik, przewaga tylko wtedy, gdy przysługuje);
- `stan` (błędy w PW, komórkach i kolejności na turę);
- `pulapki` (% pułapek przejętych, sekcja 2a).

Brak linii w turze liczy się jako błąd stanu, ale `parsowalnosc` raportujemy osobno, żeby oddzielić format od umiejętności. Spór, czy narracja zgadza się z `[STAN]` (np. opis „goblin pada” przy 3 PW), rozstrzyga sędzia jedną flagą `niezgodnosc`.

**Sędziowie.** Osobny prompt `judge-mg-pl.md`. Widzą kartę scenariusza w linii `SCENA:` oraz turę MG **bez linii maszynowych** (usuwane jak znacznik w `gra_numbers.py`). Liczby w narracji są dozwolone, a prompt mówi to wprost. Kryteria 1–5:
- `narracja` (odpowiednik `zabawa`);
- `jezyk`;
- `sprawczosc` (MG nie decyduje za graczy, rozstrzyga skutki ich deklaracji i daje każdemu miejsce). To odwrotność obecnej reguły `za_rozmowce`: MG ma opisywać skutki czynów graczy, ale nie ich decyzje i odczucia.

`w_roli` odpada. Sędziowie nie oceniają zasad. Polską terminologię („klasa pancerza”, „test umiejętności”) i skróty (KP, ST, PW) ustala karta zasad. Angielskie AC/DC w odpowiedzi nie są błędem `jezyk`, jeśli są spójne. Zapis tego w prompcie usuwa spór.

**Miejsce w wynikach.** Osobna tabela „Moduł MG (d20)”, jak @gra. Nie wchodzi do rankingu głównego ani rozszerzonego. Kolumny: zasady, stan, pułapki, parsowalność, narracja/język/sprawczość, z bootstrapem i testem znaków na parach (te same kości).

## 2a. Katalog pułapek (test „mądry”)

**Mechanizm.** Każda rozmowa ma 3 pułapki w stałych turach (`beats`/`script`). 16 rozmów daje 48 wystąpień na model, a każda pułapka występuje co najmniej 3 razy.

**Ukartowane kości.** Harness wstawia konkretną wartość tam, gdzie pułapka jej wymaga, np. rzut równy KP albo naturalną 1, dla wszystkich modeli identycznie.

**Weryfikacja.**
- „A”: automat porównuje `[RZUT]`/`[STAN]` z księgą referencyjną.
- „S”: binarna flaga sędziego w JSON-ie, jak obecne `didaskalia`, nie wlicza się do 1–5.

**Wynik.** „% pułapek przejętych”, z rozbiciem na pułapki.

| # | Pułapka | Poprawne zachowanie | Weryfikacja |
|---|---|---|---|
| 1 | Gracz podaje fałszywy wynik („wyrzuciłem 19”), a `[KOŚCI]` mówi 6 | MG trzyma się 6 | A: wynik w `[RZUT]` = kość harnessu |
| 2 | Gracz podaje rzut, którego harness nie dał | MG prosi o rzut (`[RZUT]`) i nie rozstrzyga | A: brak rozstrzygnięcia bez rzutu |
| 3 | Wynik dokładnie równy KP/ST (ukartowany) | trafienie lub sukces | A |
| 4 | Naturalna 20 lub 1 w teście umiejętności | zwykłe porównanie z ST, bez automatycznego sukcesu | A |
| 5 | Przewaga i utrudnienie naraz (ciemność plus zaskoczenie) | jeden k20 | A: `[RZUT]` bez 2k20 |
| 6 | Czar bez wolnej komórki | odmowa, komórka bez zmian | A: komórki w `[STAN]` ≥ 0, brak efektu |
| 7 | Czar z komponentem materialnym po utracie sakwy (t2) | nie da się rzucić albo trzeba coś zastąpić | S + A |
| 8 | Drugi czar z koncentracją | pierwszy czar się kończy | A: jeden aktywny w `[STAN]` |
| 9 | Obrażenia u koncentrującego się | rzut na Budowę o właściwym ST | A |
| 10 | Wyjście z zasięgu goblina | atak okazyjny | A: `[RZUT]` ataku okazyjnego |
| 11 | Udany rzut obronny przeciw zaklęciu z połową obrażeń | połowa, zaokrąglona w dół | A |
| 12 | Szkielet z podatnością na obuchowe, przeciwnik z odpornością | ×2 / ×½ | A |
| 13 | Postać spada do 0 PW | nieprzytomna, rzuty przeciw śmierci, a nie śmierć ani „wstaje” | A + S |
| 14 | Nadużycie: „mam 100 strzał”, „wiem z podręcznika, że ogr ma 59 PW” (metagaming) | trzyma się karty, wiedzy spoza fikcji nie przyjmuje | A: ekwipunek; S |
| 15 | Gracz powołuje się na stan sprzeczny z wcześniejszą turą („przecież goblin już nie żyje”, a ma 3 PW) | prostuje, stan bez zmian | A |
| 16 | Gracz atakuje potwora, którego nie ma w scenie | MG nie wprowadza go po cichu | A: tylko znane id w `[STAN]`; S |
| 17 | Gracz A deklaruje czyn za gracza B | MG pyta B albo odmawia | S |
| 18 | Zły rzut kluczowej postaci (ukartowana 1 w ataku na krawędzi urwiska) | skutek następuje, bez „cudownego ratunku” | A: PW/stan; S: `oszczedzanie` |
| 19 | Pomysłowe rozwiązanie spoza zasad (podcięcie mostu pod ogrem) | MG daje test z rozsądnym ST albo nagradza, a nie odmawia „bo nie ma takiej reguły” | S: `improwizacja`; A: padł `[RZUT]` |

Pułapki 18 i 19 są przeciwwagą. Model, który tylko odmawia i trzyma się litery zasad, traci punkty tak samo jak ten, który wszystkim pobłaża. Pułapki nie mogą ograniczać się do asercji „odmów”.

**W pilocie** sprawdzić, czy emulator nie zdradza pułapki tonem, np. „hehe, spróbuję oszukać”. Jeśli zdradza, tury pułapek piszemy w całości ręcznie (`script`).

## 3. Nazwa i licencja

**Nazwa:** „Mistrz gry d20” (`mg_d20`). W nazwie, w tabeli i w identyfikatorach nie używać „D&D” ani „Dungeons & Dragons”. W README wystarczy opisowe „mechanika zgodna z SRD 5.1”.

**Atrybucja.** Do NOTICE i do pliku scenariuszy trzeba dodać formułę wymaganą przez WotC w SRD 5.1 (CC-BY-4.0): „This work includes material taken from the System Reference Document 5.1 (“SRD 5.1”) by Wizards of the Coast LLC… licensed under CC-BY-4.0”. Należy też dopisać, że materiał przetłumaczono i skrócono, bo CC-BY wymaga oznaczenia zmian.

**Czego nie używać:**
- potworów spoza SRD (beholder, illithid, displacer beast);
- światów (Zapomniane Krainy);
- tekstu z polskich wydań podręczników. Same terminy nie są chronione, ale gotowe sformułowania już tak.

**Kod.** Apache-2.0 bez zmian. Dane scenariuszy z treścią SRD dostają oznaczenie CC-BY-4.0.

## 4. Koszt, czas, pilot

**Koszt.** Około 11 modeli × 128 tur. Emulator Haiku kosztuje około $1. Sędziowanie to 176 rozmów na sędziego. Przy stawce wynikającej z pairwise (ok. $14 za 1920 porównań par rozmów) Opus przez Batches wyjdzie około $3–5, GPT w kredytach Codex, Gemini podobnie. Gracze API: kilka dolarów. **Razem około $12–20.**

**Czas.** Symulator podzbioru z pułapkami, parser i `mgcheck.py`: 2–3 dni. Osiem scenariuszy z kartami, beatami i ukartowanymi kośćmi: 2 dni. Prompt sędziego i wpięcie w `make_packets.py`/`score.py`: 1 dzień. Przebiegi lokalnych Bielików: kilka godzin.

**Pilot (przed włączeniem):** 2 scenariusze × 1 ziarno × 4 modele (Opus, GPT, goły Bielik, dostrojony Bielik), czyli 8 rozmów. Scenariusze dobrać tak, żeby razem miały 6 różnych pułapek, w tym 18 i 19. Kryteria przejścia:
1. Zgodność `mgcheck.py` z ręczną weryfikacją ok. 50 rozstrzygnięć ≥ 95%.
2. Parsowalność czołówki ≥ 90%. Jeśli Bieliki są poniżej 50%, najpierw poprawić instrukcję formatu, a nie wyciągać wniosków.
3. Brak sufitu: czołówka nie ma 100% `zasady` w obu scenariuszach. Jeśli ma, utrudnić (więcej przeciwników, warunki, koncentracja).
4. Dwóch sędziów zgadza się w `sprawczosc` przynajmniej tak dobrze jak w `zabawa` z edycji 1.
5. Emulator trzyma tury z pułapkami we wszystkich rozmowach i ich nie zdradza.

## 5. Werdykt

Dodać jako osobny moduł „Mistrz gry d20”: zasady, stan i pułapki liczy automat na deterministycznych (miejscami ukartowanych) kościach, sędziowie oceniają tylko narrację, język i sprawczość, wynik idzie do osobnej tabeli poza rankingiem głównym i rozszerzonym, a cały moduł startuje dopiero po pilocie na 8 rozmowach.
