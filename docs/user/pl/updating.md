# Aktualizacja

Nowa wersja zastępuje program i zachowuje Twoje dane. Aktywności, dziennik, masa
ciała i ustawienia są w osobnym folderze (zobacz
[Twoja prywatność](privacy.md#gdzie-są-twoje-pliki)), więc wymiana programu
nigdy ich nie dotyka.

> **Wersja 0.1.0 jest pierwszym wydaniem**, więc na razie nie ma z czego
> aktualizować. Projektu nie ma też w PyPI, więc „Polecenie” poniżej jeszcze nie
> działa.

Aplikacja nigdy sama nie sprawdza, czy jest nowa wersja, i nigdy sama się nie
aktualizuje. To Ty decydujesz kiedy.

## Przed aktualizacją

1. Zatrzymaj aplikację: wybierz **Zakończ** na dole menu po lewej stronie i
   potwierdź.

   *Strona informuje, że aplikacja została zatrzymana.*

2. Jeśli chcesz mieć własnoręcznie zrobioną kopię danych sprzed aktualizacji,
   najpierw zapisz kopię zapasową, tak jak opisuje rozdział
   [Kopia zapasowa i przywracanie danych](backup.md#zapisywanie-kopii). Nowa
   wersja sama też ją zapisuje, gdy jest to potrzebne, co wyjaśniono niżej, więc
   ten krok nie jest obowiązkowy.

## Gotowy plik

1. Pobierz nowy plik ze strony Releases projektu, tak samo jak za pierwszym
   razem.
2. Zastąp nim stary plik albo zatrzymaj oba i od teraz używaj nowego.
   Na Linuksie najpierw pozwól nowemu plikowi się uruchamiać, tak samo jak za
   pierwszym razem ([Instalacja aplikacji](installation.md#sposób-1-gotowy-plik)).
3. Kliknij dwukrotnie nowy plik.

   *Przeglądarka otwiera się na tych samych danych co wcześniej.*

## Polecenie

Jeśli instalowałeś przez `uv tool install`, wpisz w terminalu:

```
uv tool upgrade open-garmin-insights
```

Potem uruchom aplikację jak zwykle:

```
open-garmin-insights
```

Jeśli uruchamiasz ją przez `uvx open-garmin-insights`, poproś o najnowszą wersję,
dopisując `@latest`:

```
uvx open-garmin-insights@latest
```

## Co się dzieje przy pierwszym uruchomieniu nowej wersji

Nowa wersja czasem musi zmienić układ danych w bazie. Gdy tak jest, **najpierw
zapisuje kopię zapasową**, zanim cokolwiek zmieni, do Twojego folderu kopii
zapasowych. Jej nazwa kończy się na `before-migration` i liczbę, na przykład
`open-garmin-insights-20270105-0930-before-migration-3.ogibackup`.

Ta kopia nie ma hasła, bo podczas uruchamiania aplikacji nie ma nikogo, kto by
je wpisał. Jeśli Twój folder kopii zapasowych jest kopiowany do internetu przez
OneDrive, Dropbox albo podobny program, kopia trafia zamiast tego do własnego
folderu danych aplikacji, żeby niezabezpieczona kopia Twoich danych nigdy nie
została wysłana.

Jeśli tej kopii nie da się zapisać, nowa wersja niczego nie zmienia i się nie
uruchamia; dziennik zdarzeń mówi dlaczego (zobacz
[Gdy coś nie działa](troubleshooting.md#gdzie-jest-dziennik-zdarzeń)).

## Powrót do starszej wersji

Gdy nowsza wersja zmieni już bazę, **starsza wersja odmawia jej otwarcia**. Nie
uruchamia się, a w jej dzienniku zdarzeń jest informacja, że baza jest nowsza,
niż ta wersja rozumie. To celowe: starszy program zapisujący w układzie, którego
nie zna, po cichu uszkodziłby Twoje dane.

Drogą powrotu jest kopia, którą nowsza wersja zapisała, zanim cokolwiek
zmieniła. Przywrócenie jej w starszej wersji wymaga, żeby ta starsza wersja
wystartowała na pustym folderze danych, co dziś oznacza samodzielne przeniesienie
pliku bazy poza folder danych. Jeśli nie wiesz jak, bezpieczniej jest dalej
używać nowszej wersji i poprosić o pomoc (zobacz
[Gdy coś nie działa](troubleshooting.md#prośba-o-pomoc)).
