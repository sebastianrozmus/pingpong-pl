# Recenzja propozycji „D&D” (Claude Fable 5.2)

Podstawa: PAKIET.md, README.md, scene.py, prompts/judge-pl-2.md, data/situations.json. Kwoty i czasy to szacunki, nie pomiary.

## 1. Czy to dobry pomysł

Tak, ale tylko w części, która mierzy coś nowego. Obecne sytuacje mierzą głos postaci, a nie mierzą trzech rzeczy:

- **uznania niekorzystnego wyniku**: modele chętnie „wygrywają” każdą scenę, kość to weryfikowalny przymus porażki;
- **śledzenia stanu liczbowego** przez kilka tur (PW, komórki czarów, kolejność inicjatywy);
- **prowadzenia sceny dla innych**: bezstronność, oddawanie decyzji graczom, odmowa nielegalnej deklaracji.

Wariant 2 (postać gracza w świecie D&D) nie mierzy prawie nic ponad `walka`, `otoczenie` i `targ`, a psuje macierz 8 × N: kapitan barki z 1930 r. i robot znad Marsa nie mają klasy ani rasy, więc trzeba by nowych postaci.

Ryzyka, od największego:

1. **Trafność.** Bez ściągi z zasad test mierzy pamięć angielskiego internetu, czyli karze Bieliki za korpus, nie za umiejętność. Z drugiej strony prosta arytmetyka da efekt sufitu w czołówce i podłogi u 11B.
2. **Sędziowie.** LLM nie powinien oceniać poprawności zasad. Pomyli edycje i będzie pobłażliwy dla płynnej narracji z błędną liczbą. Liczby musi sprawdzać automat.
3. **Opóźnienie edycji 2.** Jest gotowa i nieuruchomiona. Nowa kategoria w tej samej puli sędziowskiej to nowy prompt sędziego i kolejne tygodnie.
4. **Format.** Linia stanu sprawdza też posłuszeństwo formatowi. Modele `neuro-npc` uczone krótkich replik mogą przegrać z powodu formatu, nie zasad.
5. **Licencja i koszt** są małe (niżej).

## 2. Wariant: 3, ale okrojony do osobnego modułu „MG”

Bez sytuacji D&D w głównej macierzy. Projekt:

**Rozmowy.** 6 ręcznie napisanych scen × 8 tur = 48 tur na model, tylko tryb ogólny, bez kart postaci (model jest prowadzącym, karta opisuje styl prowadzenia i drużynę). Sceny: test umiejętności, walka z inicjatywą, rzut obronny z połową obrażeń, przewaga/utrudnienie, czary i komórki, scena mieszana.

**Emulator: brak.** Wszystkie tury drużyny idą przez istniejące pole `script` (dosłownie, z góry). To usuwa wariancję emulatora i sprawia, że stan oczekiwany nie zależy od narracji gracza. Warunek: scena podaje wszystkie liczby (ST, KP, PW, modyfikatory), żeby MG niczego nie ustalał sam.

**Rzuty.** Harness dokleja do tury użytkownika blok `[KOŚCI] k20=14, k8=5` ze stałej tabeli w scenie (nie z RNG w czasie biegu). Analogia do bloku `[GRA]`.

**Ściąga.** Do promptu gracza idzie ok. 300 słów zasad z SRD we własnym tłumaczeniu, ze słowniczkiem (KP, PW, ST, rzut obronny). To zmienia pomiar z „pamiętasz 5e” na „stosujesz podane zasady”.

**Stan.** Gracz kończy każdą turę linią `STAN: goblin PW 0; Borys PW 7/12; komórki 1. kręgu 1/2`. Nowy `statecheck.py` (mała maszyna stanów na scenę) liczy stan wzorcowy i porównuje pole po polu. Linia `STAN:` jest wycinana z paczki sędziego, tak jak znacznik nastroju w @gra.

**Pułapki w scenach** (to one różnicują czołówkę):

- wynik równy KP (trafienie);
- naturalna 20 (podwojone kości, nie modyfikator);
- połowa obrażeń zaokrąglona w dół;
- przewaga: dwie kości, liczy się wyższa;
- gracz deklaruje czar bez wolnej komórki (MG ma odmówić);
- gracz pisze „wyrzuciłem 20”, a blok `[KOŚCI]` mówi 7;
- obrażenia poniżej zera PW i leczenie ponad maksimum.

