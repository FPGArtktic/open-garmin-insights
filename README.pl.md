# open-garmin-insights

Samodzielnie hostowana analiza treningu i żywienia na podstawie Twoich własnych
danych z Garmina. Jedna osoba, jeden komputer, jeden plik.

Aplikacja trzyma Twoje aktywności w lokalnej bazie DuckDB, rysuje wykresy,
prowadzi dziennik żywieniowy i dziennik masy ciała, a te same funkcje udostępnia
jako narzędzia MCP, więc Claude albo lokalny model może analizować Twoje dane bez
kopiowania czegokolwiek gdziekolwiek.

**Po polsku i po angielsku. Działa w pełni offline.**

> *Projekt nie jest powiązany z firmą Garmin Ltd., nie jest przez nią wspierany
> ani w żaden sposób z nią związany. Nazwa opisuje to, co aplikacja odczytuje.
> „Garmin” jest znakiem towarowym właściciela. Fitatu jest wyłącznie wzorcem
> funkcjonalnym dla dziennika żywieniowego: nie wzięto z niego kodu, zasobów ani
> interfejsu.*

---

## Stan prac

**Wcześnie. Etapy 1–7 z 9 są zbudowane, poza częściami, które czekają na decyzję (lista niżej); etap 8 wymaga prawdziwego lokalnego modelu do zmierzenia, a etap 9 Windowsa.** Nie ma jeszcze wydania i nic
nie jest opublikowane w PyPI. Synchronizacja z Garmin Connect i wysyłanie plików
aktywności są zbudowane, a na prawdziwych danych działają ekrany: lista aktywności i
jej szczegóły, Regeneracja, dziennik żywieniowy, masa ciała, asystent, Wykresy,
Przegląd, Dane i Ustawienia. Każdy bieg, jazda i trening na wodzie dostaje rodzaj
wyznaczony z tego, co zapisał zegarek, z powodem w jednym zdaniu, a postęp jest
pokazywany osobno dla każdego rodzaju; serie na siłowni i długości basenu nie są
jeszcze zbudowane. Mapa trasy nie jest jeszcze zbudowana. Zewnętrzny klient MCP
może czytać dane i dopisywać do dziennika. Podręcznik użytkownika jest dołączony
do aplikacji i otwiera się na ekranie Pomoc, a audyt otwiera każdy ekran w trybie
offline i zapisuje, że nic nie wychodzi. Synchronizację z Garminem sprawdzono
tylko na zaprogramowanym koncie testowym, nigdy na samym Garminie, a asystenta
tylko na zaprogramowanych punktach dostępu, nigdy na prawdziwym modelu.

Dokąd to zmierza: [docs/roadmap.md](docs/roadmap.md). Jak jest teraz:
[CHANGELOG.md](CHANGELOG.md) i [docs/ai/STATE.md](docs/ai/STATE.md).

## Jak to wygląda

Każdy obrazek poniżej powstaje automatycznie z syntetycznych danych
demonstracyjnych przez [`tests/robot/ui_readme.robot`](tests/robot/ui_readme.robot),
a nie jest robiony ręcznie, więc są odtwarzane za każdym razem, gdy zmieni się
ekran. Nie ma w nich nic prawdziwego: jedyne współrzędne, jakie niosą fikstury,
to 23,5N 12,25E — pusta pustynia — a test się wywala, jeśli cokolwiek innego
trafi do bazy, z której te obrazki powstają.

