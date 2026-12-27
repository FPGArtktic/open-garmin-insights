# Twoje aktywności i rodzaje treningów

**Aktywności** to lista wszystkiego, co nagrałeś, od najnowszych. Naciśnij nazwę,
aby otworzyć daną aktywność: jej liczby, strefy tętna, okrążenia i wykresy tego,
co zegarek mierzył po drodze. Aktywność z GPS pokazuje swoją trasę, trening na
siłowni -- serie, a pływanie w basenie -- długości basenu.

![Jedna aktywność z wyjaśnionym rodzajem treningu](../../images/activity-pl.png)

## Rodzaj treningu

Spokojny bieg i seria szybkich odcinków różnią się z założenia, więc porównanie
jednego z drugim nic nie mówi o tym, czy forma rośnie. Dlatego każdy bieg, jazda
na rowerze i trening na wodzie dostaje **rodzaj treningu**: regeneracyjny,
spokojny, długi, tempo, progowy, interwały, sprinty albo zawody. Widać go w
kolumnie **Rodzaj** na liście i w panelu **Rodzaj treningu** aktywności.

Rodzaj wynika z tego, co zapisał zegarek, nigdy z nazwy aktywności: nazwy
wypełniają się same i często nic nie mówią. Wynika też **z porównania z twoimi
wcześniejszymi treningami** tej samej dyscypliny z 90 dni wcześniej. Tempo, które
dla jednej osoby jest spokojne, dla innej jest ciężkie, więc aplikacja nigdy nie
używa stałej liczby.

Panel mówi w jednym zdaniu, dlaczego trening dostał swój rodzaj, i podaje liczby,
których użył, na przykład: „6 odcinków pracy po około 513 m przy 4:02 /km, z
przerwami po 1:56, więc: interwały”. Pod spodem jest napisane, z iloma twoimi
wcześniejszymi treningami go porównano i z których dni.

Kilka rzeczy, które warto wiedzieć:

- **Nieokreślony to prawdziwa odpowiedź.** Trening krótszy niż 10 minut albo
  taki, dla którego jest mniej niż 5 wcześniejszych treningów tej samej
  dyscypliny do porównania, jest nieokreślony, a panel mówi, który z tych dwóch
  powodów zadziałał. Po przerwie pierwsze treningi są nieokreślone, dopóki nie
  zbierze się dość do porównania.
- **Na wodzie liczy się tylko tętno.** Nurt i wiatr poruszają łodzią znacznie
  bardziej niż wysiłek, więc trening w kajaku albo na desce ocenia się wyłącznie
  po tętnie, nigdy po prędkości.
- **Zawody nigdy nie są rozpoznawane automatycznie.** Jeśli trening był
  zawodami, wybierz to sam, jak opisano niżej.
- Spacery, wędrówki, pływanie i inne sporty nie mają rodzaju treningu, a ich
  komórka na liście jest pusta.

## Samodzielny wybór rodzaju

Jeśli rodzaj jest błędny albo trening był zawodami:

1. Otwórz aktywność.
2. W panelu **Rodzaj treningu** otwórz listę pod **Twój rodzaj** i wybierz
   rodzaj.

Wybór zapisuje się od razu. Etykieta się zmienia, panel mówi, że rodzaj został
ustawiony ręcznie i co wskazały reguły, a na liście obok rodzaju pojawia się
„(ręcznie)”. Twój wybór zostaje na stałe: ponowny import tego samego pliku ani
nowa wersja aplikacji go nie zastąpią.

Aby wrócić do odpowiedzi reguł, wybierz pierwszą pozycję na liście, **Według
reguł**.

## Trasa

Aktywność, którą zegarek nagrał z GPS, ma panel **Trasa**: drogę, którą
przebyłeś, narysowaną w kolorze dyscypliny z pozycji zapisanych przez zegarek.

![Trasa biegu z przerwą tam, gdzie się zaczyna i kończy](../../images/route-pl.png)

