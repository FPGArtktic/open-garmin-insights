# Wysyłanie plików z zegarka

Zegarek zapisuje jeden plik dla każdego biegu, przejazdu, treningu na kajaku czy
pływania, który nagrał. Ten ekran przyjmuje te pliki i zamienia je w aktywności,
które rysuje reszta aplikacji. To jest droga, którą trafiają tu Twoje treningi —
i w tej wersji jedyna.

Te pliki nazywają się **plikami FIT**. Ich nazwy kończą się na `.fit` i są tym,
co zegarek przechowuje u siebie w środku, a nie czymś, co trzeba samemu
stworzyć.

## Gdzie to znaleźć

Otwórz ekran **Dane** z listy po lewej stronie. Pierwszy panel nazywa się
**Wyślij pliki aktywności**.

## Jak zdjąć pliki z zegarka

1. Podłącz zegarek do komputera kablem od ładowarki.
2. Otwórz go tak, jak otwierasz pendrive'a. W Windowsie pojawi się w *Ten
   komputer*; w Linuksie menedżer plików pokaże go z boku.
3. Wejdź do folderu `GARMIN`, a w nim do folderu `Activity`.
4. Pliki, które tam są, to Twoje aktywności — jeden na trening.

Skopiuj je w miejsce, które potem znajdziesz — pulpit w zupełności wystarczy —
i zamknij okno. Aplikacja nigdy nic nie zapisuje na zegarku i nic z niego nie
usuwa, więc nic, co tu zrobisz, nie może kosztować Cię utraty nagrania.

Jeśli zegarek w ogóle się nie pojawia, te same pliki możesz dostać, prosząc
Garmina o kopię swoich danych — patrz *Wysyłanie całego eksportu od Garmina*
poniżej.

## Jak pozwolić aplikacji odczytać zegarek

Skopiowanie plików ręcznie zawsze działa i warto wiedzieć, jak to zrobić. Ale
jeśli zegarek jest już otwarty na komputerze, można wskazać go aplikacji wprost.

1. Podłącz zegarek i otwórz go w menedżerze plików, jak wyżej.
2. Skopiuj adres folderu. W Eksploratorze Windows kliknij puste miejsce na końcu
   paska adresu u góry, a adres zamieni się w tekst do skopiowania. W większości
   menedżerów plików w Linuksie to samo robi `Ctrl` i `L` naciśnięte razem.
3. Na ekranie **Dane** znajdź *Import z zegarka* i wklej adres w pole
   **Folder**.
4. Naciśnij **Importuj z tego folderu**.

Możesz wskazać sam zegarek albo folder `Activity` w nim; jedno i drugie zadziała.
Pliki są wczytywane tym samym importerem co przeciągnięty plik, więc to, co już
tu jest, zostanie zgłoszone jako *Już tu był* i nic nie doda się dwa razy.

Jeśli aplikacja sama znajdzie zegarek, wypisze znalezione foldery pod napisem
*Znalezione na tym komputerze* i wystarczy kliknąć jeden zamiast cokolwiek
wklejać. Jeśli nie znajdzie nic, to **nie** znaczy, że zegarek nie jest
podłączony: dopóki nie otworzysz go w menedżerze plików, często nie ma na
komputerze czego szukać. Otwórz go tam najpierw i wróć tutaj.

Następnym razem pole jest już wypełnione folderem użytym poprzednio.

**Zegarek jest wyłącznie odczytywany.** Nic na nim nie jest zmieniane,
przenoszone ani usuwane, więc nieudany import nigdy nie może kosztować nagrania,
którego nie ma nigdzie indziej.

## Wrzucanie plików

1. Zaznacz skopiowane pliki.
2. Przeciągnij je na pole z przerywaną ramką, na którym jest napisane
   **Przeciągnij pliki tutaj albo je wybierz**.
3. Puść.

Pole przyjmuje kilka plików naraz, więc nie trzeba ich wysyłać po jednym. Jeśli
wolisz nic nie przeciągać, kliknij w to pole i wybierz pliki w oknie, które się
otworzy — zrobi dokładnie to samo i działa z klawiatury.

W trakcie czytania plików pole pokazuje napis **Pracuję…**. Kiedy skończy,
pojawi się rząd liczników, a pod nim po jednej linijce na plik.

## Co oznacza każdy wynik

| Wynik | Co się stało |
|---|---|
| **Zaimportowany** | Plik został wczytany i jest już aktywnością, którą można otworzyć. |
| **Już tu był** | Ten plik był już wysłany wcześniej. Nic się nie zmieniło, chyba że obok jest uwaga o dodanych seriach albo długościach basenu (patrz niżej). |
| **Nieobsługiwany** | Plik nie jest aktywnością — patrz niżej. |
| **Nie powiodło się** | Pliku w ogóle nie dało się odczytać. |

