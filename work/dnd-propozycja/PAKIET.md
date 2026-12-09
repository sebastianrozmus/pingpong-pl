# Propozycja: kategoria testu „D&D” w PingPong-PL edycja 2 – prośba o audyt

## Czym jest PingPong-PL
Polska adaptacja benchmarku PingPong (ocena odgrywania ról). Gracz (oceniany model) odgrywa postać z karty; emulator (Claude Haiku 5.5) gra rozmówcę według sytuacji; sędziowie LLM oceniają każdą turę w skali 1–5 w kryteriach `w_roli` (spójność z postacią), `zabawa` (czy rozmowa jest ciekawa), `jezyk` (polszczyzna). Edycja 1: 11 modeli (Claude, GPT, Bieliki gołe i dostrojone do gry RPG), 8 sytuacji (m.in. `walka`, `otoczenie`, `targ`, `anty_turing`) × 8 postaci, warianty: ogólny i @gra (format gry tekstowej z blokiem `[GRA]` od silnika). Edycja 1.5 w toku (jeden budżet długości, emulator Haiku).

Edycja 2 (przygotowana, nieuruchomiona, `run.py --protocol 2.0`):
- dwie nowe sytuacje po 6 tur: `skecz` (komedia, poważny klient z absurdalnym problemem) i `zapomnienie` (postać pod urokiem niepamięci; częściowo stały przebieg, prawdziwe i fałszywe fakty widzi sędzia w linii `SCENA:`) – razem 80 rozmów na model;
- didaskalia w `*gwiazdkach*` z regułami i automatem `formatcheck.py`;
- ranking główny tylko z trybu ogólnego (8 starych sytuacji) + wynik rozszerzony; @gra osobną tabelą; bootstrap, test znaków z Holmem;
- porównania parami dla czołówki (Bradley–Terry), drugie ziarno emulatora, osobny przebieg sędziów dla miar pobocznych (`humor`, `stan`) niewchodzących do wyniku, plan krzyżowy emulatorów;
- planowane: Gemini jako trzeci sędzia spoza rodzin Claude/GPT, GPT przez czyste API, ocena ludzka na próbce.
Budżet: pairwise Opus ok. $14–26; całość edycji kilkadziesiąt USD.

## Propozycja właściciela
Dodać nową kategorię testu „D&D”: zmierzyć, jak model radzi sobie w klasycznym Dungeons & Dragons. Właściciel pyta, czy to w ogóle dobry pomysł.

Możliwe warianty (do oceny, nie przesądzone):
1. **Model jako Mistrz Gry (DM)**: emulator gra drużynę graczy; harness podaje rzuty kośćmi (np. „rzut k20: 14”) albo gracze je deklarują; model prowadzi scenę: opis, test umiejętności z ST (DC), walka z inicjatywą, KP (AC), PW (HP), rzuty obronne, przewaga/utrudnienie, zaklęcia i komórki czarów. Mierzy narrację + poprawne stosowanie zasad + śledzenie stanu.
2. **Model jako postać gracza/NPC w świecie D&D** (bliżej obecnego formatu PingPonga): odgrywanie klasy/rasy/charakteru (alignment), znajomość konwencji.
3. **Wariant mieszany**: kilka sytuacji D&D w obecnym formacie + osobny „test MG” z automatyczną kontrolą arytmetyki i stanu.

Otwarte kwestie, które widzimy:
- poprawność zasad wymaga weryfikowalnego stanu (deterministyczne rzuty od harnessu, oczekiwany stan PW/komórek widoczny dla sędziego jak `SCENA:` w `zapomnienie`, automat sprawdzający liczby);
- sędziowie LLM mogą słabo znać zasady 5e albo mieszać edycje;
- polska terminologia (oficjalne tłumaczenia: „klasa pancerza”, „rzut obronny”, „test umiejętności”, „punkty wytrzymałości”) vs angielskie skróty;
- licencja: nazwa „Dungeons & Dragons” to znak towarowy Wizards of the Coast; zasady z SRD 5.1 są na CC-BY-4.0 (można używać mechaniki i treści SRD z atrybucją, bez treści spoza SRD, np. konkretnych światów i chronionych potworów) – kategoria pewnie powinna nazywać się opisowo (np. „klasyczne fantasy RPG / sesja d20”) z atrybucją SRD;
- skażenie danymi: modele znają D&D z angielskiego internetu, Bieliki słabiej – czy to mierzy umiejętność czy pamięć;
- jak to wpleść: osobna tabela (jak @gra) czy do wyniku rozszerzonego; ile rozmów i jaki koszt; czy nie dubluje `walka`/`otoczenie`.

## Pytania do recenzenta (po polsku, konkretnie, maks. ok. 900 słów)
1. Czy to dobry pomysł? Co realnie zmierzy, czego obecne sytuacje nie mierzą, i jakie są największe ryzyka (trafność, sędziowie, skażenie, licencja, koszt)?
2. Który wariant (1/2/3 lub inny) i dlaczego. Zaprojektuj go konkretnie: liczba tur i rozmów, rola emulatora, skąd rzuty i stan, co widzi sędzia, kryteria (czy nowe kryterium np. `zasady`/`stan`, czy poboczne jak `humor`), automatyczne kontrole, miejsce w rankingu (główny/rozszerzony/osobna tabela).
3. Nazwa kategorii i sprawa licencji/atrybucji.
4. Koszt i czas (szacunek) oraz minimalny pilot przed włączeniem.
5. Werdykt: dodać / dodać jako osobny moduł / nie dodawać – w jednym zdaniu.