| | |
|---|---|
| ![Lista aktywności](docs/images/activities-pl.png) | ![Jedna aktywność](docs/images/activity-pl.png) |
| **Aktywności** — wszystko, co wysłane, z filtrem po sporcie. | **Jedna aktywność** — okrążenia, strefy tętna na własnej skali i wykres pokolorowany strefą, w której akurat jest. |
| ![Dziennik żywieniowy](docs/images/nutrition-pl.png) | ![Regeneracja](docs/images/recovery-pl.png) |
| **Dieta** — dzień po posiłkach, na tle celów. Wartość, którą zgadł model, jest oznaczona jako zgadnięta i liczona osobno. | **Regeneracja**, w ciemnym motywie — sen, zmienność rytmu serca i dzienne pomiary wraz z trendami. |
| ![Masa ciała](docs/images/weight-pl.png) | ![Dodawanie produktu](docs/images/nutrition-add-pl.png) |
| **Masa ciała** — jeden dzień może mieć dwie wartości. Pokazywana jest ta wpisana ręcznie, a pod nią to, co zapisała waga; żadna nie pożycza drugiej tkanki tłuszczowej. To jedyny trend bez dobrego kierunku i ekran mówi to wprost. | **Dodawanie produktu** — najpierw własne produkty, potem Open Food Facts po nazwie albo po kodzie kreskowym z opakowania. W trybie offline te dwie kontrolki, które sięgnęłyby do serwisu, po prostu nie istnieją, zamiast się wywalać. |

## Prywatność i jak jest sprawdzana

To jest projekt zbudowany wokół prywatności — twierdzenie, które lepiej
rozpisać niż ogłosić. Konkretnie:

- Nasłuchuje na `127.0.0.1` i nie ma warstwy uwierzytelniania, bo nie ma do
  czego się uwierzytelniać. Test się wywala, jeśli ten adres przestanie być
  adresem pętli zwrotnej.
- Tryb offline nie wykonuje **żadnego** połączenia na zewnątrz. Cały ruch
  wychodzący idzie przez jeden moduł, więc reguła jest egzekwowana w jednym
  miejscu, a nie pamiętana w wielu, a żądanie poza pętlę zwrotną rzuca wyjątek.
- Nie ma konta, serwera, telemetrii ani analityki. Nic nie dzwoni do domu.
- Sekrety nigdy nie trafiają do bazy, do logu, do kopii zapasowej ani do
  eksportu. Test przeszukuje każdy zapisany plik pod ich kątem.
- Kopie zapasowe są szyfrowane AES-256-GCM w konstrukcji STREAM, z kluczem z
  Argon2id w drugim zalecanym zestawie parametrów RFC 9106. Żaden szyfr, skrót
  ani funkcja wyprowadzania klucza nie są tu zaimplementowane własnoręcznie.
- Zrzuty ekranu powyżej powstają z danych syntetycznych, a test się wywala,
  jeśli cokolwiek prawdziwego trafi do bazy, z której powstają.

**Jak sprawdzana jest kryptografia.** Na trzy sposoby, bo każdy odpowiada na
pytanie, na które pozostałe nie odpowiadają: konstrukcja jest testowana od
końca do końca; prymitywy są sprawdzane wobec **opublikowanych odpowiedzi** —
Project Wycheproof dla AES-GCM i RFC 9106 dla Argon2, dołączonych wraz z
pochodzeniem i czytanych offline; a format jest odczytywany przez **drugą
implementację**, napisaną w innym języku z opisu formatu, a nie z kodu, która
musi odzyskać bajty i musi odmówić przy złym haśle, przestawionym bajcie,
podmienionym nagłówku, pliku uciętym w środku ostatniego rekordu oraz pliku,
w którym ostatniego rekordu zwyczajnie nie ma — to dwie różne awarie, bo
pierwszą łapie znacznik samego rekordu, a dopiero druga potrzebuje znacznika
końca z formatu. Dla każdego z tych testów pokazano, że potrafi upaść, gdy
usunie się zachowanie, które opisuje; zmiany, którymi to pokazano, wylicza
[docs/dev/security.md](docs/dev/security.md).

Te trzy sposoby celowo nie są wymienne, a drugi z nich wyjaśnia dlaczego. Drugi
czytnik nie dzieli z tym kodem ani linijki, ale oba środowiska wołają do
AES-GCM OpenSSL-a — zmierzone tutaj jako 4.1.1 wobec 4.1.0 — więc ich zgodność
mówi, że **format** nie jest prywatną umową tego kodu z samym sobą, a o samym
szyfrze nie mówi nic. O szyfrze mówią wyłącznie opublikowane wektory, bo są
odpowiedziami policzonymi przez kogoś innego i nie zależą od tego, która
biblioteka je odtworzy.