Każdy wynik ma swój kolor, więc wśród czterdziestu plików od razu widać te dwa,
którymi trzeba się zająć.

**„Już tu był” to nie jest problem.** Wysłanie tego samego pliku drugi raz nie
robi zupełnie nic: aplikacja go rozpoznaje i idzie dalej. Tak ma być — dzięki
temu możesz za miesiąc skopiować ten sam folder jeszcze raz i nie musisz
pamiętać, co już wysłałeś.

**Treningi na siłowni i na basenie zaimportowane wcześniej.** Starsze wersje
aplikacji zapisywały z treningu siłowego albo pływania w basenie tylko
podsumowanie, bez serii i bez długości basenu. Żeby je dostać, wyślij te same
pliki jeszcze raz:

1. Przeciągnij pliki albo zaimportuj folder zegarka, dokładnie tak jak za
   pierwszym razem.
2. Spójrz na wyniki. Przy treningu, któremu brakowało serii albo długości, jest
   *Już tu był* z uwagą *Brakowało serii albo długości basenu; zostały dodane*.

Trening, który przyszedł z Garmin Connect, a nie z pliku, nie zostanie
uzupełniony przy następnej synchronizacji: synchronizacja nigdy nie pobiera
aktywności drugi raz. Zaimportuj zamiast tego folder zegarka albo wyślij
aktywność z eksportu danych konta Garmin. To ten sam zapis, więc zostanie
rozpoznany i dodane zostaną tylko serie albo długości.

Nic innego w aktywności się nie zmienia, a to, co wpisałeś przy serii, nigdy nie
zostaje nadpisane. Nie trzeba najpierw czyścić danych i nie należy tego robić:
wyczyszczenie usunęłoby to, co wpisałeś, a tego nie ma nigdzie indziej.

**„Nieobsługiwany”** zwykle znaczy, że w pliku jest coś innego niż trening.
Zegarek nagrywa też Twój sen, dzienną liczbę kroków i własne ustawienia, a
zapisuje to również jako pliki `.fit`. Ta wersja czyta wyłącznie treningi, więc
reszta jest wypisana i pominięta. Powód jest pokazany przy każdym z nich.

## Wysyłanie całego eksportu od Garmina

Jeśli poprosisz Garmina o kopię swoich danych, przyjdzie jeden plik `.zip` z
setkami mniejszych w środku. Nie trzeba go rozpakowywać.

1. Przeciągnij plik `.zip` na to samo pole.
2. Aplikacja otworzy go i wczyta każdą aktywność ze środka.
3. Każda dostanie swoją linijkę na liście wyników.

Spodziewaj się długiej listy i tego, że przy wielu linijkach będzie
**Nieobsługiwany**: eksport od Garmina zawiera oprócz treningów także sen i
dzienne pomiary, a ta wersja zachowuje treningi.

Duże archiwum trochę trwa. Panel przez cały ten czas pokazuje **Pracuję…** i nie
odlicza plików po kolei — nie zawiesił się.

## Historia importu

Pod panelem wysyłania jest **Historia importu**, w której są wszystkie wysyłki,
jakie kiedykolwiek zrobiłeś, od najnowszej.

Istnieje ze względu na to, co pamięta. Plik, który stał się aktywnością, można
znaleźć na ekranie Aktywności; plik, który już tu był, albo którego nie dało się
odczytać, nie zostawia po sobie nic nigdzie indziej. Ta lista jest jedynym
śladem po nim, więc zawsze da się sprawdzić, dlaczego coś, co wysłałeś, się nie
pojawiło.

## Gdy coś pójdzie nie tak

- **Nic się nie stało, kiedy przeciągnąłem pliki.** Sprawdź, czy kończą się na
  `.fit` albo `.zip`. Wszystko inne pole pomija samo z siebie.
- **Przy wszystkim jest „Już tu był”.** Te pliki były już wysłane. Otwórz ekran
  Aktywności — są tam.
- **Przy pliku jest „Nie powiodło się”.** Plik jest uszkodzony. Powód jest
  pokazany obok. Reszta paczki się tym nie przejmuje — jeden zły plik nigdy nie
  zatrzymuje pozostałych.
- **Wysłałem właściwe pliki, a ekran Regeneracja dalej jest pusty.** Tak ma
  być. Sen i zmienność rytmu serca nie podróżują w plikach aktywności — patrz
  [Ekran Regeneracja](recovery.md).
