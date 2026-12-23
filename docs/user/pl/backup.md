# Kopia zapasowa i przywracanie danych

Kopia zapasowa to Twoja droga powrotna. Zrób jedną, a nowy komputer, zepsuty
dysk albo pomyłka nic Cię nie kosztują. Ten rozdział opisuje, jak ją zrobić i
jak ją przywrócić.

To nie to samo co [eksport do CSV lub JSON](export.md). Eksport służy do
*czytania* danych gdzie indziej, kopia zapasowa do ich *przywrócenia*. Z
eksportu nie da się przywrócić danych, a kopii zapasowej nie otworzysz w arkuszu
kalkulacyjnym.

## Zapisywanie kopii

1. Otwórz ekran **Dane** z listy po lewej stronie.
2. Znajdź panel **Zapisz kopię zapasową**. Wiersz nad polami podaje folder, do
   którego trafi plik, a **Otwórz folder** obok niego pokazuje ten folder w
   menedżerze plików Twojego komputera.
3. Jeśli chcesz zabezpieczyć kopię hasłem, wpisz to samo hasło w obu polach.
   Jeśli nie — zostaw oba puste.
4. Naciśnij **Zapisz kopię**.
5. Pojawi się okno wyjaśniające, co właśnie tworzysz. Przeczytaj je. Mówi co
   innego w zależności od tego, czy wybrałeś hasło; oba przypadki opisano niżej.
6. Naciśnij przycisk w tym oknie, aby potwierdzić.

   *Powinieneś zobaczyć:* nazwę zapisanego pliku, informację, czy jest
   zaszyfrowany, ile zawiera wierszy i jak jest duży. Plik pojawia się teraz na
   liście niżej na ekranie.

### Jeśli nie wybrałeś hasła

Okno ostrzega, że **kopia nie jest zaszyfrowana**. Wszystko, co w niej jest,
może przeczytać każdy, kto zdobędzie ten plik — łącznie z **dokładnymi
pozycjami GPS**, a wśród nich tymi spod Twoich własnych drzwi.

To w porządku dla pliku, który zostaje na Twoim komputerze. To nie w porządku
dla pliku, który trafia do chmury albo do kogokolwiek innego.

### Jeśli wybrałeś hasło

Okno ostrzega wtedy o haśle, bo to ono tu decyduje: **zgubionego hasła nie da
się odzyskać**. Ani Tobie, ani nam. Nie ma resetu, nie ma kodu awaryjnego i nie
ma tylnej furtki. Kopia z zapomnianym hasłem to plik losowych bajtów.

Zapisz hasło w menedżerze haseł, zanim zamkniesz to okno.

Hasło musi mieć co najmniej **12 znaków**. Nie ma wymogów co do wielkich liter
ani znaków specjalnych — liczy się długość. Przycisk pozostaje wyszarzony,
dopóki oba pola nie są zgodne, a hasło dość długie.

## Dbanie o kopie

- Jedna kopia na tym samym dysku co aplikacja chroni przed pomyłką, ale nie
  przed zepsutym dyskiem. Skopiuj kopię także na pendrive albo do chmury.
- **Kopia, którą kładziesz gdziekolwiek poza własnym komputerem, powinna mieć
  hasło.** Wyżej opisano, co jest w niezaszyfrowanej.
- Rób nową po wszystkim, czego nie chciałbyś stracić — po długim imporcie, po
  miesiącu posiłków. Albo pozwól aplikacji robić to za Ciebie, niżej.

### Kopie według harmonogramu

Na ekranie **Dane**, w sekcji **Kopia zapasowa według harmonogramu**, możesz
wybrać **codziennie** albo **co tydzień** zamiast **nigdy**. Aplikacja robi wtedy
kopię za Ciebie, do tego samego folderu, i kasuje najstarsze tak, żeby zostawała
tylko wybrana przez Ciebie liczba.

To, co kasuje, jest celowo wąskie. Usuwa wyłącznie kopie, które **sama** zrobiła
według harmonogramu. Kopia, którą wgrałeś sam, kopia zapisywana przed
odtwarzaniem i kopia, która przyszła z innego komputera, zostają nietknięte, bez
względu na to, ile ich jest.

Trzy rzeczy warte wiedzy:

1. Jeśli komputer był wyłączony, gdy przypadał termin kopii, powstaje ona wkrótce
   po następnym uruchomieniu aplikacji — a nie o najbliższej północy. Laptop
   wyłączany na noc inaczej nie dostałby jej nigdy.