**Część trasy blisko startu i mety jest pominięta**, bo trasa zwykle zaczyna się
i kończy pod Twoimi drzwiami. Pod rysunkiem panel mówi, ile pominięto: co najmniej
300 metrów, jeśli tego nie zmieniłeś, a w jedną stronę więcej, żeby środek
przerwy nie wskazywał Twoich drzwi (zobacz
[Mapy i filmy z trasy](privacy.md#mapy-i-filmy-z-trasy)). Jeśli w środku biegu
mijasz własne drzwi, ten odcinek też jest pominięty, a linia po prostu się tam
urywa. Jak zmienić tę odległość, opisuje rozdział
[Ustawienia](settings.md#prywatność-trasy).

Trasa jest rysowana na mapie ulic z OpenStreetMap, podpisanej w rogu. Przybliżaj
i oddalaj przyciskami **+** i **−** albo kółkiem myszy, a mapę przesuwaj,
przeciągając ją, albo strzałkami na klawiaturze, gdy mapa jest zaznaczona.
Fragmenty mapy są pobierane przy pierwszym pokazaniu danego obszaru i zostają na
Twoim komputerze, więc ponowne otwarcie aktywności niczego nie pobiera; co to
mówi OpenStreetMap, opisuje [Co opuszcza Twój komputer](privacy.md#co-opuszcza-twój-komputer).
W trybie offline trasa jest rysowana na gładkim tle, z północą na górze i
kształtem nigdy nierozciąganym, i nic nie jest pobierane. Jeśli cała aktywność odbyła się blisko domu --
kilka okrążeń wokół bloku -- panel mówi, że cała jest ukryta, zamiast rysować
puste pole. Bieg na bieżni ani nic nagranego bez GPS nie ma panelu Trasa.

### Trasa jako film albo obraz

Żeby pokazać komuś trasę, zrób z niej krótki film albo jeden obraz. Aplikacja
zapisuje plik na Twoim komputerze i nic więcej z nim nie robi: niczego nie
publikuje i nie jest połączona z żadnym serwisem społecznościowym.

1. Pod trasą naciśnij **Film lub obraz**.
   Otwiera się okno, które zanim cokolwiek powstanie, mówi, co będzie w pliku.

   ![Okno eksportu z opisem tego, co będzie w pliku](../../images/route-export-pl.png)

2. Przeczytaj listę na górze. W pliku jest trasa z tym samym odcinkiem przy
   starcie i mecie pominiętym co na ekranie, dyscyplina, data oraz dystans, czas
   w ruchu, średnie tempo lub prędkość i, jeśli zegarek je zapisał, suma
   podejść. Nie ma w nim nazwy, tętna ani mapy.
3. W polu **Eksport** wybierz **Film** albo **Obraz**.
4. W polu **Rozmiar** wybierz kształt: **Pionowy** (1080 × 1920, do relacji),
   **Kwadrat** (1080 × 1080) albo **Poziomy** (1920 × 1080).
5. Dla filmu wybierz **Długość**: 10, 15, 20 albo 30 sekund. Cała trasa mieści
   się w tym czasie, niezależnie od tego, jak długo trwała aktywność.
6. Naciśnij **Zrób film** albo **Zapisz obraz**.
   Przy filmie widać, ile klatek jest gotowych. **Zatrzymaj** przerywa pracę i
   wtedy żaden plik nie jest zapisywany.
7. Na koniec okno podaje nazwę pliku i folder, w którym jest.
   Naciśnij **Otwórz folder**, żeby go zobaczyć.

W filmie wskaźnik przesuwa się po trasie od startu do mety i skręca na
zakrętach. Przebyta część jest narysowana w kolorze dyscypliny, a część przed
nim pozostaje blada. Dystans, czas w ruchu, średnia i suma podejść rosną w miarę
ruchu wskaźnika, liczone tylko dla pokazanej części trasy, więc nic nie mówią o
ukrytym odcinku przy domu, a liczby zawsze dotyczą punktu, do którego dotarł. W
ostatniej sekundzie widok oddala się do całej trasy. Obraz to właśnie ta
ostatnia chwila.

![Obraz biegu w takiej postaci, w jakiej jest zapisywany](../../images/route-image-pl.png)

Warto wiedzieć:

- Pliki trafiają do folderu **exports**, tego samego, którego używa
  [zwykły eksport](export.md): `Dokumenty/open-garmin-insights/exports`. Ich nazwy
  zawierają datę aktywności i rozmiar, na przykład `route-20261220-square.mp4`.
  Nic, co już tam jest, nie zostaje zastąpione: kolejny plik dostaje w nazwie
  dopisek `-2`.
- Film powstaje w przeglądarce, klatka po klatce, i na starszym komputerze film
  30-sekundowy może zająć kilka minut. Reszta aplikacji w tym czasie działa
  normalnie.
- W Chromium i Firefoksie na Linuksie, gdzie to sprawdzono, film jest w formacie
  **MP4**, który przyjmują serwisy społecznościowe. Przeglądarka, która tego nie potrafi,
  nagrywa film **WebM** i okno mówi o tym, zanim zaczniesz: trwa to tyle, ile
  sam film.
- Film i obraz mają kolory wybrane w aplikacji, więc w ciemnym motywie są ciemne.
- Mają też wybrany język i jednostki, więc film zrobiony w jednostkach
  imperialnych pokazuje mile.
- Jeśli odległość prywatności ukrywa całą trasę, nie ma czego pokazać i nie da
  się zrobić ani filmu, ani obrazu.

## Jeden odcinek wykresów

Wykresy aktywności pokazują, co zegarek mierzył po drodze. Żeby odczytać wartości
dla jednej części -- podbiegu, mocnego kilometra, ostatnich dziesięciu minut --
zaznacz ją:

1. Naciśnij na dowolnym wykresie tam, gdzie odcinek się zaczyna, przeciągnij do
   miejsca, w którym się kończy, i puść.
   Odcinek zostaje zacieniowany na każdym wykresie aktywności, a panel
   **Zaznaczenie** pod wykresami pokazuje jego wartości.
2. Żeby go zmienić, przeciągnij jeszcze raz albo przesuń suwaki **Początek
   zaznaczenia** i **Koniec zaznaczenia**. Na klawiaturze naciskaj Tab, aż suwak
   będzie zaznaczony, i używaj strzałek; Home i End przesuwają go na początek
   albo na koniec aktywności.
   Wartości zmieniają się chwilę później.
3. Żeby je usunąć, naciśnij **Wyczyść zaznaczenie**.
   Cień znika, a panel wyjaśnia, jak zaznaczyć ponownie.

![Odcinek zaznaczony na wykresach i jego wartości](../../images/selection-pl.png)

Co pokazuje panel i jak to jest liczone:

- **Użyty odcinek** to część, której dotyczą wartości: od pierwszego zapisu
  zegarka wewnątrz zaznaczenia do ostatniego, z liczbą zapisów. Zaznaczenie
  kilku sekund może zawierać tylko jeden albo dwa zapisy i wtedy panel mówi, że
  odcinek jest za krótki, zamiast pokazywać wartości, które nic nie znaczą.
- Średnie są **ważone czasem**. Zegarek nie zapisuje w równym rytmie -- często
  co sekundę, czasem co kilka sekund -- więc zwykła średnia z zapisów
  przechylałaby się ku chwilom, które zapisywał najczęściej.
- **Tempo albo prędkość** to przebyty dystans podzielony przez czas ruchu, a nie
  średnia z prędkości zapisanych przez zegarek.
- **Czas ruchu** pomija każdą przerwę dłuższą niż 10 sekund i każdą chwilę
  postoju. Dla całego spaceru albo wędrówki może więc być krótszy niż czas ruchu
  u góry ekranu, który jest zegarem samego zegarka i biegnie także wtedy, gdy
  stoisz.
- Wysokość nie ma średniej: panel pokazuje sumę podejść i spadków na odcinku
  oraz wysokość na jego początku i końcu.
- **Czas w strefach** używa Twoich własnych granic stref z zegarka. Tętno
  dokładnie na granicy liczy się do niższej strefy, tak jak określa to zegarek.
- W tabeli **Okrążenia** zaznaczone są okrążenia, z którymi odcinek dzieli czas.

Wartości są liczone na Twoim komputerze ze wszystkich zapisów zegarka, a nie z
linii na wykresie: przy długiej aktywności wykres rysuje średnie z grup zapisów,
a średnia z nich byłaby błędna. Nic z zaznaczenia nie jest zapisywane ani nie
opuszcza Twojego komputera.

## Trening na siłowni: serie

![Serie treningu na siłowni: wpisane ćwiczenie i ciężar, ciężar z zegarka i dwie oznaczone serie](../../images/strength-pl.png)

Trening nagrany jako trening siłowy ma panel **Serie**: wszystkie serie w
kolejności, w jakiej zapisał je zegarek, z przerwami między nimi.

Liczby pochodzą z dwóch miejsc, a panel mówi, z którego:

- **Z zegarka**: powtórzenia w każdej serii oraz czas każdej serii i każdej
  przerwy. Z nich wynikają **czas pod obciążeniem** (wszystkie serie razem),
  **przerwy** (wszystkie przerwy razem) i **praca do przerw**, czyli pierwsze
  podzielone przez drugie.
- **Z zegarka tylko wtedy, gdy mu go podano, albo od Ciebie**: ciężar. Seria
  pokazuje ciężar tylko tam, gdzie zapisał go zegarek -- z dopiskiem *z zegarka*
  -- albo gdzie go wpisałeś -- z dopiskiem *wpisany*. **Objętość** -- ciężar razy
  powtórzenia, zsumowane po seriach -- pojawia się tylko wtedy, gdy przynajmniej
  jedna seria ma ciężar. Trening, w którym żadna seria go nie ma, nie pokazuje
  objętości wcale, a nie objętość zero, bo zero kilogramów wyglądałoby na coś
  zmierzonego.

**Zegarek nie wie, co podnosiłeś.** W kolumnie **Ćwiczenie** pokazuje, co
zgadywał, na przykład *zegarek podpowiadał: curl, bench press*. Jego
podpowiedzi zmieniają się z serii na serię i często są błędne, więc aplikacja
nigdy nie traktuje żadnej z nich jak ćwiczenia.

Żeby nazwać ćwiczenie albo wpisać ciężar:

1. Naciśnij **Edytuj** przy serii.
   Pod tabelą otworzy się formularz.
2. Wpisz ćwiczenie w polu **Ćwiczenie**, a ciężar w polu **Ciężar**, w
   kilogramach albo funtach, zależnie od **Ustawień**. Zostaw ciężar pusty, jeśli
   go nie było.
3. Naciśnij **Zapisz**.
   Tabela pokaże Twoją nazwę ćwiczenia i ciężar z dopiskiem *wpisany*, a
   objętość się zmieni.

To, co wpiszesz, zostaje na stałe: ponowny import tego samego pliku nigdy tego
nie nadpisuje.

**Seria, która nie może być prawdziwa, jest oznaczona**, a powód jest w kolumnie
**Uwagi**:

- więcej niż 2 powtórzenia na sekundę: zegarek policzył ruch, a nie
  powtórzenia;
- więcej niż minuta na jedno powtórzenie albo seria bez powtórzeń dłuższa niż
  10 minut: stoper nie został zatrzymany;
- przerwa dłuższa niż 30 minut: trening wstrzymany i zapomniany.

Oznaczona seria liczy się, dopóki jej nie pominiesz. Naciśnij przy niej
**Edytuj**, włącz **Pomiń we wszystkich wynikach** i naciśnij **Zapisz**. Seria
zostaje na liście z dopiskiem *Pominięta*, a wszystkie liczby nad tabelą są
liczone bez niej. Wyłącz przełącznik, żeby ją przywrócić.

## Pływanie w basenie: długości

![Długości basenu jednego treningu, podzielone według stylu, z dwiema oznaczonymi długościami](../../images/pool-pl.png)

Pływanie w basenie ma panel **Długości basenu**: każdą długość, którą wykrył
zegarek, z jej stylem, czasem, liczbą ruchów, SWOLF i tempem, oraz przerwy
między nimi.

- **Tempo jest na 100 m**, tak jak czytają je pływacy, albo na 100 yd, gdy
  **Ustawienia** używają jednostek imperialnych.
- **SWOLF** to sekundy jednej długości plus jej ruchy: mniej znaczy szybciej
  albo mniejszą liczbą ruchów, albo jedno i drugie. Średnia liczy przepłynięte
  długości, nie przerwy.
- **Basen zachowuje własną długość.** Basen 25 m zostaje basenem 25 m, nawet gdy
  reszta aplikacji pokazuje mile, a basen 25-jardowy jest pokazany w jardach.
- **Według stylu** podaje liczby dla każdego stylu osobno, bo jedna średnia z
  kraula i klasycznego razem nie opisuje żadnego z nich.
- Tempo i SWOLF można porównywać tylko między treningami na basenie tej samej
  długości i w tym samym stylu.

**Dystans to liczenie zegarka, a nie pomiar.** Zegarek rozpoznaje każdą długość
po nawrotach; nie mierzy 25 metrów. Czasem policzy nawrót, którego nie było,
albo jakiś przeoczy. Dlatego dystans to liczba długości razy długość basenu
ustawiona w zegarku, i panel to mówi.

**Długość, która nie pasuje, jest oznaczona**, a powód jest w kolumnie
**Uwagi**. Gdy styl ma w treningu co najmniej 4 długości, długość ze znacznie
mniejszą liczbą ruchów niż zwykle w tym stylu (poniżej 60 %) albo znacznie
większą (powyżej 160 %) zostaje oznaczona: nawrót policzony, choć go nie było,
długość niedokończona albo nawrót przeoczony przez zegarek. Liczy się, dopóki
nie naciśniesz przy niej **Pomiń** w kolumnie **W wynikach**. **Przywróć**
ją przywraca.

Jeśli sesja podaje inną liczbę długości niż ta wymieniona w pliku, panel to
mówi, a wszystkie liczby pochodzą z listy.

**Trening na siłowni albo na basenie zaimportowany przed tą wersją** pokazuje
zamiast serii albo długości krótką uwagę z odnośnikiem do ekranu **Dane**. Jak
je dodać, niczego nie tracąc, opisuje
[Treningi na siłowni i na basenie zaimportowane wcześniej](upload.md).

## Twój postęp w obrębie jednego rodzaju

**Postęp według rodzaju**, na górze listy, pokazuje, czy Twoja forma rośnie,
osobno dla każdego rodzaju: spokojne biegi porównane ze spokojnymi biegami,
interwały z interwałami.

![Postęp spokojnych biegów, z każdym treningiem i linią przez nie](../../images/progress-pl.png)

1. Otwórz **Aktywności** i naciśnij **Postęp według rodzaju**.
   Ekran otwiera się na dyscyplinie i rodzaju z największą liczbą treningów.
2. Wybierz **Sport**, **Rodzaj** i **Miarę**, którą chcesz zobaczyć.
   Liczba po każdym rodzaju to liczba Twoich treningów tego rodzaju.

Co oznacza każda miara, jest napisane pod listami wyboru. Dla treningów
spokojnych, długich i regeneracyjnych to **sprawność** -- ile metrów pokonujesz
na jedno uderzenie serca -- albo **rozjazd tętna** -- o ile ta wielkość spada z
pierwszej połowy treningu na drugą. Dla interwałów to tempo szybkich odcinków, a
dla zawodów czas.

Każdy trening jest punktem na wykresie i wierszem w tabeli pod nim, razem z
podbiegiem na kilometr, bo pod górę każdy zwalnia.

Przy biegu na zewnątrz tabela pokazuje też jego **tempo** i **tempo skorygowane
o nachylenie**: tempo, jakie ten sam wysiłek dałby na płaskim terenie. Pochodzi z
opublikowanego pomiaru tego, o ile więcej kosztuje bieg pod górę, a o ile mniej
z góry (Minetti i współpracownicy, 2002, pomiar u wyczynowych biegaczy
górskich), więc jest szacunkiem dla Ciebie, a nie pomiarem Ciebie. Służy temu,
żeby było widać, ile słabszego dnia to zasługa podbiegów; linia nadal jest
rysowana z miary, którą wybrałeś. Bieg na bieżni, bieg z za małą ilością
zapisanej wysokości i każdy sport inny niż bieganie go nie mają.

Kilka rzeczy, które warto wiedzieć:

- **Linia wymaga siedmiu porównywalnych treningów.** Przy mniejszej liczbie
  punkty są pokazane, a ekran mówi, ile ich jest i ile potrzeba. Linia przez
  trzy punkty mówiłaby więcej niż same punkty.
- **Porównuje się tylko podobne z podobnym.** Treningi w pomieszczeniu i na
  zewnątrz mają osobne wykresy, tak samo powtórzenia różnej długości: 8 x 400 m
  i 5 x 1000 m to nie jedna seria.
- **Na wodzie nie rysuje się linii z prędkości.** Nurt i wiatr poruszają łodzią
  bardziej niż Twoja forma, więc trening w kajaku albo na desce jest pokazany,
  ale linii przez jego prędkość nie ma.
- **Trening, którego nie da się zmierzyć, jest na liście razem z powodem.** Na
  przykład taki, w którym zapisało się za mało tętna. Nigdy nie znika po cichu.
- Trening, którego rodzaj wybrałeś sam, jest mierzony jak każdy inny, a tabela
  mówi, że to Ty ustaliłeś jego rodzaj.
