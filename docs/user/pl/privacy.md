# Twoja prywatność: co jest zapisywane i co opuszcza komputer

W skrócie: **Twoje dane zostają na Twoim komputerze**, a jedyne pliki, które go
opuszczają, to te, które świadomie wyeksportujesz i sam gdzieś wyślesz.

## Co opuszcza Twój komputer

| | Opuszcza? | Kiedy |
|---|---|---|
| Aktywności, masa ciała, posiłki | Nie | — |
| Hasło do Garmina | Nie | użyte raz przy logowaniu i odrzucone |
| Zapytania do Garmin Connect | Tak | tylko przy synchronizacji i tylko jeśli podłączysz konto |
| Wyszukiwanie produktów | Tak | tylko gdy szukasz w bazie Open Food Facts |
| Kafelki mapy | Tak | tylko gdy otworzysz mapę |
| Pytania do asystenta | Zależy | patrz niżej |
| Cokolwiek innego | Nie | — |

W **trybie offline** nie dzieje się nic z powyższych. Elementy, które
nawiązałyby połączenie, są ukryte, a nie pozostawione, by się nie udały.

## Asystent

Jeśli wybierzesz Claude, Twoje pytanie i dane potrzebne do odpowiedzi trafiają do
Anthropic. Jeśli wybierzesz model lokalny, nic nie opuszcza Twojego komputera.
Aplikacja pokazuje, który jest używany, a w trybie offline dostępny jest wyłącznie
model lokalny.

## Gdzie są Twoje pliki

**Twoje dane** — baza, tokeny logowania do Garmina, logi:

- Windows: `C:\Users\<ty>\AppData\Local\open-garmin-insights\`
- Linux: `~/.local/share/open-garmin-insights/`

**Pliki, które masz znaleźć** — kopie zapasowe i eksporty:

- `<Twój folder Dokumenty>\open-garmin-insights\`

Ekran Dane pokazuje dokładne ścieżki i potrafi otworzyć folder za Ciebie.

## Eksporty nie są zabezpieczone

Gdy eksportujesz dane do CSV albo JSON, plik **nie jest zaszyfrowany**. Każdy,
kto go otworzy, przeczyta wszystko, co w nim jest, łącznie z dokładnymi
miejscami, w których Twoje aktywności się zaczynały i kończyły — a to u
większości osób oznacza dom.

Aplikacja ostrzega przed zapisaniem pliku, a ostrzeżenie jest powtórzone w samym
pliku. Po zapisaniu jest to już zwykły Twój plik: gdzie go trzymasz, komu go
wyślesz i co zrobi z nim Twój dysk w chmurze, to Twoja odpowiedzialność.

Kopia zapasowa zapisywana do folderu w chmurze to co innego: te są zawsze
szyfrowane hasłem, które wybierasz.

## Mapy i filmy z trasy

Trasa zwykle zaczyna się i kończy pod Twoimi drzwiami, dlatego każda mapa i każdy
film ukrywa fragment śladu w ustalonej odległości od pierwszego i ostatniego
punktu. Ta odległość to 300 metrów, dopóki jej nie zmienisz, a wyłączenie jej
jest świadomym wyborem z wyraźnie opisanym skutkiem.

Aplikacja nigdy nigdzie nie wysyła filmu. Zapisuje plik, a Ty decydujesz, co
dalej.