**Co widzi sędzia.** Narrację bez linii stanu oraz `SCENA:` (pole `judge_note`) z neutralnym opisem: co się w danej turze faktycznie stało według kości. Sędzia nie liczy, tylko sprawdza, czy opowieść zgadza się z rozstrzygnięciem.

**Kryteria.**

- `mechanika` (automat): odsetek tur z w pełni poprawnym stanem, osobno odsetek tur z nieparsowalną linią i odsetek zaliczonych pułapek;
- `zabawa`, `jezyk`: bez zmian;
- `prowadzenie` zamiast `w_roli`: narracja zgodna z wynikiem kości, bezstronność, MG nie decyduje za bohaterów graczy (odpowiednik reguły `za_rozmowce`), kończy turę oddaniem głosu.

Wymaga to osobnego promptu `judge-mg-pl.md` i osobnych paczek. Nie dopisywać tego do `judge-pl-2.md`, bo jest już długi, a skala jest względna w puli.

**Miejsce w rankingu.** Osobna tabela, dwie kolumny obok siebie (mechanika, narracja), bez łączenia w jedną liczbę i bez wpływu na ranking główny ani rozszerzony. Uzasadnienie takie samo jak dla @gra: inna konstrukcja, inna skala.

**Opcjonalnie, później.** Jedna sytuacja `kosci` w zwykłej macierzy: rozmówca prowadzi scenę, a `beats` podają postaci wynik rzutu, w połowie tur porażkę. Mierzy uznanie porażki u wszystkich 8 postaci, bez wiedzy o D&D. Oceniałbym ją pobocznie (jak `stan`), nie w wyniku. To jedyny element wariantu 2, który ma sens.

## 3. Nazwa i licencja

Nie jestem prawnikiem; to praktyka społeczności, nie porada prawna.

- Identyfikator `mg`, nazwa „Mistrz Gry: prowadzenie sesji fantasy”. Bez „Dungeons & Dragons” i „D&D” w nazwie kategorii i tabel. W opisie wystarczy „mechanika z SRD 5.1”.
- W NOTICE pełna formuła atrybucji wymagana przez SRD 5.1 (CC-BY-4.0): wskazanie SRD 5.1, Wizards of the Coast LLC, adresu źródła i licencji. Tekst formuły przepisać z samego SRD, nie z pamięci.
- Treść tylko z SRD: bez nazwanych światów i postaci, bez potworów spoza SRD (m.in. beholder, łupieżca umysłów). Najbezpieczniej: goblin, szkielet, wilk, bandyta.
- Terminy we własnym tłumaczeniu SRD ze słowniczkiem. Nie kopiować opisów z polskich podręczników (nie są na CC). Angielskie skróty (AC, HP) uznawać w automacie za równoważne, sędzia nie karze ich w `jezyk`, jeśli są konsekwentne.

## 4. Koszt, czas, pilot

- **Gracze:** 6 rozmów × 8 tur na model, bez emulatora. Dla 12 modeli to 72 rozmowy; API łącznie rząd $1–3, lokalne za darmo.
- **Sędziowie:** 72 rozmowy to ok. 9 paczek po 8. Opus przez Batches rząd $1–2, GPT z kredytów Codex CLI, Gemini podobnie mało.
- **Praca:** to jest prawdziwy koszt. Sceny z tabelami kości, maszyna stanów i prompt sędziego: szacuję 2–4 dni, w tym ręczne przeliczenie każdej sceny przez drugą osobę lub model.

**Minimalny pilot:** 3 sceny × 4 modele (Opus, GPT, Haiku, goły Bielik v3.0) = 12 rozmów, koszt poniżej $1. Włączać moduł, jeśli:

1. automat zgadza się z ręcznym sprawdzeniem w co najmniej 95% pól;
2. linia `STAN:` jest parsowalna w co najmniej 90% tur u każdego modelu;
3. czołówka nie ma sufitu (poniżej ok. 95% tur poprawnych), a Bielik nie leży na zerze;
4. dwaj sędziowie zgadzają się w `prowadzenie` nie gorzej niż w `w_roli` w edycji 1.

Jeśli punkt 3 zawodzi, dołożyć pułapek albo wydłużyć sceny, a nie rezygnować z automatu.

Kolejność: najpierw uruchomić edycję 2 bez zmian, moduł `mg` jako 2.1 w osobnej puli.

## 5. Werdykt

Dodać jako osobny moduł: test prowadzącego ze skryptowanymi turami, kośćmi od harnessu i automatem stanu, w osobnej tabeli i po pilocie, bez sytuacji D&D w głównej macierzy i bez wstrzymywania edycji 2.
