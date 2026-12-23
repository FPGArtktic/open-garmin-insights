# Pytania do asystenta

Asystent odpowiada zwykłymi zdaniami na pytania o Twoje własne dane: jak szło
bieganie w tym miesiącu, co jadłeś wczoraj, czy masa ciała się zmienia. Odczytuje
te same liczby, które pokazują pozostałe ekrany, i pod każdą odpowiedzią wypisuje,
co odczytał.

Nie jest potrzebny. Każdy inny ekran działa bez niego, a dopóki nie wybierzesz
modelu, ten ekran mówi tylko, gdzie go wybrać.

![Ekran Asystent](../../images/assistant-pl.png)

## Zanim zaczniesz

Asystent potrzebuje modelu, czyli programu, który pisze odpowiedzi. Wybierasz go
w **Ustawieniach**, w panelu **Asystent**, i są dwa rodzaje (zob.
[Ustawienia](settings.md#wybór-modelu-dla-asystenta)):

- **Model lokalny**, działający na Twoim komputerze w programie, który
  instalujesz osobno, na przykład w Ollamie. Twoje pytania zostają na komputerze.
- **Claude**, płatna usługa firmy Anthropic, w internecie. Potrzebuje klucza API —
  hasła dla programów — z Twojego konta Anthropic, a pytania są tam wysyłane.

Ten sam model lokalny może też odczytać zdjęcie posiłku w dzienniku, jeśli widzi
obrazy i działa na tym komputerze (zob.
[Odczytanie posiłku ze zdjęcia](nutrition.md#odczytanie-posiłku-ze-zdjęcia)).
Claude nigdy nie jest do tego używany.

## Zadawanie pytania

1. Otwórz **Asystent** w menu po lewej. Panel **Rozmowa** mówi, który model
   odpowiada.
2. Wpisz pytanie w polu **Pytanie**.
3. Naciśnij **Zapytaj** albo Ctrl+Enter. Podczas pracy modelu przycisk pokazuje
   **Odpowiada…**; model lokalny może potrzebować minuty, a za pierwszym razem
   dużo dłużej, bo się wczytuje.
4. Odpowiedź pojawi się pod pytaniem. Następne pytanie zadaj w tym samym polu:
   asystent pamięta, co padło wcześniej w rozmowie.

## Co jest pod każdą odpowiedzią

Pod każdą odpowiedzią, która wymagała Twoich danych, jest wiersz w rodzaju
**1 wywołanie narzędzia**. Kliknij go, żeby zobaczyć, co asystent odczytał: nazwę
każdej wywołanej funkcji, na przykład `weight_trend` albo `nutrition_day`, i o co
prosił. Tak można sprawdzić, skąd wzięła się liczba.

Wywołanie oznaczone jako **odmowa** to takie, które aplikacja odrzuciła, na
przykład pytanie o dzień zapisany w złym formacie. Model widzi odmowę i zwykle
poprawia się w tej samej odpowiedzi.

## Gdy odpowiedź urywa się wcześniej

- **Odpowiedź urwała się na limicie długości.** Model napisał więcej, niż mieści
  jedna odpowiedź. Poproś o mniej naraz.
- **Model odmówił odpowiedzi na to pytanie.** Odmówił sam model.
- **Asystent zatrzymał się po 8 zapytaniach, nie kończąc odpowiedzi.** Czytał
  dalej, nie dochodząc do odpowiedzi. Zadaj węższe pytanie: o tydzień zamiast
  roku, o jeden posiłek zamiast miesiąca.

## Rozmowa nie jest zapisywana

Rozmowa istnieje tylko w działającej aplikacji. Zamknięcie aplikacji albo wybór
innego modelu w Ustawieniach ją kończy i nic z niej nie trafia na dysk — ani do
bazy, ani do kopii zapasowej, ani do eksportu. **Nowa rozmowa** zaczyna od nowa w
dowolnej chwili.

## Czego nie zrobi

- **Nie wymyśli wartości energetycznej ani składników.** Każda kaloria i każdy
  gram, które podaje, pochodzą z Twojego dziennika albo Twoich produktów. Danie,
  którego nie ma w żadnym z nich, dostajesz jako listę kandydatów albo pytanie, a
  wpis, który doda jako szacunek, jest oznaczony w dzienniku jako „do
  potwierdzenia”, dopóki go nie zaakceptujesz albo nie poprawisz.
- **Nie udzieli porady medycznej.** Przy bólu, kontuzji albo niepokojącym wyniku
  odeśle do lekarza.
- **Nie uzupełni brakujących danych.** Gdy dni albo treningów jest za mało, żeby
  cokolwiek powiedzieć, mówi to wprost.
- **Nie zaproponuje jedzenia poniżej Twoich własnych celów**, chyba że poprosisz
  o ich zmianę.

Te zasady są częścią aplikacji, a nie tylko instrukcji dla modelu, więc model,
który zignoruje instrukcje, i tak nie wpisze do dziennika zmyślonej liczby.

## Dokąd trafiają Twoje pytania

Przy modelu lokalnym na tym komputerze — nigdzie. Przy Claude Twoje pytania,
dotychczasowa rozmowa i każda liczba, którą asystent odczytał, żeby odpowiedzieć,
są wysyłane do Anthropic — ale nigdy pozycja GPS, bo żadna funkcja, którą asystent
może wywołać, jej nie zwraca. Zob. [Twoja prywatność](privacy.md#asystent).