2. **Jeśli kopii nie da się zapisać, kolejna próba przypada w następnym terminie,
   a nie od razu.** Gdy folderu nie ma — odłączony dysk, pełny dysk — ekran Dane
   to mówi, a aplikacja czeka, zamiast próbować co kilka sekund. Usuń przyczynę, a
   następna kopia powstanie normalnie; niczego nie trzeba uruchamiać ponownie.
3. **Jeśli folder kopii jest tym, który wysyła Twój klient chmury, aplikacja musi
   zapamiętać Twoje hasło.** Przy kopii z harmonogramu nikogo nie ma przy
   klawiaturze, a kopia trafiająca do chmury musi być zaszyfrowana. Hasło leży w
   magazynie haseł Twojego systemu — tym samym, w którym przeglądarka trzyma
   zapisane hasła — i nigdzie indziej.

   Dopóki nie pozwolisz go zapamiętać, ekran Dane mówi, że harmonogram nie może
   działać, i dlaczego. Aplikacja nie zapisze kopii gdzie indziej, zostawiając Cię
   w przekonaniu, że kopie idą do chmury.

   Żeby pozwolić jej zapamiętać hasło:

   1. Na ekranie **Dane** znajdź **Kopia zapasowa według harmonogramu**.
   2. Naciśnij **Zapamiętaj hasło**. Otworzy się okno, które mówi dokładnie, co
      zostanie zapisane, gdzie i co to umożliwia.
   3. Przeczytaj je. Najważniejsze jest ostatnie zdanie: **hasła, którego nikt
      nie pamięta, nie da się odzyskać**, a każda zaszyfrowana nim kopia
      pozostanie nieczytelna — i dla tej aplikacji, i dla każdego innego
      programu.
   4. Wpisz hasło dwa razy i naciśnij **Zapisz hasło**. Nic nie zostaje zapisane,
      dopóki tego nie naciśniesz; zamknięcie okna nie zapisuje niczego.

   Potem ekran pokazuje **Zapisane** i oferuje trzy rzeczy: **Zmień je**, które
   pyta od nowa, bo zgoda na przechowywanie jednego hasła nie jest zgodą na
   przechowywanie innego; **Zapomnij je**, które od razu usuwa hasło z magazynu;
   oraz **Przypomnienie do wydruku**, stronę do wydrukowania, która przypomina,
   żeby trzymać hasło w menedżerze haseł. Przypomnienie nie zawiera Twojego hasła
   i nigdy nie będzie go zawierać — wpisz je samodzielnie.

   Na niektórych komputerach magazynu haseł nie ma wcale — na przykład tam, gdzie
   nikt nie jest zalogowany. Ekran Dane mówi to wprost, a ręczne kopie z hasłem
   wpisywanym za każdym razem dalej działają.

### Jeśli folder kopii leży w OneDrive albo Dropboxie

Aplikacja to zauważa i wtedy **wymaga hasła**. Samo zaznaczenie „rozumiem” już
nie wystarcza, a ekran mówi, jaką usługę znalazł.

Powód jest prosty. To pole wyboru dotyczy pliku, który zostaje na Twoim
komputerze — tam decydujesz, kto go zobaczy. Plik w folderze synchronizowanym
zostaje wysłany w ciągu kilku sekund i od tej chwili jest też na cudzym
komputerze. Niezaszyfrowana kopia zawiera wszystko, w tym dokładne miejsca, w
których zaczynałeś i kończyłeś każdą aktywność — a wśród nich Twój dom.

Dwie rzeczy warte zapamiętania:

- **Aplikacja tylko zgaduje**, a jedno pominięcie warto znać z nazwy: **Google
  Drive w Windowsie**. Domyślnie w ogóle nie tworzy folderu — dokłada całą
  literę dysku, zwykle `G:`, a aplikacja nie odróżni takiego dysku od zwykłego.
  **pCloud** robi to samo, zwykle jako `P:`. **Jeśli Twoje kopie trafiają na taki
  dysk, ustaw hasło sam**, bo nic Cię o nie nie poprosi. To samo dotyczy każdego
  folderu synchronizowanego w sposób, o którym aplikacja nie wie.
- **Może też pomylić się w drugą stronę**, a nie ma przełącznika, który to
  wyłącza. Jeśli uparcie żąda hasła dla folderu, który nie jest
  synchronizowany, po prostu je wpisz — nic przez to nie tracisz, a folder,
  którego aplikacja nie weźmie za synchronizowany, możesz wskazać na ekranie
  Ustawienia.

