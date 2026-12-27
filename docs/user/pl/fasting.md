# Licznik postu

Ekran **Post** liczy, ile czasu minęło od rozpoczęcia postu i ile zostało do
ustawionego celu. Zakończony post trafia na zwykłą listę poprzednich postów.

![Ekran Post](../../images/fasting-pl.png)

## Rozpoczęcie postu

1. Wybierz **Post** w menu po lewej stronie.
2. W części **Cel** naciśnij jeden z przycisków: **16 godzin**, **18 godzin**,
   **20 godzin** albo **23 godziny**. Naciśnij **Bez celu**, żeby liczyć w górę
   bez wyznaczonego końca, albo **Inny**, żeby wpisać dowolną liczbę godzin od 1
   do 168.
3. Naciśnij **Zacznij teraz**.

Licznik pojawia się od razu.

**Za pierwszym razem nic nie jest wybrane za Ciebie.** Przycisk **Zacznij
teraz** pozostaje wyszarzony, dopóki nie wybierzesz celu albo **Bez celu**, bo
aplikacja nie decyduje, jak długo pościsz. Następnym razem zaznaczony jest już
cel użyty ostatnio. To Twój własny wybór, zaproponowany ponownie.

### Jeśli post zaczął się wcześniej

Często licznik włącza się jakiś czas po ostatnim posiłku.

1. Naciśnij **Zaczął się wcześniej**.
2. Pojawi się pole **Początek** ustawione na bieżącą minutę. Zmień je na chwilę,
   w której skończył się ostatni posiłek. Czas jest w strefie czasowej Twojego
   komputera.
3. Naciśnij **Zacznij od tej chwili**.

Chwila późniejsza niż teraz zostanie odrzucona, tak samo jak chwila wypadająca w
trakcie już zapisanego postu.

## W trakcie postu

Pierścień zapełnia się w stronę celu. Czas w jego środku to czas, który
upłynął. Obok można odczytać:

- **Upłynęło**: jak długo post trwa do tej pory.
- **Pozostało**: ile zostało do celu. Po przekroczeniu celu ten wiersz zmienia
  się na **Ponad cel** i liczy w górę.
- **Cel** i **Początek**.

Po przekroczeniu celu pierścień pozostaje pełny. Przy poście **Bez celu**
pierścień jest pusty i liczy się tylko czas.

**Możesz zamknąć aplikację.** Licznik nie ma własnego zegara. Pamięta, kiedy
post się zaczął, i z tego wylicza czas, więc zamknięcie okna, ponowne
uruchomienie komputera ani noc zmiany czasu go nie zaburzą. Post od 20:00 do
12:00 w noc, w której cofa się zegarki, trwa 17 godzin, a nie 16, które pokazuje
zegar na ścianie.

## Zakończenie postu

Naciśnij **Zakończ post**. Post przechodzi do części **Poprzednie posty** razem
z długością i celem, do którego był liczony.

## Poprawianie postu

Naciśnij **Popraw** przy trwającym poście albo w wierszu listy **Poprzednie
posty**. Możesz zmienić początek, koniec, cel i notatkę. Naciśnij **Zapisz**.

Obowiązują te same zasady co przy rozpoczęciu: koniec musi wypadać po początku,
żadna chwila nie może być późniejsza niż teraz, a dwa posty nie mogą na siebie
zachodzić. Jeśli zmiana łamie którąś z tych zasad, okno mówi, którą.

Trwający post można zakończyć tylko przyciskiem **Zakończ post**, a nie przez
wpisanie końca w oknie **Popraw**. Jeśli post został zakończony przez pomyłkę,
usuń go i rozpocznij ponownie przyciskiem **Zaczął się wcześniej**.

Żeby całkowicie usunąć post, naciśnij **Usuń** i potwierdź. Tego nie da się
cofnąć.

## Czego licznik nie robi

Licznik pokazuje godziny i Twój cel, nic więcej. Niektóre aplikacje do postu
rysują na pierścieniu nazwane etapy, takie jak spalanie tłuszczu, ketoza czy
autofagia, przypisane do stałych godzin. Ta tego nie robi, bo żadnego z nich nie
potrafi u Ciebie zmierzyć. Nie jest to porada, czy i jak długo pościć. Jeśli
post wpływa na Twoje zdrowie, zapytaj lekarza.

Nie ma serii dni, odznak ani przypomnień. Licznik informuje, a nie pogania.

## Gdzie zapisywane są posty

Posty są zapisywane razem z resztą Twoich danych. Trafiają do każdej kopii
zapasowej i do eksportu CSV lub JSON jako tabela `fast`. Dziennik postu to
informacja o zdrowiu, więc traktuj eksport, który go zawiera, z taką samą
ostrożnością jak resztę pliku.

## Tryb offline

Ten ekran działa tak samo przy wyłączonym internecie. Zegar nie potrzebuje
połączenia.
