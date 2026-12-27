# Twoja prywatność: co jest zapisywane i co opuszcza komputer

W skrócie: **Twoje dane zostają na Twoim komputerze**, a jedyne pliki, które go
opuszczają, to te, które świadomie wyeksportujesz i sam gdzieś wyślesz.

> Ten rozdział opisuje, jak z Twoimi danymi obchodzi się gotowa aplikacja.
> Część opisanych niżej funkcji jeszcze nie istnieje i każda jest oznaczona.
> Co jest prawdą dzisiaj: aplikacja trzyma bazę danych na Twoim komputerze i
> nasłuchuje wyłącznie na `127.0.0.1`. **Cztery funkcje mogą nawiązywać połączenia
> wychodzące**: Garmin Connect, gdy się zalogujesz (zobacz
> [Podłączenie konta Garmin](garmin.md)); wyszukiwanie produktu w Open Food
> Facts, które uruchamia się dopiero po naciśnięciu przycisku i wysyła wyłącznie
> kod kreskowy albo wpisane słowa; mapa ulic pod trasą, której fragmenty są
> pobierane z OpenStreetMap przy pierwszym pokazaniu danego obszaru; oraz
> asystent, jeśli wybierzesz Claude albo model pod adresem innym niż ten
> komputer. Nic innego w aplikacji z niczym się
> nie łączy, a w trybie offline żadna z nich.

## Co opuszcza Twój komputer