W Windowsie zdarza się to częściej, niż można by sądzić, bo folder Dokumenty — w
którym kopie lądują domyślnie — bywa przenoszony do OneDrive'a bez Twojego
wyboru.

### Kopie, które aplikacja robi sama

Są dwie, które robi bez pytania: jedna tuż przed przywróceniem kopii na Twoje
dane, druga tuż przed zmianą kształtu bazy przy aktualizacji aplikacji. Obie
istnieją po to, żeby krok, którego nie da się cofnąć, miał mimo wszystko
cofnięcie.

Żadna z nich nie może mieć hasła, bo nie ma kto go wpisać — druga dzieje się,
gdy aplikacja dopiero się uruchamia. Dlatego jeśli Twój folder kopii jest
synchronizowany, **te dwie są zapisywane obok bazy danych**, gdzie nic ich nie
wysyła. Po przywróceniu ekran podaje nazwę kopii, a gdy trafiła w to inne
miejsce — także folder, w którym leży.

Nic przez to nie ginie. Oba foldery są wypisane razem na ekranie Dane, a sam
folder jest nazwany raz pod tabelą — więc kopię, która tam leży, przywraca się
dokładnie tak samo jak każdą inną. Po prostu nie ma jej w folderze, który
znalazłbyś na dysku.

Które wiersze leżą w tym drugim folderze, widać pod nazwą pliku — **gdy część z
nich tam leży**. Jeśli Twój folder kopii jest synchronizowany od początku, może
tam leżeć każda kopia z listy; wtedy zdanie pod tabelą mówi to o wszystkich
naraz, zamiast powtarzać się w każdym wierszu.

To samo dotyczy kopii **dodanej z innego komputera**, gdy Twój folder jest
synchronizowany: ona też trafia do tego drugiego folderu, żeby samo wskazanie
pliku do przywrócenia nie wysłało po cichu czytelnej kopii wszystkiego, co
masz.

## Przywracanie kopii

> **Przywracanie zastępuje wszystko.** Każda aktywność, każdy posiłek i każdy
> pomiar masy ciała w aplikacji zostaje zastąpiony tym, co jest w kopii.
> Aplikacja zapisuje kopię obecnego stanu *zanim* to zrobi, więc przywracanie
> też da się cofnąć — ale to i tak najpoważniejsza rzecz na tym ekranie.

1. Otwórz ekran **Dane**.
2. Znajdź panel **Przywróć kopię zapasową**. Wypisuje każdą kopię z folderu,
   z datą i godziną powstania, informacją, czy jest zaszyfrowana, i rozmiarem.
3. Jeśli kopia, której chcesz użyć, jest zaszyfrowana, najpierw wpisz jej hasło
   w pole **Hasło tej kopii**. To pole pojawia się tylko wtedy, gdy w folderze
   jest jakaś zaszyfrowana kopia.
4. Naciśnij **Przywróć…** w wybranym wierszu.

   *Nic jeszcze nie zostało zastąpione.* Aplikacja czyta plik, sprawdza, czy nie
   został uszkodzony, i pokazuje, co w nim jest.

5. Pojawi się okno z nazwą pliku, datą powstania, wersją aplikacji, która go
   zapisała, i liczbą wierszy. **Sprawdź datę i nazwę.** To moment, w którym
   można zauważyć, że wybrało się kopię sprzed miesiąca zamiast wczorajszej.
6. Jeśli to ta właściwa, naciśnij **Zastąp wszystko**. Jeśli nie — naciśnij
   **Anuluj** i nic się nie stanie.

   *Powinieneś zobaczyć:* ile wierszy przywrócono i nazwę kopii, którą aplikacja
   zapisała ze starych danych. Ta kopia kończy się na `-before-restore`, więc
   znajdziesz ją potem na liście bez zapisywania nazwy. To nią cofniesz tę
   operację.

7. Pozostałe ekrany wciąż pokazują właśnie zastąpione dane. Naciśnij **Odśwież**,
   aby je zaktualizować.

## Przeniesienie kopii z innego komputera

1. Otwórz ekran **Dane** i znajdź **Przywróć kopię zapasową**.
2. Naciśnij **Dodaj kopię z innego miejsca** i wybierz plik `.ogibackup`.
3. Plik zostaje skopiowany do folderu kopii. **Nic nie jest jeszcze
   przywracane.**
