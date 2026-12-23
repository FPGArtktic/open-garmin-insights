# Eksport wszystkiego do CSV albo JSON

Twoje dane należą do Ciebie i nigdy nie powinny utknąć w tej aplikacji. Ten
rozdział jest o zwykłym eksporcie: jednym pliku, który otworzysz w arkuszu
kalkulacyjnym albo odczytasz skryptem, zawierającym wszystko, co aplikacja o
Tobie wie.

> **To nie jest kopia zapasowa.** Z tych plików nie da się przywrócić danych.
> Jeśli chcesz móc je odtworzyć — po zmianie komputera albo po pomyłce —
> potrzebujesz [kopii zapasowej](backup.md).

## Co dostajesz

Jeden plik **ZIP**. ZIP to jeden plik, w którym siedzi kilka innych plików;
Windows i Linux otwierają go podwójnym kliknięciem i nie trzeba niczego
doinstalowywać.

W środku jest po jednym pliku na tabelę — osobny dla aktywności, osobny dla okrążeń,
osobny dla posiłków i tak dalej — oraz `README.txt`, w którym wypisane jest, co
tam jest i co oznacza każda liczba.

Katalog produktów, jeśli go zaimportowano, nie jest dołączany. To publiczna
baza, którą można ponownie pobrać z Open Food Facts, a nie Twoje dane.

Wybierasz format:

| Format | Czym otworzyć | Do czego |
|---|---|---|
| **CSV** | arkusz kalkulacyjny, na przykład Excel albo LibreOffice Calc | żeby samemu popatrzeć na liczby |
| **JSON** | program albo skrypt | żeby przekazać dane czemuś innemu |

Jeśli nie wiesz, wybierz CSV.

## Zanim to zrobisz: ten plik nie jest chroniony

**Plik nie jest zaszyfrowany.** To nie przeoczenie. Cały sens CSV i JSON polega
na tym, że otworzy je dowolny program, a plik, który otworzy dowolny program,
przeczyta też dowolna *osoba*. Nie ma na nim hasła i aplikacja go nie proponuje.

Co w nim jest:

- Wszystko, co jest w bazie, w czytelnej postaci.
- **Twoje dokładne pozycje GPS** — w tym te, w których Twoje aktywności się
  zaczynają i kończą, czyli u większości ludzi pod ich własnymi drzwiami.

Gdy plik już powstanie, jest zwykłym Twoim plikiem. Gdzie go trzymasz, komu go
wyślesz i co zrobi z nim Twój dysk w chmurze, zależy od Ciebie i aplikacja nie
pomoże Ci w żadnej z tych rzeczy.

Aplikacja prosi o potwierdzenie, zanim cokolwiek zapisze, a to samo ostrzeżenie
jest zapisane w środku pliku ZIP, więc jedzie razem z nim, jeśli komuś go
przekażesz.

## Krok po kroku

1. Otwórz ekran **Dane** z listy po lewej stronie.
   *Widzisz listę tabel i liczbę wierszy w każdej z nich.*
2. W polu **Format** wybierz **CSV** albo **JSON**.
   *Wybór dotyczy tylko tego eksportu; nic jeszcze nie zostało zapisane.*
3. Pole **Co wyeksportować** zostaw na **Wszystko**.
   *Żeby wyeksportować jedną tabelę, wybierz ją tutaj. Ostrzeżenie jest takie
   samo: jedna tabela z pozycjami GPS to nadal pozycje GPS.*
4. Naciśnij **Eksportuj wszystko…**.
   *Otwiera się okno i mówi, co znajdzie się w pliku. Nic jeszcze nie zostało
   zapisane, a naciśnięcie Escape albo **Anuluj** nie zapisze niczego.*
5. Przeczytaj je, a potem naciśnij **Zapisz plik**.
   *Okno się zamyka, a ekran podaje nazwę zapisanego pliku.*
