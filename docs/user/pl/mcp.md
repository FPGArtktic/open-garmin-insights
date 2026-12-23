# Podłączanie innego programu (MCP)

MCP (Model Context Protocol) to sposób, w jaki inny program, zwykle asystent AI
taki jak Claude Desktop, może zadawać tej aplikacji pytania i wpisywać do niej
kilka rzeczy. Może korzystać tylko z kilku czynności wymienionych niżej, a każdą
z nich wykonuje sama aplikacja, według własnych zasad.

Adres, który trzeba podać programowi, jest w **Ustawieniach**, w części
**Podłączanie innego programu**. Jest na Twoim komputerze, nie wymaga konta ani
hasła i nic spoza Twojego komputera nie może się do niego dostać.

## Co może odczytać

- Listę Twoich aktywności oraz podsumowanie, okrążenia i czas w strefach tętna
  jednej z nich. **Nigdy samej trasy**: program nie dostaje żadnej pozycji GPS,
  więc nie widzi, gdzie zaczynasz ani gdzie kończysz.
- Rodzaj każdego biegu, jazdy i treningu na wodzie -- spokojny, długi,
  interwały i tak dalej -- razem z powodem, dla którego go nadano, dokładnie tak
  jak pokazuje go ekran Aktywności. Jeśli rodzaj wybrałeś sam, widzi Twój wybór
  obok tego, co wynikało z reguł. Może rodzaj odczytać, ale nigdy go nie zmieni.
- Twój postęp w obrębie jednego rodzaju -- jak zmieniały się Twoje spokojne
  biegi albo treningi interwałowe -- z tymi samymi liczbami, tą samą linią i tymi
  samymi powodami, dla których linii nie ma, co w aplikacji. Ma polecenie, by
  mówić, które treningi porównał i co je łączyło.
- Tygodniowe sumy tego, co zapisał zegarek: ile treningów, jak długo, jak daleko
  i jaka suma podejść, dla każdej dyscypliny. To zwykłe sumy, a nie żadna ocena.
- Wskaźniki regeneracji i masę ciała w wybranym okresie, z linią trendu tylko
  wtedy, gdy jest dość dni, by ją wyznaczyć, dokładnie tak jak na ekranach.
- Bilans energii i jeden dzień dziennika żywieniowego.
- Cokolwiek innego z Twoich tabel, przez pytanie zapisane w SQL, języku
  zadawania pytań bazie danych. Takie pytanie może tylko czytać, nie sięga do
  żadnego pliku na Twoim komputerze i nadal nie dostaje żadnej pozycji GPS:
  kolumn z trasą po prostu dla niego nie ma. Pytanie, które trwa dłużej niż pięć
  sekund, jest przerywane.
- Twoje produkty i katalog produktów, przeszukiwane po nazwie, oraz produkt
  wyszukany po kodzie kreskowym. W trybie online kod, którego nie ma ani wśród
  Twoich produktów, ani w katalogu, jest sprawdzany w Open Food Facts, tak jak
  robi to przycisk **Sprawdź**, a znaleziony produkt trafia do Twoich produktów,
  dokładnie jak po jego naciśnięciu. Wysyłany jest tylko kod kreskowy.

Każda liczba pochodzi z tego samego obliczenia, którego używają ekrany, więc
program i aplikacja nie mogą się różnić.

## Co może zapisać

- **Porcję jednego z Twoich produktów lub przepisów, w gramach.** Program w ogóle
  nie może podać kalorii ani białka: aplikacja wylicza je z produktu, dokładnie
  tak jak wtedy, gdy dodajesz porcję sam.
- **Szacunek**, dla potrawy, której nie ma wśród Twoich produktów. Zapisuje się
  go jako szacunek, razem z tym, na czym się opiera, i w dzienniku pozostaje
  oznaczony **do potwierdzenia**, dopóki go nie zaakceptujesz albo nie
  poprawisz. Suma dnia trzyma oszacowaną energię osobno od reszty. Szacunek,
  którego żadne jedzenie nie mogłoby zawierać, na przykład ponad 900 kcal w
  100 g, jest odrzucany.
- Wypitą wodę i masę ciała z danego dnia. Masa ciała zastępuje tę, którą sam
  wpisałeś na ten dzień, tak jak dwukrotne wpisanie jej na ekranie; masa z wagi
  zostaje obok.

Wszystko, co zapisze, pojawia się na ekranie **Żywienie** albo **Masa ciała** i
możesz to tam usunąć, jak wszystko, co wpisałeś sam.

## Czego nie może zrobić

- Usunąć czegokolwiek ani zmienić zapisanego już wpisu w dzienniku, celu czy
  produktu.
- Zmienić Twoich ustawień ani rodzaju treningu.
- Odczytać Twojego hasła do Garmina, które nigdy nie jest zapisywane, ani
  danych logowania do Garmina, które są przechowywane poza bazą danych.

Przy połączeniu program dostaje też polecenie, by każdą liczbę brał z tej
aplikacji, a nie wyliczał własnego tempa, średniej czy trendu. To polecenie, a
nie blokada: program może je zignorować, i dlatego zasady, które się liczą,
są wbudowane w same czynności opisane wyżej.

## Dodawanie adresu do programu

1. Otwórz **Ustawienia** i znajdź **Podłączanie innego programu**.
2. Naciśnij **Kopiuj**. Adres jest teraz w schowku.
3. W drugim programie znajdź ustawienie serwera MCP (niektóre programy nazywają
   je konektorem) i wklej tam adres.

Kroki w drugim programie różnią się w zależności od programu i ten przewodnik
nie opisuje żadnego z nich, bo żadnego jeszcze z tą aplikacją nie sprawdzono.

Program, który działa **w przeglądarce internetowej**, nie połączy się, nawet
jeśli działa na Twoim komputerze. Aplikacja odrzuca każdą stronę, która nie jest
jej własną, żeby strona otwarta w innej karcie nie mogła dostać się do Twoich
danych. Program, który łączy się z adresem bezpośrednio, a nie przez stronę
internetową, działa jak dotąd. Sprawdzono to z oficjalną biblioteką klienta MCP,
ale jeszcze z żadnym konkretnym programem na komputer.

## Co opuszcza Twój komputer

**To zależy od programu, który podłączysz, a nie od tej aplikacji.** To, co
odpowiada narzędzie, trafia do programu, który pytał. Jeśli ten program wysyła
to dalej do modelu w internecie, dane opuszczają razem z tym Twój komputer:
Claude Desktop, na przykład, wysyła je do Anthropic. Program, który używa modelu
działającego na Twoim komputerze, zatrzymuje je u Ciebie.

W **trybie offline** adres działa dalej, bo nigdy nie opuszcza Twojego
komputera. Wyszukiwanie po kodzie kreskowym odpowiada wtedy tylko z Twoich
produktów i katalogu.