| | Opuszcza? | Kiedy |
|---|---|---|
| Aktywności, masa ciała, posiłki, posty | Nie | — |
| Hasło do Garmina | Tylko do Garmina | raz, przy logowaniu; potem odrzucone, nigdy niezapisywane |
| Zapytania do Garmin Connect | Tak | tylko przy logowaniu i synchronizacji i tylko jeśli podłączysz konto; wyłącznie odczyt |
| Wyszukiwanie produktów | Tak | tylko po naciśnięciu **Sprawdź** lub **Szukaj w Open Food Facts** albo gdy program podłączony przez MCP wyszuka kod kreskowy, a kod kreskowy jest wysyłany tylko wtedy, gdy produktu nie ma już w Twoich produktach ani w katalogu produktów; kod kreskowy albo wpisane słowa i nic więcej |
| Import katalogu produktów | Nie | plik jest czytany z Twojego komputera |
| Kafelki mapy | Tak | gdy otwierasz aktywność z trasą, fragmenty mapy ulic dla widocznego obszaru są pobierane z serwera map OpenStreetMap, raz, i zostają na Twoim komputerze na tydzień lub dłużej. Ten serwer widzi Twój adres internetowy i to, jaki obszar był pokazany, czyli mniej więcej, gdzie była aktywność, razem z okolicą domu; samej trasy nigdy. W trybie offline wcale: trasa jest wtedy rysowana bez mapy |
| Zdjęcie posiłku | Nie | trafia wyłącznie do modelu na tym komputerze, zmniejszone i bez tego, co aparat zapisał w pliku, i nigdy nie jest zapisywane — zob. [Odczytanie posiłku ze zdjęcia](nutrition.md#odczytanie-posiłku-ze-zdjęcia) |
| Pytania do asystenta | Zależy | przy Claude tak, do Anthropic; przy modelu lokalnym tylko pod wybrany adres — patrz niżej |
| To, co odczyta program podłączony przez MCP | Zależy | decyduje ten program: jeśli wysyła odczytane dane do modelu w internecie, jak Claude Desktop do Anthropic, opuszczają komputer; pozycje GPS nigdy mu nie są przekazywane. Zob. [Podłączanie innego programu](mcp.md) |
| Cokolwiek innego | Nie | — |

Każde z tych zapytań podaje nazwę aplikacji, jej wersję i sposób kontaktu z
projektem, bo Open Food Facts i OpenStreetMap o to proszą. Nic w nim nie dotyczy
Ciebie.

W **trybie offline** nie dzieje się nic z powyższych. Elementy, które
nawiązałyby połączenie, są ukryte, a nie pozostawione, by się nie udały.

## Asystent

Jeśli wybierzesz **Claude**, każde pytanie jest wysyłane do Anthropic razem z
dotychczasową rozmową i **każdą liczbą, którą asystent odczytał, żeby
odpowiedzieć**: czasami i dystansami aktywności, dziennikiem, masą ciała oraz
wierszami każdego zapytania SQL, które zadał. Nigdy pozycja GPS: żadna funkcja,
którą asystent może wywołać, jej nie zwraca. Ekran Asystent mówi to nad każdą
rozmową.

Jeśli wybierzesz **model lokalny**, to samo trafia pod podany adres i nigdzie
indziej; gdy ten adres jest na tym komputerze, nic go nie opuszcza.

Sama rozmowa nie jest nigdzie zapisywana na dysku, a klucz API Claude jest
przechowywany wyłącznie w systemowym pęku kluczy — nigdy w bazie, kopii
zapasowej, eksporcie ani dzienniku. W trybie offline można używać tylko modelu na
tym komputerze.

## Gdzie są Twoje pliki

**Twoje dane** — baza, tokeny logowania do Garmina, logi i pobrane już fragmenty
mapy ulic (w folderze `cache` w środku, z którego widać, jakie obszary miały
otwierane przez Ciebie trasy; usunięcie tego folderu jest bezpieczne, a fragmenty
zostaną pobrane ponownie, gdy będą potrzebne):

- Windows: `C:\Users\<ty>\AppData\Local\open-garmin-insights\`
- Linux: `~/.local/share/open-garmin-insights/`

**Pliki, które masz znaleźć** — kopie zapasowe i eksporty:

- `<Twój folder Dokumenty>\open-garmin-insights\`

Ekran Dane pokazuje dokładne ścieżki, a **Otwórz folder** obok każdej z nich
otwiera ją we własnym menedżerze plików Twojego komputera.

## Eksporty nie są zabezpieczone

Gdy eksportujesz dane do CSV albo JSON, plik **nie jest zaszyfrowany**. Każdy,
kto go otworzy, przeczyta wszystko, co w nim jest, łącznie z dokładnymi
miejscami, w których Twoje aktywności się zaczynały i kończyły — a to u
większości osób oznacza dom.

Aplikacja ostrzega przed zapisaniem pliku, a ostrzeżenie jest powtórzone w samym
pliku. Po zapisaniu jest to już zwykły Twój plik: gdzie go trzymasz, komu go
wyślesz i co zrobi z nim Twój dysk w chmurze, to Twoja odpowiedzialność.
[Jak eksportować, krok po kroku](export.md).

Kopia zapasowa zapisywana do folderu w chmurze to co innego: te są zawsze
szyfrowane hasłem, które wybierasz.

Aplikacja próbuje ustalić, czy folder z kopiami zapasowymi jest
jednym z tych, które Twój dysk w chmurze synchronizuje z serwerem — w systemie
Windows folder Dokumenty często leży w OneDrive, choć nigdy tego nie
wybierałeś, a Dysk Google, Dropbox, Nextcloud i Syncthing mają własne foldery.
Jeśli okaże się, że to jeden z nich, hasło przestaje być opcjonalne, a
aplikacja mówi, który folder rozpoznała i dlaczego teraz go wymaga. Może się
kierować wyłącznie położeniem folderu, więc jeśli synchronizujesz kopie z innym
komputerem w inny sposób, ustaw hasło samodzielnie.

**Jeśli zgubisz to hasło, tych kopii nie otworzy nikt — ani Ty, ani my, ani
ktokolwiek inny.** Nie ma resetu ani odzyskiwania, bo kopia, którą ktoś obcy
mógłby odblokować, niczego by nie chroniła. Aplikacja mówi o tym przy
ustawianiu hasła i proponuje przypomnienie, które możesz wydrukować i trzymać
przy innych dokumentach albo zapisać w menedżerze haseł.

Późniejsza zmiana hasła dotyczy wyłącznie **nowych** kopii. Pliki, które już
leżą w folderze, zachowują hasło, którym zostały zapisane, dopóki nie zostaną
nadpisane w zwykłym trybie.

## Mapy i filmy z trasy

Trasa zwykle zaczyna się i kończy pod Twoimi drzwiami, dlatego każda mapa trasy
ukrywa fragment śladu w ustalonej odległości od pierwszego i ostatniego punktu,
podobnie jak każdy film i obraz z trasy. Ta odległość to 300 metrów,
dopóki jej nie zmienisz, a wyłączenie jej jest świadomym wyborem z wyraźnie
opisanym skutkiem: zobacz [Prywatność trasy](settings.md#prywatność-trasy).

Ukryty fragment w ogóle nie trafia na ekran, a nie jest jedynie zasłonięty. Nadal
jest w bazie, bo tak zapisał go zegarek, więc [kopia zapasowa](backup.md) i
[zwykły eksport](export.md) zawierają cały ślad -- eksport mówi o tym, zanim
zostanie zapisany.

[Film albo obraz z trasy](activities.md#trasa-jako-film-albo-obraz) powstaje w
przeglądarce i jest zapisywany w folderze eksportów na Twoim komputerze.
Aplikacja nigdy nigdzie go nie wysyła i nie jest połączona z żadnym serwisem
społecznościowym: co dalej stanie się z plikiem, decydujesz Ty. Zanim cokolwiek
powstanie, okno mówi, co będzie w pliku: trasa bez ukrytego odcinka,
dyscyplina, data i kilka liczb, bez nazwy, bez tętna i bez mapy. Gdy odległość
prywatności jest wyłączona, okno mówi wytłuszczonym tekstem, że w pliku jest cała
trasa, łącznie z Twoimi drzwiami.

Ukrycie tego odcinka utrudnia znalezienie Twoich drzwi, ale nie uniemożliwia.
Ukryty obszar jest kołem, a każda pokazana część trasy zaczyna się i kończy na
jego brzegu, więc ktoś, kto dopasuje kształt trasy do mapy i zada sobie trud
pomiaru, może wyznaczyć środek tego koła. Ten środek **nie** jest Twoimi
drzwiami: aplikacja przesuwa go w bok, najwyżej o połowę wybranej odległości
(150 metrów przy domyślnych 300), w kierunku i o wartość, które zna tylko Twoja
kopia aplikacji, i o tyle samo powiększa koło, więc nic w wybranej przez Ciebie
odległości nigdy nie jest pokazane. Z samego koła można się więc dowiedzieć
najwyżej tego, że Twoje drzwi są gdzieś w obrębie tej połowy odległości od
środka, a mapa ulic w tym miejscu zawęża to dalej.

Co warto wiedzieć:

- **Liczby w filmie i na obrazie dotyczą tylko pokazanej części.** Dystans,
  czas, średnia i suma podejść zaczynają od zera tam, gdzie trasa się pojawia,
  kończą tam, gdzie się kończy, i nic nie przybywa tam, gdzie po drodze ukryto
  odcinek. Bieg na 7,89 km może więc pokazać 7,2 km. Liczone od prawdziwego
  startu, mówiłyby komuś, o ile cofnąć się od pierwszego pokazanego punktu, żeby
  dojść do Twoich drzwi. Gdy odległość prywatności jest wyłączona, to są liczby
  całej aktywności.
- **Kierunek nie jest ukryty.** Pierwsza pokazana część trasy wskazuje drogę,
  którą trasa wychodzi z ukrytego obszaru, więc widać ulicę. Żadne ukryte koło
  tego nie zmieni.

- **Tajna wartość, która przesuwa koło, jest przechowywana w Twojej bazie** i
  trafia do [kopii zapasowych](backup.md), więc przywrócona kopia ukrywa trasy
  dokładnie tak jak wcześniej. Nigdy nie trafia do zwykłego eksportu, a asystent
  nie może jej odczytać.
- **Zmiana odległości** przesuwa środek gdzie indziej. Film zrobiony przy jednej
  odległości i drugi przy innej dają komuś dwa obszary, a Twoje drzwi leżą tam,
  gdzie się nakładają, więc najlepiej wybrać odległość raz i jej nie zmieniać.

Trasa, która zaczyna się i kończy gdzie indziej niż w domu, nie zdradza, gdzie
mieszkasz.