6. Plik jest w folderze, który wskazuje ekran: w podfolderze `exports` wewnątrz
   `open-garmin-insights` w Twoim folderze Dokumenty.
   *Ekran wypisuje pełną ścieżkę. Warto ją przeczytać, a nie zgadywać: folder
   Dokumenty nazywa się inaczej na polskim Windowsie, a na Windowsie bywa też
   przeniesiony do OneDrive'a bez Twojego wyboru.*
7. Aby zobaczyć plik, naciśnij **Otwórz folder** obok tej ścieżki. Folder otworzy
   się we własnym menedżerze plików Twojego komputera -- w Eksploratorze na
   Windowsie.

## Otwieranie plików CSV w arkuszu kalkulacyjnym

Podwójne kliknięcie pliku `.csv` zwykle wystarcza. Warto wiedzieć o dwóch
rzeczach.

**Polskie znaki.** Każdy plik `.csv` zaczyna się od kilku niewidocznych bajtów,
które mówią Excelowi, że plik jest w UTF-8. Bez nich Excel na Windowsie zamienia
`Śniadanie` w `Åšniadanie`. Są tam celowo, żeby pliki otwierały się poprawnie po
podwójnym kliknięciu.

**Kropka dziesiętna.** Liczby w tych plikach mają kropkę — `250.5`, a nie
`250,5` — bo tego oczekują formaty wymiany danych. Arkusz ustawiony na polski
może odczytać `250.5` jako datę albo jako tekst. Jeśli tak się stanie, zamiast
podwójnego kliknięcia użyj polecenia **importuj** i wskaż, że separatorem
dziesiętnym jest kropka. Sam interfejs nadal pokazuje przecinek dziesiętny po
polsku; to dotyczy wyłącznie wyeksportowanych plików.

## Czytanie plików JSON skryptem

Każdy plik `.json` to tablica obiektów, po jednym na wiersz, z nazwami kolumn
jako kluczami. Jest jeden wyjątek: `activity_record.jsonl` ma **po jednym
obiekcie w linii**, bo ta tabela potrafi mieć setki tysięcy wierszy, a jedną
wielką tablicę trzeba by wczytać w całości, zanim dałoby się z niej cokolwiek
wziąć. Czytaj ją linia po linii.

Pliki `.json`, w przeciwieństwie do `.csv`, **nie** mają na początku
niewidocznych bajtów: psują one ścisłe czytniki JSON-a.

## Co oznaczają liczby

Każdy pomiar w plikach jest w jednostkach, w których zapisuje go zegarek:
**metry, sekundy, kilogramy, stopnie Celsjusza**, z jednostką w nazwie kolumny —
`distance_m`, `duration_s`, `kcal_100g`. Nie zmienia się to po przełączeniu
interfejsu na jednostki imperialne: mile i funty to sposób, w jaki aplikacja
pokazuje Ci liczby, a nie sposób, w jaki je przechowuje.

`README.txt` w środku pliku ZIP wypisuje jednostkę przy każdej kolumnie
liczbowej, więc nie musisz zgadywać.

## Pytania, które mogą się pojawić

**Czy mogę wyeksportować jedną aktywność?** Dziś nie. Eksport działa na całych
tabelach.

**Czy eksport coś zmieni?** Nie. Tylko odczytuje.

**Czy mogę te pliki wczytać z powrotem?** Nie, i aplikacja tego nie zaproponuje.
Te formaty gubią informacje — nie odróżniają pustego tekstu od braku wartości i
nie niosą niczego, czym dałoby się sprawdzić plik — więc wczytanie ich z
powrotem dałoby po cichu bazę trochę inną niż ta, którą wyeksportowano.
Od odtwarzania jest [kopia zapasowa](backup.md).

**Gdzie trafił plik?** Ekran Dane pokazuje folder, i jest to za każdym razem ten
sam folder. **Otwórz folder** obok niego otwiera go za Ciebie.
