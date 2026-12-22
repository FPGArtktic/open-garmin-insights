# Podłączenie konta Garmin

Po zalogowaniu aplikacja pobiera Twoje dane z **Garmin Connect** — strony
internetowej i aplikacji na telefon Garmina, do których zegarek wysyła wszystko,
co zapisze. Pobiera cztery rodzaje danych:

- **Aktywności** — każdy bieg, przejazd, wypłynięcie czy inny trening, jako
  oryginalny plik zapisany przez zegarek. Pojawiają się na ekranie Aktywności.
- **Podsumowania dnia** — kroki, dystans, piętra, spalona energia, tętno
  spoczynkowe, stres, Body Battery i minuty intensywności, jeden wiersz na dzień.
- **Sen** — kiedy zasnąłeś i kiedy się obudziłeś, oraz jak podzieliła się noc.
- **Zmienność rytmu serca** — nocny pomiar wykonywany przez zegarek i jego
  zwykły dla Ciebie zakres.

Trzy ostatnie wypełniają ekran Regeneracja. Wgrywanie plików aktywności nigdy
by tego nie zrobiło, bo zegarek nie umieszcza tych danych w plikach.

Aplikacja **tylko odczytuje**. Niczego na Twoim koncie Garmin nie zmienia, nie
usuwa ani nie publikuje.

![Panel Garmin Connect po synchronizacji](../../images/garmin-pl.png)

## Zanim zaczniesz

- Potrzebujesz adresu e-mail i hasła, których używasz w Garmin Connect.
- Jeśli przy logowaniu konto prosi o kod (Garmin nazywa to weryfikacją
  dwuetapową), miej pod ręką telefon albo skrzynkę, na które przychodzi.
- **Tryb offline** musi być wyłączony. W trybie offline panel tylko o tym
  informuje, bo aplikacja nie łączy się wtedy z niczym.

Garmin nie udostępnia programom takim jak ten publicznego sposobu na odczyt
konta, więc aplikacja korzysta z **nieoficjalnego**, przez bibliotekę, którą
inni utrzymują właśnie w tym celu. Jeśli Garmin zmieni sposób, w jaki odpowiada,
synchronizacja przestanie działać do czasu aktualizacji aplikacji. Wgrywanie plików z zegarka działa
niezależnie od tego, co zrobi Garmin, więc Twoje dane nigdy nie utkną.

## Logowanie

1. Otwórz **Dane** w menu po lewej stronie.
   Panel **Garmin Connect** jest na górze ekranu.
2. Wpisz adres e-mail konta Garmin w pierwszym polu.
3. Wpisz hasło do konta Garmin w drugim polu.
4. Naciśnij **Zaloguj**.
   Jeśli panel pokazuje teraz **Ostatnia próba** i **Następna synchronizacja**,
   jesteś zalogowany; przejdź do *Pierwsza synchronizacja*.
5. Jeśli zamiast tego panel prosi o **Kod od Garmin**, otwórz e-mail albo SMS,
   który Garmin właśnie wysłał.
6. Wpisz kod i naciśnij **Potwierdź**.
   Panel pokazuje **Ostatnia próba** i **Następna synchronizacja**: jesteś
   zalogowany.

Jeśli kod zostanie odrzucony albo wpisanie go zajmie dłużej niż 10 minut, panel
to napisze i znów pokaże formularz logowania. Zacznij od kroku 2; Garmin wyśle
nowy kod.

## Co dzieje się z hasłem

Hasło jest wysyłane do Garmina **jeden raz**, żeby się zalogować, i znika z
formularza w chwili, gdy Garmin odpowie — niezależnie od tego, czy je przyjął.

**Nie jest nigdzie zapisywane**: ani w bazie danych, ani w dzienniku, ani w
kopii zapasowej. Po udanym logowaniu Garmin odsyła *token*, czyli długi kod,
który pozwala aplikacji odczytywać konto bez hasła. Tylko on zostaje, w pliku w
folderze danych aplikacji, który może otworzyć tylko Twoje konto użytkownika.
Nigdy nie trafia do kopii zapasowej ani eksportu, więc po przywróceniu kopii na
innym komputerze logujesz się ponownie.