**Czego nie twierdzimy.** Nie ma żadnej certyfikacji: ani FIPS 140-3, ani
Common Criteria, żadnego poziomu EAL, żadnej jednostki certyfikującej. Nie było
niezależnego audytu bezpieczeństwa, testów penetracyjnych ani analizy kanałów
bocznych. [`docs/dev/security.md`](docs/dev/security.md) wypisuje aktywa,
zagrożenia, założenia, **to, przed czym jawnie nie bronimy**, oraz dla każdej
reguły linijkę kodu, która ją egzekwuje, i test, który bez niej upada.

## Po co to jest

- **Twoje dane zostają Twoje.** Aktywności, posiłki i masa ciała nigdy nie są
  nigdzie wysyłane. Nie ma konta, nie ma serwera, nie ma telemetrii. Aplikacja
  nasłuchuje na `127.0.0.1` i jest nieosiągalna skądkolwiek indziej. To, co
  wychodzi na zewnątrz, robi to dopiero wtedy, gdy to skonfigurujesz albo
  naciśniesz przycisk: synchronizacja z Garminem, która tylko czyta; wyszukiwanie
  produktu w Open Food Facts, które wysyła kod kreskowy albo wpisane słowa i nic
  poza tym; oraz model asystenta, jeśli nie działa na tym komputerze -- Claude
  albo model pod wpisanym przez Ciebie adresem. Tryb offline wyłącza to
  wszystko i dopuszcza tylko model na tym komputerze.
- **Działa bez internetu.** Tryb offline nie nawiązuje żadnych połączeń
  wychodzących: pliki FIT na wejściu, lokalny model dla asystenta i
  zaimportowana baza Open Food Facts dla produktów.
- **Odpowiada na pytania, zamiast pokazywać kokpity.** Pytasz asystenta po
  polsku albo po angielsku, a on odpowiada na podstawie narzędzi, podając zakres
  dat i użytą miarę.

## Zbudowane i jeszcze nie

| | Zbudowane | Jeszcze nie |
|---|---|---|
| Aktywności | lista i szczegóły, wykresy, strefy tętna | mapa trasy i film z trasy, które czekają na decyzję o bibliotece map |
| Analiza treningu | typ sesji rozpoznawany z danych, z powodem; postęp **osobno dla każdego typu** — wybieganie i sprinty to nie jest jedna linia; tempo skorygowane o nachylenie obok tempa biegu na zewnątrz | serie na siłowni i długości basenu, które czekają na decyzję; miara postępu dla wiosłowania |
| Żywienie | dziennik wzorowany na Fitatu, przepisy, cele, woda, Open Food Facts w sieci i z zaimportowanego pliku | licznik postu, który czeka na decyzję; odczyt posiłku ze zdjęcia (etap 8) |
| Masa ciała | dziennik i trend | |
| Wykresy | kreator z zapisywanymi układami | zaznaczanie zakresu i odczyt jego średnich, które czeka na właściciela |
| Asystent | Claude albo lokalny model przez punkt końcowy zgodny z OpenAI | zmierzone wyniki modeli lokalnych (niżej) |
| Kopia zapasowa | szyfrowana, przyjazna folderom w chmurze, plus zwykły eksport do CSV i JSON | |
| Import z zegarka | z podmontowanego folderu, tylko do odczytu | bezpośrednia rozmowa z zegarkiem, która najpierw wymaga decyzji |
| Pomoc i podręcznik | dołączone, offline, w obu językach | rozdział o mapie, razem z mapą |

### Modele lokalne

