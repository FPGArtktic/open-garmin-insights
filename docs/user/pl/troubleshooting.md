# Gdy coś nie działa

Zacznij od dziennika zdarzeń: to w nim aplikacja zapisuje, co zrobiła i dlaczego
coś się nie udało. Na większość poniższych problemów odpowiada jedno zdanie
zapisane właśnie tam.

## Gdzie jest dziennik zdarzeń

**Dziennik zdarzeń** (po angielsku *log*) to zwykły plik tekstowy, który
aplikacja zapisuje podczas działania. Nazywa się `open-garmin-insights.log` i
leży w folderze z Twoimi danymi:

- Windows: `C:\Users\<Ty>\AppData\Local\open-garmin-insights\`
- Linux: `~/.local/share/open-garmin-insights/`

Otwórz go dowolnym edytorem tekstu, na przykład Notatnikiem. Najnowsze wiersze
są na dole. Gdy plik przekroczy około 2 MB, dostaje na końcu nazwy `.1` i
zaczyna się nowy, a trzy wcześniejsze pliki też są zachowywane.

Na Windowsie dziennik zdarzeń to jedyne miejsce, w którym można to sprawdzić,
bo aplikacja nie ma okna. Na Linuksie, jeśli uruchomiłeś ją z terminala, te same
wiersze pojawiają się też tam.

**Co jest w dzienniku zdarzeń.** Twoje hasło do Garmina nigdy do niego nie
trafia; sprawdza to test. Są w nim natomiast nazwy folderów na Twoim komputerze,
zwykle zawierające nazwę użytkownika, oraz nazwy wgranych plików. Przeczytaj go,
zanim komuś go wyślesz.

## Przeglądarka się nie otwiera

Aplikacja najpewniej i tak działa. Otwórz przeglądarkę samodzielnie i wejdź na
adres:

```
http://127.0.0.1:8777/
```

Jeśli przy uruchamianiu aplikacji ten adres był zajęty przez inny program,
wybrała ona następny wolny; dziennik zdarzeń podaje, którego użyła, w wierszu
zawierającym `listening on`. Zobacz też
[Pierwsze uruchomienie](first-start.md#jeśli-adres-jest-już-zajęty).

## Uruchomiłem ją dwa razy

Nic się nie stało. Z Twoich danych może naraz korzystać tylko jedna kopia, więc
druga się nie uruchamia: znajduje kopię, która już działa, i otwiera na niej
przeglądarkę. Na Windowsie, gdzie aplikacja nie ma okna, ponowne dwukrotne
kliknięcie to szybki sposób, żeby odzyskać stronę po zamknięciu karty.

## Zatrzymuje się zaraz po uruchomieniu

Na Windowsie wygląda to tak, jakby nic się nie działo. Ostatnie wiersze
dziennika zdarzeń mówią dlaczego. Oto powody, które może podać:

- **Folder danych leży w OneDrive, Dropboxie albo podobnym folderze.** Zobacz
  [Pierwsze uruchomienie](first-start.md#jeśli-odmawia-uruchomienia-i-wspomina-o-onedrive-albo-dropboxie).
- **Baza jest nowsza, niż ta wersja rozumie.** Na tych danych była używana
  nowsza wersja; starsza nie może ich otworzyć. Zobacz
  [Aktualizacja](updating.md#powrót-do-starszej-wersji).
- **Przed aktualizacją trzeba było zapisać kopię zapasową i się nie udało.**
  Zwykle dysk jest pełny albo do folderu kopii nie da się zapisać. Nic nie
  zostało zmienione. Zwolnij trochę miejsca albo wybierz inny folder kopii w
  [Ustawieniach](settings.md#gdzie-trafiają-kopie-zapasowe) i uruchom aplikację
  ponownie.
- **Nie udało się otworzyć bazy.** Zwykle coś innego niż ta aplikacja ma
  otwarty plik bazy, na przykład program do kopii zapasowych, który go właśnie
  kopiuje: zamknij go albo poczekaj, aż skończy, i uruchom aplikację ponownie.
  Jeśli nic innego go nie otwiera, sam plik może być uszkodzony; ten sam wiersz
  dziennika zdarzeń przytacza słowa samej bazy, które mówią, o który przypadek
  chodzi.

## Garmin przestał się synchronizować

Zobacz [Podłączenie konta Garmin](garmin.md#gdy-coś-pójdzie-nie-tak). Reszta
aplikacji działa dalej, gdy Garmin nie działa, a wgrywanie plików z zegarka jest
zawsze drugą drogą.

## Plik z zegarka nie został zaimportowany

Po wysłaniu każdy plik dostaje własny wynik, a każdy wynik jest wyjaśniony w
rozdziale [Wysyłanie plików z zegarka](upload.md#co-oznacza-każdy-wynik). Plik,
który już był zaimportowany, jest oznaczany jako duplikat i niczego nie zmienia
poza dodaniem serii albo długości basenu, których starsza wersja nie zapisała,
więc dwukrotne wysłanie tego samego pliku nic nie psuje.

## Kopia zapasowa się nie otwiera

Aplikacja odróżnia złe hasło od uszkodzonego pliku wszędzie, gdzie to możliwe, i
mówi, który to przypadek. Zobacz
[Kopia zapasowa i przywracanie danych](backup.md#przywracanie-kopii).

## Asystent nie odpowiada

Zobacz [Ustawienia](settings.md#gdy-nic-nie-odpowiada). Cała reszta aplikacji
działa bez asystenta.

## Prośba o pomoc

Problemy zgłasza się na stronie projektu w serwisie GitHub, w zakładce
**Issues**. Podaj:

1. Wersję, której używasz. Jest w [Ustawieniach](settings.md#o-aplikacji), w
   ostatnim panelu.
2. Swój system operacyjny: Windows albo Linux, i jego wersję.
3. Co zrobiłeś, czego się spodziewałeś i co stało się zamiast tego.
4. Ostatnie wiersze dziennika zdarzeń, jeśli mówią coś o problemie. Najpierw je
   przeczytaj, tak jak opisano wyżej.

Nigdy nie dołączaj hasła do Garmina, pliku kopii zapasowej ani eksportu: są w
nich Twoje dane, a nikt ich nie potrzebuje, żeby Ci pomóc.