4. Pojawia się teraz na liście i przywracasz go dokładnie tak jak wyżej.

Jeśli plik o tej nazwie już jest w folderze, aplikacja go **nie** nadpisuje:
nowy plik trafia tam pod nieco inną nazwą, a ekran Cię o tym informuje. Używaj
nazwy, którą pokazuje ekran, a nie tej, którą miał plik.

## Gdy kopia pojawi się sama

Jeśli używasz dwóch komputerów z tym samym folderem w chmurze, kopia zrobiona na
jednym z nich sama trafi do folderu drugiego. Wtedy przy najbliższym
uruchomieniu nad ekranem pojawi się jedna linijka: w folderze jest kopia, której
ten komputer nie zrobił, wraz z datą jej powstania.

**Nic nie zostało odtworzone.** Ta linijka tylko mówi, że plik tam jest.

- Naciśnij **Otwórz ekran Dane**, żeby ją obejrzeć. Odtwarzasz ją potem
  normalnie, z tym samym podsumowaniem i potwierdzeniem, albo zostawiasz.
- Naciśnij **Pomiń**, jeśli jej nie chcesz. To pomija tę kopię i wszystkie
  starsze; usłyszysz o tym znowu dopiero wtedy, gdy pojawi się nowsza.

**Dopóki ten komunikat jest na ekranie, kopie z harmonogramu do folderu w chmurze
są wstrzymane**, a ekran Dane mówi, że są wstrzymane i dlaczego. Muszą być: folder
w chmurze trzyma dokładnie dwa pliki kopii pod stałymi nazwami, więc zapisanie
nowej nadpisałoby ten plik, o którym mówi komunikat — a to może być jedyna kopia
tego, co miał Twój drugi komputer. Odpowiedź na komunikat, w którąkolwiek stronę,
uruchamia harmonogram z powrotem w ciągu minuty. Kopie do zwykłego folderu nie są
wstrzymywane: dostają własny nowy plik i niczego nie nadpisują.

Jeśli kopię zrobiła nowsza wersja aplikacji, linijka to napisze i nie zaproponuje
odtworzenia. Najpierw zaktualizuj ten komputer.

Jedna rzecz warta wiedzy o tym, jak to działa, bo decyduje o tym, co widzisz:
aplikacja rozpoznaje **kopie, które sama zrobiła**, i mówi Ci o każdej innej,
jaką znajdzie. Nie potrafi natomiast ocenić, czy ta kopia jest nowsza niż dane,
które masz. Więc jeśli wpisałeś tutaj dzień posiłków, a potem z drugiego
komputera przyszła tygodniowa kopia, i tak zostaniesz o niej powiadomiony —
aplikacja nie widzi, że Twoje posiłki są nowsze. Widzi natomiast, i zawsze
pokazuje przed zastąpieniem czegokolwiek, ile wierszy ta kopia zawiera.

## Czego aplikacja nie zrobi

- Nie przywróci kopii zapisanej przez **nowszą** wersję aplikacji. Najpierw
  zaktualizuj aplikację, potem przywracaj. Kopia ze starszej wersji jest w
  porządku: zostaje uaktualniona w trakcie przywracania, a okno mówi o tym
  wcześniej.
- Nie przywróci kopii, która została **uszkodzona**. Każdy plik w kopii jest
  wypisany wraz z odciskiem palca i wszystkie są sprawdzane, zanim cokolwiek
  zostanie ruszone. Uszkodzona kopia zostaje odrzucona bez żadnych zmian.
- Nie powie Ci, że błędne hasło to uszkodzony plik. To dwa różne problemy o
  dwóch różnych rozwiązaniach i dowiesz się, który masz.

## Czego nie ma w kopii

**Żadnych haseł ani kluczy.** Ani hasła do Garmina, ani tokenów logowania do
Garmina, ani żadnego klucza API. Po przywróceniu na nowym komputerze logujesz
się do Garmina ponownie. To celowe: kopia podróżuje, a plik, który podróżuje,
nie powinien wozić kluczy do Twoich kont.

**Bez katalogu produktów.** Jeśli zaimportowano plik Open Food Facts jako
katalog produktów, sam katalog jest pomijany: to publiczna baza, którą można
pobrać ponownie, a z nią każda kopia byłaby większa o kilka gigabajtów. Po
przywróceniu zaimportuj plik jeszcze raz na ekranie **Dane**. Każdy produkt,
który już z katalogu wybrano, jest w Twoich produktach, więc jest w kopii.