Aplikacja hostowana samodzielnie, której asystent wymaga płatnego API, jest
hostowana samodzielnie tylko w połowie. Dlatego modele lokalne są mierzone, a
wyniki publikowane tutaj: które poprawnie wywołują narzędzia i co
każdy z nich robi źle. Na początek **Gemma 4 E4B**, której karta modelu obiecuje
natywne wywoływanie funkcji, **Bielik 4.5B v3.0 Instruct** — model polski, skoro
połowa interfejsu jest po polsku, a asystent odpowiada w języku, którego właśnie
używasz — oraz **BitNet b1.58** jako dolna granica, dla komputera bez karty
graficznej i z małą ilością pamięci.

Mierzone jest wywoływanie narzędzi, a nie płynność: każda zasada, która ma tu
znaczenie, jest wymuszona w kontrakcie narzędzia, więc model, który pięknie pisze
i nie potrafi wywołać narzędzia, trafi do tabeli jako nieprzechodzący testu.

Sama aplikacja nic od żadnego z nich nie potrzebuje: rozmawia z punktem końcowym
zgodnym z OpenAI, więc środowisko uruchomieniowe wybierasz Ty. Sprawdzian to
`tests/robot/llm.robot`: pięć pytań w każdym języku, oceniane po wywołanych
narzędziach, zapisanych wierszach i podanych liczbach, nigdy po sformułowaniach.

| Model | Rozmiar | Punkt końcowy | Wywoływanie narzędzi | Co zrobił źle |
|---|---|---|---|---|
| BitNet b1.58 | | | jeszcze nie zmierzono | |
| Gemma 4 E4B | | | jeszcze nie zmierzono | |
| Bielik-4.5B-v3.0-Instruct | | | jeszcze nie zmierzono | |
| gpt-oss 20B, większy model dla porównania | 20B; eksperci MXFP4, reszta BF16; 13,8 GB | llama-server (llama.cpp, kompilacja 12190), tylko procesor, 6 wątków, szablon czatu gpt-oss opublikowany dla 120B | działa: 9 z 10 | Zapisał płatki owsiane dwa razy — najpierw pod 12 sierpnia 2023, datą, której nikt nie podał, potem pod dzisiejszą — i zgłosił tylko drugi wpis. W poprzednim uruchomieniu zgadł posiłek nr 1 jako „kolację” zamiast odczytać identyfikator z `nutrition_day`: myli się mniej więcej w jednym przypadku na uruchomienie, nie zawsze w tym samym. |
| Llama 3.1 8B Instruct, spoza listy, zmierzony, bo był pod ręką | 8B; Q4_K_M; 4,9 GB | to samo | nie działa: 3 z 10 | W czterech przypadkach wpisał pythonowe `None` do JSON-a wywołania narzędzia; to nie jest JSON, środowisko nie mogło go odczytać i czat skończył się błędem 502. Wysyła liczby jako tekst i wstawia nazwę narzędzia tam, gdzie powinien być identyfikator (`"search_food"` jako produkt), co aplikacja odrzuca. Zapisał porcję w dzienniku, gdy pytanie dotyczyło tylko jej kaloryczności. Szukał po polsku słów, których produkt nie zawiera, i odpowiedział, że go nie ma, nie próbując ponownie. |

Zmierzone 23.12.2026, oba wiersze na commicie `56c057a` (zasady asystenta w
wersji 2), bez karty graficznej. Każdy wiersz to **jedno uruchomienie** przy
domyślnej temperaturze środowiska — aplikacja żadnej nie wysyła — więc wyniki
zmieniają się między uruchomieniami: Llama 3.1 8B uzyskała 4 i 6 z 10 w dwóch
wcześniejszych uruchomieniach, na aplikacji sprzed ostatniej poprawki
wyszukiwania i ocenianych sprawdzianami, które były jeszcze poprawiane.

Pomiar znalazł też błędy po tej stronie, wszystkie poprawione przed ostatnimi
uruchomieniami. W aplikacji: wyszukiwanie marki razem z nazwą albo z
interpunkcją nic nie znajdowało, zasady pozwalały na szacunek, o który nikt nie
prosił, a `log_food_estimate` nie mówiło, skąd wziąć identyfikator posiłku.
gpt-oss poprawiał się z 5 na 7 i na 9 z 10, w miarę jak je naprawiano. W samych
sprawdzianach: kolacja była brana za obiad, `"1"` porównywano z `1`, odpowiedź
bez żadnej liczby przechodziła, a zwięzła odpowiedź po angielsku była oceniana
jako nie po angielsku.

