# Wykresy

Ekran **Wykresy** rysuje wybrane przez Ciebie wykresy obok siebie i zapamiętuje
ten wybór jako *układ* -- nazwaną listę wykresów. Układ pamięta tylko, które
wykresy zawiera i w jakiej kolejności, nigdy liczby, więc zawsze pokazuje
dzisiejsze dane w jednostkach i języku, których używasz dziś.

![Ekran Wykresy](../../images/charts-pl.png)

## Dodawanie wykresu

1. W części **Dodaj wykres** wybierz **Co pokazać**. Lista jest podzielona na
   grupy: trening, regeneracja, ciało i energia.
2. Wybierz **Okres**: liczbę tygodni dla sumy tygodniowej, liczbę dni dla
   wartości dziennej. Okres zawsze kończy się dzisiaj.
3. Dla tygodniowej sumy treningu możesz też wybrać **Sport**. **Wszystkie sporty
   razem** dodaje wszystkie sporty w jeden słupek.
4. Naciśnij **Dodaj wykres**.

Wykres pojawi się poniżej. Układ mieści najwyżej dwanaście wykresów.

## Jak czytać wykres

- **Słupek to suma za okres**: dystans z tygodnia, energia z dnia. Zaczyna się
  od zera. Tydzień bez aktywności ma słupek zerowy; dzień bez wpisów w dzienniku
  nie ma słupka wcale, bo dzień, którego nikt nie zapisał, to nie dzień, w którym
  nic nie zjedzono.
- **Kropka to pomiar z jednego dnia**: tętno spoczynkowe, masa ciała. Kropki nie
  są łączone, bo linia między dwoma ważeniami mówiłaby coś o dniach pomiędzy
  nimi, których nikt nie zmierzył.
- **Przerywana linia to trend**, rysowany tak samo jak na ekranach Regeneracja i
  Masa ciała, i tylko wtedy, gdy zmierzonych dni jest dość. Poniżej tej liczby
  wykres mówi, ilu dni trend potrzebuje i ile ich jest.
- Jednostka jest podana obok nazwy każdego wykresu. Ostatni tydzień albo
  dzisiejszy dzień jeszcze trwa; wykres to mówi, bo jego słupek może urosnąć.
- Energia zapisana jako szacunek jest wliczona w słupek, a wykres mówi, w ilu
  dniach tak było.

Nie ma wykresu tempa ani efektywności ze wszystkich treningów razem. Linia przez
każdy bieg mieszałaby biegi spokojne z mocnymi, dlatego te trendy są rysowane w
obrębie jednego rodzaju treningu: zobacz
[Twój postęp w obrębie jednego rodzaju](activities.md#twój-postęp-w-obrębie-jednego-rodzaju).

## Zapisywanie układu

1. Wpisz nazwę w polu **Nazwa**.
2. Naciśnij **Zapisz**.

Pojawi się *Zapisano*. Przy następnym otwarciu ekranu otworzy się ostatnio
zapisany układ. Aby otworzyć inny, wybierz go w polu **Układ**; aby zacząć nowy,
wybierz **Nowy układ**.

**Zapisz jako nowy układ** zostawia otwarty układ bez zmian i zapisuje kopię pod
nową nazwą. Dwa układy nie mogą mieć tej samej nazwy; ekran powie o tym, jeśli
spróbujesz.

## Przestawianie i usuwanie wykresów

Każdy wykres ma w prawym górnym rogu trzy przyciski: **‹** przesuwa go
wcześniej, **›** dalej, a kosz go usuwa. Wszystkie trzy działają z klawiatury:
naciskaj Tab, aż przycisk zostanie wyróżniony, potem Enter. Zmiany są zachowane
dopiero po naciśnięciu **Zapisz**.

**Usuń układ** usuwa sam układ, po wcześniejszym pytaniu. Żadna liczba nie
zostaje usunięta: wykresy można w każdej chwili dodać ponownie.

## Układ, którego nie da się pokazać

Układ zapisany przez nowszą wersję aplikacji, na przykład przywrócony z kopii
zapasowej zrobionej gdzie indziej, może zawierać coś, czego ta wersja nie potrafi
narysować. Ekran mówi wtedy o tym, zamiast przestać działać:

- cały układ, którego nie da się odczytać, jest pokazany z uwagą i nie można go
  nadpisać, tylko usunąć;
- pojedynczy wykres, którego nie da się narysować, zostaje na swoim miejscu z
  uwagą, a **Zapisz** pozostaje wyszarzone, dopóki go nie usuniesz, więc nic nie
  znika bez Twojej wiedzy.