## Pierwsza synchronizacja

Zaraz po zalogowaniu pierwsza synchronizacja rusza sama, a panel pokazuje jej
postęp. Później w każdej chwili możesz też nacisnąć **Synchronizuj teraz**.

Pierwsza synchronizacja sięga **90 dni** wstecz, dzień po dniu i rodzaj danych
po rodzaju — to około 270 zapytań do Garmina i jeden plik na każdą aktywność —
więc trwa. Ile dokładnie, jeszcze nie zmierzono. Pasek pokazuje, ile kroków
wykonano.

- Możesz opuścić ekran. Synchronizacja trwa dalej, a panel znów ją pokaże, gdy
  wrócisz.
- **Anuluj** zatrzymuje ją przed kolejnym zapytaniem do Garmina. Każdy dzień,
  który już zapisała, zostaje, a następna synchronizacja zaczyna od tego
  miejsca.

Po zakończeniu panel podaje, ile aktywności zaimportowano i ile dziennych
odczytów zapisano. Każda aktywność pojawia się też w historii importu niżej na
ekranie, pod nazwą `garmin-` i numerem.

Aktywność, którą już wgrałeś z zegarka, zostaje rozpoznana i **nie** jest
importowana drugi raz.

## Później

Aplikacja synchronizuje się sama **co 6 godzin**, dopóki jest uruchomiona. Aby
to zmienić, otwórz **Ustawienia** i wybierz inny odstęp w polu **Synchronizacja z
Garmin**.

Każda synchronizacja pobiera tylko nowe dane oraz jeszcze raz trzy ostatnie dni:
zegarek często dociera do Garmina kilka godzin po nocy czy biegu, które zapisał,
a ponowne pobranie tych dni łapie to, co przyszło z opóźnieniem. Dzisiejszy
dzień też jest pobierany, ale za pełny uznaje się go dopiero od jutra.

Panel podaje dla każdego rodzaju danych ostatni pełny zapisany dzień.

## Gdy coś pójdzie nie tak

Panel mówi prostymi słowami, co się stało. Najczęstsze przypadki:

- **Wstrzymana przez Garmin.** Garmin poprosił aplikację, żeby zwolniła. Czeka
  godzinę przed kolejną próbą, potem dwie, potem cztery i tak dalej, aż do doby.
  Nie musisz nic robić.
- **Logowanie odrzucone.** Garmin nie przyjmuje już logowania — na przykład po
  zmianie hasła do konta Garmin. Synchronizacja się zatrzymuje, a formularz
  logowania pojawia się znowu. Zaloguj się jeszcze raz.
- **Garmin nieosiągalny.** Nie działało połączenie z internetem albo sam Garmin.
  Następna próba nastąpi o zwykłej porze.

W każdym przypadku wszystko, co już pobrano, zostaje, a reszta aplikacji działa
dalej.

## Wylogowanie

1. Naciśnij **Wyloguj z Garmin** na dole panelu.
   Okno wyjaśni, co się stanie.
2. Naciśnij **Wyloguj**.
   Formularz logowania pojawia się znowu.

Logowanie zostaje usunięte z tego komputera, a synchronizacja się zatrzymuje.
**Wszystko, co już pobrano, zostaje.** Garmin nie jest o tym powiadamiany; aby
znów synchronizować, zaloguj się ponownie.

## Czego się nie pobiera

- **Masy ciała** zapisanej przez wagę Garmin aplikacja jeszcze nie pobiera. Nie
  dotyczy to mas wpisanych ręcznie na ekranie Masa ciała.
- **Aktywność bez oryginalnego pliku** — na przykład wpisana ręcznie na stronie
  Garmina — nie ma czego zaimportować. W historii importu pojawia się jako
  nieobsługiwana.
