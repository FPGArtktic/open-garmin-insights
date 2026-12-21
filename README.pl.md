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
> „Garmin" jest znakiem towarowym właściciela. Fitatu jest wyłącznie wzorcem
> funkcjonalnym dla dziennika żywieniowego: nie wzięto z niego kodu, zasobów ani
> interfejsu.*

---

## Stan prac

**Wcześnie. Etap 2 z 9.** Nie ma jeszcze wydania i nic nie jest opublikowane w
PyPI. Pięć ekranów działa na prawdziwych danych: wysyłanie plików aktywności,
lista aktywności i jej szczegóły, Regeneracja, dziennik żywieniowy, Dane i
Ustawienia. Synchronizacja z Garminem, mapa trasy, wykresy i asystent nie są
jeszcze zbudowane.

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

## Po co to jest

- **Twoje dane zostają Twoje.** Nic nie jest wysyłane. Nie ma konta, nie ma
  serwera, nie ma telemetrii. Aplikacja nasłuchuje na `127.0.0.1` i jest
  nieosiągalna skądkolwiek indziej.
- **Działa bez internetu.** Tryb offline nie nawiązuje żadnych połączeń
  wychodzących: pliki FIT na wejściu, lokalny model dla asystenta i
  zaimportowana baza Open Food Facts dla produktów.
- **Odpowiada na pytania, zamiast pokazywać kokpity.** Pytasz asystenta po
  polsku albo po angielsku, a on odpowiada na podstawie narzędzi, podając zakres
  dat i użytą miarę.

## W planach

| | |
|---|---|
| Aktywności | lista i szczegóły, z mapą trasy i filmem do eksportu |
| Analiza treningu | typ sesji rozpoznawany z danych i trendy postępu **osobno dla każdego typu** — wybieganie i sprinty to nie jest jedna linia |
| Żywienie | dziennik wzorowany na Fitatu, przepisy, cele, woda, Open Food Facts |
| Masa ciała | dziennik i trend |
| Wykresy | kreator z zapisywanymi układami |
| Asystent | Claude albo lokalny model przez punkt końcowy zgodny z OpenAI |
| Kopia zapasowa | szyfrowana, przyjazna folderom w chmurze, plus zwykły eksport do CSV i JSON |
| Import z zegarka | z podmontowanego folderu, tylko do odczytu |

### Modele lokalne

Aplikacja hostowana samodzielnie, której asystent wymaga płatnego API, jest
hostowana samodzielnie tylko w połowie. Dlatego małe modele lokalne zostaną
zmierzone, a wyniki opublikowane tutaj: które poprawnie wywołują narzędzia i co
każdy z nich robi źle. Na początek **Gemma 4 E4B**, której karta modelu obiecuje
natywne wywoływanie funkcji, **Bielik 4.5B v3.0 Instruct** — model polski, skoro
połowa interfejsu jest po polsku, a asystent odpowiada w języku, którego właśnie
używasz — oraz **BitNet b1.58** jako dolna granica, dla komputera bez karty
graficznej i z małą ilością pamięci.

Mierzone jest wywoływanie narzędzi, a nie płynność: każda zasada, która ma tu
znaczenie, jest wymuszona w kontrakcie narzędzia, więc model, który pięknie pisze
i nie potrafi wywołać narzędzia, trafi do tabeli jako nieprzechodzący testu.

Sama aplikacja nic od żadnego z nich nie potrzebuje: rozmawia z punktem końcowym
zgodnym z OpenAI, więc środowisko uruchomieniowe wybierasz Ty. Tabela pojawi się
razem z asystentem.

## Instalacja

Nic nie jest jeszcze opublikowane, więc nie ma czego instalować. Gdy będzie,
drogi będą dokładnie dwie i żadnej więcej: `uv tool install
open-garmin-insights` albo jeden pobrany plik na system operacyjny, który nie
potrzebuje Pythona.

**Windows i Linux.** macOS nie jest wspierany, bo nie ma tu jak go przetestować.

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