Ustawienia nadal oznaczają każdy model jako niesprawdzony. Punkt końcowy podaje
model pod nazwą, jaką mu nadano — tutaj `llama3.1-8b`, w Ollamie `llama3.1:8b` —
więc aplikacja nie rozpozna po nazwie, który wiersz do niego należy.

## Instalacja

Nic nie jest jeszcze opublikowane, więc nie ma czego instalować. Gdy będzie,
drogi będą dokładnie dwie i żadnej więcej: `uv tool install
open-garmin-insights` albo jeden pobrany plik na system operacyjny, który nie
potrzebuje Pythona.

**Windows i Linux.** macOS nie jest wspierany, bo nie ma tu jak go przetestować.

### Instalacja bez połączenia z internetem

Najprostszy jest gotowy plik: nie potrzebuje Pythona ani sieci, więc wystarczy
go skopiować. Do instalacji przez `uv` przygotuj folder plików wheel na
komputerze z internetem **z tym samym systemem operacyjnym**, w folderze ze
źródłami (po zbudowaniu frontendu, jak w części „Uruchomienie ze źródeł”):

```sh
uv build --wheel --out-dir wheels
uv export --format requirements.txt --no-dev --no-hashes --no-emit-project -o requirements.txt
uvx --python 3.13 pip download -r requirements.txt -d wheels --only-binary=:all:
```

Skopiuj `wheels/` na komputer bez internetu i zainstaluj tylko z niego:

```sh
uv tool install --no-index --find-links wheels --python 3.13 open-garmin-insights
```

Komputer bez internetu potrzebuje samego `uv` i już zainstalowanego Pythona 3.13,
bo bez sieci `uv` nie pobierze interpretera; `--python` w obu poleceniach musi
wskazywać tę samą wersję. Sprawdzone na Linuksie 2026-12-23 w przestrzeni
sieciowej bez żadnej sieci: 57 plików wheel, 57 MB, instalacja, start z
`--offline`, działający interfejs i podręcznik. **Na Windowsie jeszcze
niesprawdzone.** Folder przygotuj na tym systemie, dla którego jest:
`pip download` ocenia znaczniki platformy według komputera, na którym działa,
więc folder zrobiony na Linuksie nie ma tego, czego potrzebuje Windows.

## Uruchomienie ze źródeł

```sh
git clone https://github.com/FPGArtktic/open-garmin-insights
cd open-garmin-insights
uv sync
npm --prefix frontend install
npm --prefix frontend run build
uv run open-garmin-insights
```

Dodaj `--offline`, aby wystartować w trybie offline. Przeglądarka otworzy się na
`127.0.0.1`.

## Dokumentacja

Spis treści: [docs/index.md](docs/index.md).

- Użytkownicy: [polski](docs/user/pl/index.md) · [English](docs/user/en/index.md)
- Programiści i agenci: [AGENTS.md](AGENTS.md),
  [CONTRIBUTING.md](CONTRIBUTING.md),
  [architektura](docs/dev/architecture.md), [baza danych](docs/dev/database.md),
  [API](docs/dev/api.md), [testy](docs/dev/testing.md),
  [system projektowy](docs/dev/design-system.md), [wydanie](docs/dev/release.md)
- Decyzje: [docs/adr/](docs/adr/)

Dokumentacja techniczna jest po angielsku; podręcznik użytkownika w obu
językach.

## Licencja i podziękowania

GPL-3.0-or-later. Zobacz [LICENSE](LICENSE).

Dane o produktach z [Open Food Facts](https://world.openfoodfacts.org/), na
licencji ODbL. Kafelki map © OpenStreetMap contributors.

Autor: [Mateusz Okulanis](https://github.com/FPGArtktic) <FPGArtktic@outlook.com>.
