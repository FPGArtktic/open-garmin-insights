# Ustawienia

Ekran Ustawienia to miejsce, w którym mówisz aplikacji, jak ma się zachowywać.
Wszystko na nim działa od razu; nic nie wymaga ponownego uruchomienia.

**Nic tutaj nie zmienia żadnego pomiaru.** Twój zegarek zapisał metry, sekundy i
kilogramy i to właśnie zostaje w bazie, cokolwiek wybierzesz poniżej. Ustawienia
zmieniają sposób, w jaki te liczby są Ci pokazywane, i to, gdzie trafiają nowe
pliki — nigdy to, co zostało zapisane.

## Język

Angielski albo polski. Przy pierwszym uruchomieniu aplikacja wybiera go na
podstawie języka Twojego komputera, a zmienić możesz go tutaj albo na pasku na
górze okna. **Oba robią dokładnie to samo** i oba są zapamiętywane: wybrany
język jest tym, od którego aplikacja zacznie następnym razem — i w tej
przeglądarce, i w każdej innej.

Ten ekran istnieje dla rzeczy, które nie mają gdzie indziej mieszkać, a nie
dlatego, że kontrolka na pasku jest w czymś gorsza. Jeśli korzystasz tylko z
paska, ten panel nigdy nie będzie Ci potrzebny.

## Jednostki

Metryczne albo imperialne (US). **Metryczne, dopóki tego nie zmienisz**, tak
samo w interfejsie angielskim jak w polskim, bo to właśnie zapisuje zegarek.

Imperialne pokazują odległości w milach, krótsze w jardach, wysokość w stopach,
tempo na milę, prędkość w milach na godzinę, wagę w funtach, a temperaturę w
stopniach Fahrenheita.

Język i jednostki są od siebie niezależne. Polski z jednostkami imperialnymi to
całkiem zwyczajne połączenie i nadal pisze przecinek dziesiętny, bo język
decyduje o tym, jak liczba jest zapisana, a jednostki o tym, która to liczba.

## Tryb offline

Włącz go, a **nic nie opuści tego komputera**. Synchronizacja z Garminem,
wyszukiwanie produktów, kafelki map i sprawdzanie aktualizacji są wyłączone i
ukryte, a nie zostawione na ekranie po to, żeby nie zadziałały po naciśnięciu.
Trasa nadal jest rysowana z pozycji zapisanych przez zegarek; po prostu nie ma
pod nią mapy.

Wszystko, co nie potrzebuje internetu, działa dokładnie jak wcześniej: pliki
wgrane z zegarka, każdy ekran, każdy wykres i każda liczba, która już jest w
bazie.

To ten sam przełącznik co opcja `--offline` opisana w rozdziale
[Instalacja aplikacji](installation.md). Zmiana tutaj działa od razu i zostaje
zapamiętana, więc następnym razem nie musisz uruchamiać aplikacji inaczej.

## Gdzie trafiają kopie zapasowe

Są tu dwie rzeczy: folder, do którego zapisywane są kopie, i to, ile z nich jest
przechowywanych. *Kiedy* są zapisywane, ustawiasz na ekranie Dane, razem z
hasłem — patrz [Kopie zapasowe i przywracanie danych](backup.md).

1. Wpisz pełną ścieżkę folderu albo naciśnij **Użyj folderu domyślnego**, żeby
   wskazać ten w Twoich Dokumentach.
2. Naciśnij **Zapisz**.
3. Ekran napisze poniżej, gdzie kopie trafiają od teraz.

Jeśli folderu jeszcze nie ma, aplikacja go utworzy. Jeśli nie może — ścieżka
prowadzi do wnętrza pliku albo na dysk, na którym nie da się pisać — powie o tym
i niczego nie zmieni, żebyś mógł to poprawić zamiast odkrywać problem dopiero
wtedy, gdy przyjdzie pora na pierwszą kopię.

Ścieżka względna, czyli taka, która nie zaczyna się od początku dysku, jest
odrzucana celowo. Zostałaby odczytana jako „względem miejsca, z którego
aplikacja akurat została uruchomiona", a to nie jest miejsce, które wybrałeś,
ani takie, które potrafiłbyś potem odnaleźć.

**Kopie już zapisane zostają tam, gdzie są.** To ustawienie zmienia tylko to,
dokąd trafi następna. Jeśli chcesz mieć stare w nowym folderze, przenieś je sam;
to zwykłe pliki.

Jeśli wskazany folder wygląda na taki, który odbija Twój program chmurowy, ekran
to napisze. Ma to znaczenie, bo kopia zapisywana tam według harmonogramu musi
być zaszyfrowana, a więc jej hasło musi zostać zapamiętane; o to poprosi Cię
ekran Dane.

### Ile przechowywać

Od 1 do 365. Porządkowane są wyłącznie kopie, **które ten komputer zapisał
według harmonogramu**: kopia wyeksportowana ręcznie i wszystko, co do folderu
włożył inny komputer, zostają nietknięte.

## Podłączenie innego programu

Program mówiący w MCP — na przykład Claude Desktop — może czytać te dane pod
adresem pokazanym tutaj. **Kopiuj** umieszcza go w schowku.

Adres jest na Twoim własnym komputerze i nie wymaga ani konta, ani hasła. Nic
spoza Twojego komputera nie jest w stanie się pod niego dostać.

## O aplikacji

Ostatni panel przydaje się wtedy, gdy coś pójdzie nie tak i trzeba powiedzieć, z
czego się korzysta: wersja aplikacji, wersja bazy danych w środku i dwa foldery,
których używa — jeden na samą bazę, drugi na pliki, które zapisuje dla Ciebie.
