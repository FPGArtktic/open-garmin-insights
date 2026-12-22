# Twoja masa ciała

Ten ekran robi trzy rzeczy: zapisuje, ile ważysz, wypisuje to, co już zapisano,
i rysuje, jak ta wartość zmieniała się przez ostatnie tygodnie.

![Ekran Masa ciała](../../images/weight-pl.png)

## Zapisywanie masy ciała

1. Sprawdź dzień u góry po lewej. Ekran otwiera się na dzisiaj.
2. Jeśli wpisujesz masę z wcześniejszego dnia, naciskaj strzałkę **‹**, aż
   pokaże się właściwa data. Strzałka **›** nie przejdzie dalej niż dzisiaj.
3. Wpisz swoją masę w pole **Masa**. Jednostka obok pola — `kg` albo `lb` — jest
   tą, na którą aplikacja jest aktualnie ustawiona, i w niej wpisujesz.
4. Jeśli znasz procent tkanki tłuszczowej, wpisz go w pole obok. Możesz je
   zostawić puste.
5. Naciśnij **Zapisz**.

Pojawi się napis *Zapisano.*, a dzień trafi do dziennika poniżej.

**Przycisk Zapisz pozostaje wyszarzony**, dopóki nie ma czego zapisać: puste
pole to nie jest masa równa zeru, a wartość, której aplikacja nie przechowa —
zero, liczba ujemna albo cokolwiek od 500 kg wzwyż — zostawia przycisk
niedostępnym, zamiast pokazywać błąd po jego naciśnięciu.

**Przecinek działa jak kropka dziesiętna.** Jeśli wpiszesz `81,5`, to jest 81,5.
Aplikacja pisze przecinek po polsku, więc czyta go w obu językach.

## Poprawianie wpisu

Zapisz ten sam dzień jeszcze raz, z właściwą wartością. Drugi wpis zastępuje
pierwszy, nie staje obok niego. Możesz to robić dowolnie często.

Żeby usunąć wartość całkiem, naciśnij **Usuń** w jej wierszu w dzienniku i
potwierdź. Potwierdzenie mówi dokładnie, co zniknie.

## Dwie wartości dla jednego dnia

Jeden dzień może mieć więcej niż jedną masę ciała. Jeśli waga przysyła Twoją
masę przez Garmina, a Ty dodatkowo wpiszesz swoją, ten dzień ma dwie.

Aplikacja pokazuje **tę, którą wpisałeś**, bo była zamierzona. Pod nią, mniejszym
szarym drukiem, pisze, co zapisało drugie źródło — tak:

> 79,0
> Zapisano też: Garmin 79,4 kg

Nic nie jest ukrywane i nic nie jest wyrzucane. Jeśli usuniesz wartość, którą
wpisałeś, w jej miejscu znowu pojawi się ta z wagi.

**Wartości nigdy nie są mieszane.** Jeśli waga zapisała 79,4 kg przy 18 %
tkanki tłuszczowej, a Ty wpisałeś 79,0 kg bez tkanki tłuszczowej, ekran pokaże
79,0 kg i *żadnej* wartości tkanki tłuszczowej — nie 79,0 z 18 % z wagi, bo to
opisywałoby pomiar, którego nikt nigdy nie wykonał.

Stąd można usunąć tylko wartość wpisaną ręcznie. Wartość, która przyszła z
synchronizacji, nie ma przycisku **Usuń**, bo jej usunięcie i tak zostałoby
cofnięte przy następnej synchronizacji.

## Trend

Wykres rysuje każdy dzień, dla którego jest masa ciała, a przez te dni — kreskowaną
linię, kiedy jest ich dość.

Pod wykresem dwa zdania:

- Zmiana w obrębie faktycznie zmierzonych dni, ze znakiem — na przykład
  *−2,0 kg przez 39 dni*. **Przez dni zmierzone, nie przez całe okno**: jeśli
  ważysz się w czterdziestu dniach wewnątrz okna dziewięćdziesięciodniowego, to
  jest zmiana przez te czterdzieści.
- *Żaden kierunek nie jest tu nazwany lepszym.*

To drugie zdanie jest celowe. Każdy inny trend w tej aplikacji mówi, który
kierunek jest dobry — niższe tętno spoczynkowe, wyższa zmienność rytmu serca.
Masa ciała tak nie działa. To samo pół kilograma jest dla jednej osoby sukcesem,
a dla drugiej stratą, i aplikacja nie rozstrzyga, kim jesteś. Podaje liczbę i
kierunek, i tyle.

### Kiedy linia nie jest rysowana

Poniżej siedmiu zmierzonych dni nie ma linii, są tylko same dni, a ekran pisze,
ilu dni potrzeba. Linia przez cztery dni jest rysunkiem czterech ostatnich
pryszniców, a nie tego, co zrobiłeś: masa ciała zmienia się z ilością wody w
organizmie o wiele bardziej niż z treningiem, więc garstka dni nie pokaże trendu
i aplikacja nie będzie udawać, że pokazuje.

## Okno

Pole **Okno** nad wykresem wybiera, jak daleko wstecz patrzeć: 30, 90 albo 365
dni. Zmienia i wykres, i listę.

Lista pokazuje naraz najwyżej 200 dni. Jeśli okno zawiera ich więcej, napisze o
tym pod spodem, a wykres powyżej i tak narysuje wszystkie.

## Jednostki

Przełączenie **Metryczne** / **Imperialne** u góry okna zmienia tylko to, jak
pokazywana jest każda masa ciała, i nic poza tym. Twoje wagi zawsze są
przechowywane w kilogramach; funty to sposób ich odczytania.

Przeliczenie jest dokładne w obie strony. Jeśli wpiszesz 165 lb, zamkniesz
aplikację i wrócisz, nadal będzie tam 165 lb — a nie 164,9.

## Co wypełnia ten ekran dzisiaj

Wszystko na nim działa ręcznie, już teraz, bez konta i bez połączenia.
Połączenie z Garminem **nie** przynosi jeszcze mas ciała: masa zapisana przez
wagę Garmin zostaje na razie w Garmin Connect, a tutaj pojawiają się tylko te
wpisane ręcznie.

Pliki aktywności z zegarka nie zawierają masy ciała, więc ich wgranie nie
wypełnia tego ekranu.

## Tryb offline

Ten ekran jest identyczny przy wyłączonym internecie. Waga łazienkowa i
klawiatura nie potrzebują połączenia.
