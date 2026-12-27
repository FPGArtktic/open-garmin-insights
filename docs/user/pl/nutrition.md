# Dziennik żywieniowy

Co zjadłeś, posiłkami, razem z energią oraz białkiem, węglowodanami i tłuszczem,
które z tym poszły. Otwórz go z pozycji **Dieta** w menu po lewej.

Dziennik otwiera się na dzisiaj. Każda liczba na nim pochodzi z produktu
zapisanego na tym komputerze — aplikacja nigdy nie zgaduje, co zawiera jedzenie,
a jedyny wyjątek jest oznaczony jako przypuszczenie wszędzie, gdzie się pojawia.

## Poruszanie się po dniach

Na górze ekranu jest data, a po obu jej stronach strzałka.

1. Kliknij lewą strzałkę, żeby cofnąć się o dzień.
2. Kliknij prawą, żeby przejść do przodu.
3. Gdy nie jesteś na dzisiaj, pojawia się przycisk **Dzisiaj**. Kliknij go, żeby
   wrócić od razu.

Działa też przycisk Wstecz w przeglądarce, więc cofnięcie się o kilka dni i
powrót to nigdy więcej niż jedno kliknięcie.

## Dodawanie tego, co zjadłeś

Każdy posiłek — śniadanie, obiad i pozostałe — ma własny panel z przyciskiem
**Dodaj**.

1. Kliknij **Dodaj** przy posiłku, o który chodzi.
2. Wpisz fragment nazwy produktu i kliknij **Szukaj**. Słowa z nazwy i z marki
   można mieszać, w dowolnej kolejności: „pinewood płatki” znajdzie Płatki owsiane
   marki Pinewood. Możesz też wybrać z listy
   **Ostatnio używane**, którą dostajesz od razu i która zwykle jest szybsza:
   dziennik to w większości te same dwadzieścia produktów.
3. Kliknij produkt, o który chodzi.
4. Wpisz, ile gramów. Pole przyjmuje przecinek dziesiętny, więc `12,5` jest w
   porządku.
5. Kliknij **Dodaj**.

Wpis pojawia się w posiłku, a sumy dnia przesuwają się dokładnie o to, co ten
produkt zawiera. Aplikacja wylicza energię z produktu i z masy; nic, co wpiszesz,
o tym nie decyduje poza samą masą.

> **Dlaczego gramy, a nie „porcja”.** Porcja jest w każdej kuchni inna. Gramy to
> jedyna miara, co do której dwie osoby by się zgodziły, więc to one trafiają do
> dziennika — i w interfejsie metrycznym, i w imperialnym, bo waga kuchenna
> pokazuje gramy tak czy inaczej.

### Jeśli produktu jeszcze nie ma

Ta wersja nie ma internetowej bazy produktów, więc produkty to te, które dodasz.

1. Kliknij **Dodaj** przy posiłku.
2. Kliknij **Nowy produkt**.
3. Wpisz nazwę i liczby **na 100 gramów**. Są na opakowaniu.
   **Kod kreskowy** jest opcjonalny. Jeśli go podasz, żaden inny produkt nie może
   go mieć: sensem kodu kreskowego jest to, że wskazuje dokładnie jeden produkt,
   więc aplikacja powie o tym, zamiast zapisać drugi.
   Makroskładnik zostawiony pusty zostanie zapisany jako **zero** i pokazany jako
   `0,0` przy każdej porcji tego produktu. Formularz mówi o tym nad przyciskiem
   zapisu, bo zero, którego nikt nie wpisał, wygląda dokładnie tak samo jak zero,
   które ktoś zmierzył.
4. Kliknij **Zapisz**.

Produkt jest zapisany i wybrany w jednym kroku, więc od razu możesz wpisać masę i
go dodać. Od tej chwili jest w wyszukiwaniu i na liście ostatnio używanych.

> Fragment **na 100 gramów** jest ważny. Opakowania zwykle podają i „na 100 g”, i
> „na porcję”; dziennik chce tego pierwszego, a porcję wyliczy sobie sam z masy,
> którą wpiszesz.

## Zmiana i usuwanie wpisu

- Żeby zmienić masę, **kliknij samą masę** — gramy są przyciskiem. Wpisz nową
  masę i kliknij **Zapisz** albo **Anuluj**, żeby zostawić ją bez zmian. Liczby
  zostaną wyliczone na nowo z produktu, a nie przeskalowane z poprzednich.
- Żeby go usunąć, kliknij ikonę kosza obok.

**Przypuszczenie nie ma masy do kliknięcia.** Jego gramy są zwykłym tekstem, bo
za zgadniętą liczbą nie stoi żaden zapisany produkt, z którego dałoby się
wyliczyć nową masę. Żeby je poprawić, usuń wpis i dodaj produkt.

Poprawienie produktu później nigdy nie zmienia tego, co mówił stary dzień.
Dziennik zapisuje to, co zjadłeś, a nie to, co etykieta produktu mówi dzisiaj.

### Trzy litery obok każdego wpisu

Każdy wpis pokazuje energię, a potem trzy makroskładniki, każdy za jedną literą:
**B** to białko, **W** to węglowodany, a **T** to tłuszcz. Interfejs angielski
używa swoich inicjałów — **P**, **C** i **F** — dla tych samych trzech. Są
podpisane, bo trzech gołych liczb obok siebie nie da się przeczytać: kolejność
bywa w każdym kraju inna i nic w zapisie „55,8 · 0,0 · 6,5” nie mówi, co jest
czym.

## Nazwy twoich posiłków

Sześć posiłków — śniadanie, drugie śniadanie, obiad, podwieczorek, kolacja i
przekąski — powstaje przy pierwszym uruchomieniu aplikacji, **w języku, w którym
została uruchomiona**. Od tej chwili należą do ciebie: przełączenie interfejsu na
inny język ich nie przemianuje, bo są twoimi wierszami, a nie słowami aplikacji.
Ich nazwy, kolejność, nowy posiłek i usunięcie pustego zmienisz w Ustawieniach:
zobacz [Twoje posiłki](settings.md#twoje-posiłki).

## Twoje cele

Górny panel pokazuje dzień na tle dziennego celu, jako pasek dla każdej liczby:
energia, białko, węglowodany i tłuszcz.

1. Kliknij **Ustaw cel**.
2. Wpisz dzienną energię. Trzy makroskładniki i cel wodny są opcjonalne — zostaw
   któryś pusty, a pasek dla niego nie zostanie narysowany.
3. Kliknij **Zapisz**.

To ustawia cel **na co dzień**. Inny cel na jeden dzień tygodnia — na przykład
lżejszą niedzielę — ustawia się na ekranie Ustawienia, gdzie widać cały tydzień
naraz: zobacz [Cele na dni tygodnia](settings.md#cele-na-dni-tygodnia).
W dniu, który ma własny cel, **Zmień cel** mówi o tym wprost: nadal zmienia cel
codzienny, a dzień zachowuje swój.

Nic na tym ekranie cię nie ocenia. Pokazuje, ile celu zostało wykorzystane i ile
zostało, a pasek po prostu robi się bursztynowy, gdy go przekroczysz.

## Woda

Panel wody ma trzy przyciski — 250 ml, 330 ml i 500 ml — i każdy dodaje tyle.
**Cofnij** usuwa ostatni.

Jeśli ustawisz cel wodny, panel pokazuje dzień na jego tle.

## Gdy liczba jest przypuszczeniem

Jeden rodzaj wpisu nie jest zmierzony: ten, który asystent napisał z opisu, gdy
nie było produktu do odczytania, albo odczytany ze zdjęcia (niżej). Takie wpisy są oznaczone, a sumy dnia mówią o
tym w dwóch osobnych wierszach:

- **ile energii dnia było oszacowane**, trzymane osobno od reszty; oraz
- **ile wpisów wciąż czeka na twoje potwierdzenie**.

Kliknij **Potwierdź** przy takim wpisie, gdy liczba jest mniej więcej dobra.
Potwierdzenie sprawia, że przestaje pytać — nie zamienia go w pomiar, a dzień na
zawsze nadal zgłasza tę część jako oszacowaną. To jest celowe: liczba, której
nikt nie zważył, nie powinna móc udawać tej, którą zważono.

Jeśli liczba jest zła, popraw masę albo usuń wpis i zapisz produkt zamiast niego.

> **Na tej zasadzie zbudowana jest cała aplikacja.** Asystent nie może wstawić do
> twojego dziennika liczby energii; może tylko wskazać produkt, który już masz,
> albo zaproponować przypuszczenie, które pozostaje widocznym przypuszczeniem.
> Nie da się tego obejść, również innym programom, które łączą się z aplikacją.

## Odczytanie posiłku ze zdjęcia

Model na Twoim komputerze może obejrzeć zdjęcie talerza i zaproponować, co na nim
jest: każdy produkt, jego wagę oraz energię, białko, węglowodany i tłuszcz na
100 g. **Każdą wartość poprawiasz, zanim cokolwiek zostanie zapisane**, a to, co
zapiszesz, pozostaje szacunkiem, nigdy pomiarem.

Potrzebny jest model lokalny, który widzi obrazy, wybrany w **Ustawieniach** (zob.
[Pytania do asystenta](assistant.md#zanim-zaczniesz)). Bez niego przycisku poniżej
nie ma, a reszta dziennika działa jak dotąd.

1. Pod posiłkiem kliknij **Ze zdjęcia**.
   Pod tym posiłkiem otwiera się panel.
2. Kliknij przycisk wyboru pliku i wybierz zdjęcie talerza.
   Zdjęcie pojawia się w panelu z napisem „Odczytuję zdjęcie”.
3. Poczekaj na odpowiedź. Z kartą graficzną trwa to kilka sekund; na komputerze
   bez niej od jednej do kilku minut, a pierwsze zdjęcie po uruchomieniu modelu
   najdłużej, bo model najpierw się wczytuje. Żeby zrezygnować, kliknij **Przestań czekać**.
   Pojawia się tabela, po jednym wierszu na każdy produkt, który model zobaczył.
4. Sprawdź każdy wiersz. Kliknij w nazwę, wagę lub wartość i wpisz właściwą.
   Produkt, który model zmyślił, usuń ikoną kosza. Pominięty dodaj przyciskiem
   **Dodaj produkt pominięty przez model**.
   Wiersz z wartością, która nie może być prawdziwa, ma czerwoną ramkę, a pod nim
   jest powód — na przykład białko, węglowodany i tłuszcz, które razem dają ponad
   100 g na 100 g jedzenia.
5. Gdy żaden wiersz nie jest czerwony, kliknij **Zapisz … jako szacunki**.
   Produkty pojawiają się w posiłku, każdy oznaczony **Szacunek** i **Do
   potwierdzenia**.

![Zdjęcie odczytane jako wiersze, jeden z nich oznaczony do poprawki](../../images/nutrition-photo-pl.png)

### Użycie jednego z Twoich produktów

Gdy produkt na talerzu masz już wśród swoich produktów, jego wartości na 100 g
mogą pochodzić z Twojego produktu zamiast z przypuszczenia modelu. Tylko waga
pozostaje szacunkiem modelu.

1. Pod wierszem kliknij **Dopasuj do zapisanego produktu**.
   Pojawia się pole wyszukiwania, w którym jest już nazwa podana przez model.
2. W razie potrzeby popraw słowa i kliknij **Szukaj**.
   Pojawiają się pasujące produkty, każdy z energią na 100 g.
3. Kliknij produkt, który rzeczywiście jest na talerzu.
   Wiersz pokazuje nazwę i wartości Twojego produktu, których nie da się tu
   zmienić; zmienić można tylko wagę. Napis pod nim mówi, że tylko waga jest
   szacunkiem modelu.

Nic nie jest dopasowywane, dopóki nie klikniesz produktu: nazwa od modelu
jest tylko początkiem wyszukiwania. Żeby wrócić, kliknij **Użyj wartości
modelu**; wartości modelu wracają takie, jakie je podał.

Dopasowany produkt nadal zapisuje się jako **Szacunek** i **Do potwierdzenia**,
bo jego waga to wciąż przypuszczenie na podstawie obrazu. Potwierdź go w
dzienniku, kiedy upewnisz się co do wagi.

### Co dzieje się ze zdjęciem

- Przed wysłaniem jest zmniejszane (do 640 pikseli na dłuższym boku) i rysowane
  od nowa jako nowy obraz. Wszystko, co aparat zapisał w pliku, na przykład
  miejsce zrobienia zdjęcia, zostaje pominięte.
- Trafia wyłącznie do modelu na Twoim komputerze. Nigdy do Claude i nigdy do
  modelu na innym komputerze, nawet w Twoim domu.
- Nie jest nigdzie zapisywane: ani w bazie, ani w kopii zapasowej, ani w
  eksporcie. Przy każdym zapisanym produkcie dziennik zachowuje nazwę modelu i to,
  co zaproponował, więc zawsze widać, jak daleko przesunęła go Twoja poprawka.

### Gdy nie ma przycisku

- W **Ustawieniach** nie wybrano modelu albo wybrano **Claude**. Zdjęcie nigdy
  nie jest wysyłane do Claude.
- Adres modelu nie jest na tym komputerze — na przykład to inny komputer w
  domowej sieci. Wybierz model działający na tym komputerze.

### Gdy pojawia się komunikat, że model nie odczytuje obrazów

Model odpowiada na pytania, ale nie widzi obrazów. Model, który widzi, potrzebuje
też wczytanej części do obrazów: w llama-server to plik podany przez `--mmproj`.
Które modele zmierzono i jak im poszło, opisuje README.

### Czego to nie robi

- Niczego nie waży. Każda waga to przypuszczenie modelu na podstawie obrazu.
- Nie wybiera produktu za Ciebie. Wiersz bierze wartości Twojego produktu tylko
  wtedy, gdy go wybierzesz, a przeszukiwane są tylko Twoje produkty, nie
  zaimportowany katalog.
- Nie odczytuje etykiet z wartościami odżywczymi ani marek. Przy opakowaniu
  lepszy jest kod kreskowy: daje wartości podane przez producenta.

## Przepisy

Przepis to kilka twoich własnych produktów zapisanych jako jedno danie, dzięki
czemu w dzienniku możesz wpisać „owsianka” zamiast trzy razy w tygodniu wpisywać
płatki, mleko i miód.

1. Przewiń na dół ekranu Dieta, do sekcji **Przepisy**.
2. Kliknij **Nowy przepis**.
3. Wpisz **Nazwę** i liczbę **Porcji**, jaką danie daje.
4. W polu **Dodaj składnik** wpisz fragment nazwy produktu i kliknij **Szukaj**.
   Kliknij produkt na liście. Pojawi się powyżej, z wagą, którą możesz zmienić.
5. Powtórz dla każdego składnika.
6. Kliknij **Zapisz**.

Przepis pokazuje teraz, ile zawiera 100 g dania i ile zawiera jedna porcja.

### Waga po przygotowaniu

Jest tu pole **Waga po przygotowaniu** i warto poświęcić mu chwilę.

Dwieście gramów suchego ryżu daje około sześciuset gramów ryżu ugotowanego,
ponieważ ryż nabiera wody. Trzysta gramów ciasta surowego daje około dwustu
pięćdziesięciu gramów ciasta upieczonego, ponieważ woda z niego odparowuje. Waga
gotowego dania zwykle **nie jest** więc wagą tego, co do niego weszło.

Zważ danie, gdy jest gotowe, i wpisz tę liczbę tutaj. Aplikacja będzie wtedy
wiedziała, ile zawiera 100 g gotowego dania — czyli tego, co kładziesz na talerz.
Gdy obie wagi są znane i się różnią, przepis pokazuje obie, w ten sposób:

```
200 g składników · 600 g po przygotowaniu
```

Jeśli zostawisz pole puste, użyta zostanie waga samych składników. Tak jest
dobrze dla wszystkiego, czego nie gotujesz — na przykład sałatki czy sosu.

### Wpisywanie porcji do dziennika

1. Kliknij **Zapisz porcję** obok przepisu.
2. Wybierz posiłek.
3. Waga jest już wypełniona jedną porcją. Zmień ją, jeśli zjadłeś więcej lub
   mniej.
4. Kliknij **Dodaj**.

Wpis pojawi się w tym posiłku pod nazwą przepisu, a sumy dnia zmienią się
dokładnie o to, co zapisałeś. Wpis nie jest oznaczony jako przypuszczenie: każda
liczba w nim pochodzi z twoich własnych produktów.

### Poprawienie produktu poprawia każdy przepis

Przepis nie przechowuje własnych liczb energii. Sumuje je z twoich produktów
przy każdym wyświetleniu. Jeśli więc zauważysz, że jeden z twoich produktów był
błędny, i go poprawisz, każdy przepis z tym produktem od razu jest poprawny — i
nie musisz dotykać żadnego z nich.

### Zmiana i usuwanie

**Edytuj** otwiera przepis ze wszystkim, co wpisałeś, więc możesz zmienić nazwę,
zmienić wagę, dodać składnik albo go usunąć.

Zmiana przepisu **nie** zmienia wpisów, które są już w dzienniku. Owsianka
z zeszłego wtorku zachowuje liczby, które miała, gdy ją jadłeś, ponieważ dziennik
jest zapisem tego, co się wydarzyło.

**Usuń** kasuje przepis. Wpisy z niego zrobione zostają w dzienniku, z nazwą
i liczbami, z którymi zostały zapisane. Jedyne, czego potem nie da się zrobić, to
zmienić wagi takiego wpisu — przepis, z którego miałaby zostać przeliczona, już
nie istnieje. Zamiast tego usuń wpis i dodaj go ponownie.

## Wyszukiwanie produktu w Open Food Facts

Open Food Facts to darmowa baza produktów spożywczych, którą może uzupełniać
każdy. Jeśli produkt tam jest, aplikacja pobierze jego nazwę, markę i wartości,
zamiast kazać ci je przepisywać.

**To jedyna część aplikacji, która łączy się z czymkolwiek poza twoim
komputerem.** Cała reszta czyta wyłącznie twoją bazę. Wysyłane są dwie rzeczy:
kod kreskowy albo wpisane słowa — i nic więcej. Ani twoje imię, ani
dzienniczek, ani waga.

![Panel dodawania wpisu, z polem na kod kreskowy](../../images/nutrition-add-pl.png)

### Po kodzie kreskowym

1. Otwórz **Dieta** i naciśnij **Dodaj** w wybranym posiłku.
2. Wpisz albo wklej kod kreskowy z opakowania w pole **Kod kreskowy**.
3. Naciśnij **Sprawdź**.
4. Jeśli produkt się znajdzie, pojawią się jego nazwa, marka i wartości.
   Sprawdź je z opakowaniem i naciśnij **Dodaj**.

Raz wyszukany produkt zostaje zapisany, więc zeskanowanie tego samego
opakowania za tydzień nic nie kosztuje i niczego nie wysyła.

### Po nazwie

1. Wpisz, jak produkt się nazywa — „płatki owsiane”, „oat flakes” — i naciśnij
   **Szukaj w Open Food Facts**.
2. Pojawi się lista produktów wraz z marką i gramaturą opakowania, żeby dało się
   odróżnić dwa podobne.
3. Naciśnij ten, o który ci chodziło. Aplikacja pobierze wtedy dokładnie ten
   produkt po jego kodzie kreskowym i pokaże wartości, zanim cokolwiek zapisze.

Wyszukiwanie ma własny przycisk i nie uruchamia się w trakcie pisania. Open
Food Facts prosi, żeby nie wysyłać zapytania przy każdym naciśnięciu klawisza,
a trzymanie się tego to część bycia dobrym gościem w cudzej darmowej usłudze.

### Kiedy się nie uda

Open Food Facts uzupełniają wolontariusze, więc wielu produktów brakuje, a
część jest wypełniona tylko częściowo. Aplikacja powie, co się stało:

- **„Tego kodu kreskowego nie ma w Open Food Facts.”** Nikt nie dodał tego
  produktu. Dodaj go samodzielnie z opakowania — zajmie to minutę i zostanie
  u ciebie na stałe.
- **„Open Food Facts nie podaje dla tego produktu energii i wszystkich trzech
  makroskładników.”** Ktoś dodał produkt, ale nie jego wartości, albo zapisane
  wartości nie mogą być prawdziwe. Aplikacja nie zgadnie brakujących i nie
  zapisze zera tak, jakby było zmierzone. Dodaj produkt samodzielnie
  z opakowania.
- **„Open Food Facts dopuszcza ograniczoną liczbę zapytań na minutę.”** Zbyt
  wiele wyszukiwań pod rząd. Odczekaj chwilę i spróbuj ponownie.
- **„Tryb offline jest włączony.”** W trybie offline Open Food Facts nie jest
  odpytywane, a tego kodu nie ma w twoich produktach ani w katalogu produktów
  (opisanym niżej). Dodaj produkt samodzielnie albo wyłącz tryb offline.
  Twoje własne produkty i lista ostatnio używanych działają dokładnie tak jak
  zawsze.

### Czego to nie robi

Produkt, który jest już w twojej bazie, nigdy nie zostaje po cichu
zaktualizowany z Open Food Facts. Jeśli poprawiłeś jakąś wartość, zostaje
twoja — także w każdym przepisie, który z niej korzysta. Jeśli wolisz wersję
z serwisu, usuń swój produkt i wyszukaj kod ponownie.

Dane pochodzą z Open Food Facts i są używane na licencji Open Database License;
aplikacja podaje to tam, gdzie wyświetla produkty.

## Produkty bez internetu: katalog produktów

Open Food Facts udostępnia całą swoją bazę jako jeden plik. Jeśli raz go
pobierzesz i zaimportujesz, aplikacja znajdzie te produkty po kodzie
kreskowym i po nazwie **zupełnie bez internetu**, także w trybie offline.
Nazywamy to **katalogiem produktów**.

Nie jest on potrzebny. Bez niego wszystko w tym rozdziale działa tak, jak
opisano wyżej. Przydaje się tym, którzy korzystają z trybu offline, albo wolą,
żeby przy wyszukiwaniu produktu nic nigdzie nie było wysyłane.

### Pobranie pliku

Plik jest duży: w chwili pisania około 8 GB. Pobierz go raz, przy dobrym
połączeniu.

1. W przeglądarce otwórz `https://world.openfoodfacts.org/data`.
2. Znajdź część **Parquet Data Export on Hugging Face**.
3. Pobierz plik, do którego prowadzi link. Nazywa się `food.parquet`.
4. Zostaw go w folderze **Pobrane**. Tam aplikacja go szuka.

Open Food Facts nazywa ten plik wersją beta. Aplikacja sprawdza go przed
importem i powie, jeśli nie umie go odczytać.

### Import

1. Otwórz **Dane** i znajdź **Katalog produktów**.
2. Pole **Plik** pokazuje już plik znaleziony w folderze Pobrane. Jeśli
   zapisałeś go gdzie indziej, wpisz jego pełne położenie.
3. Naciśnij **Sprawdź plik**. Zobaczysz, ile ma wierszy i jaki jest duży. Nic
   jeszcze nie zostało zaimportowane.
4. Naciśnij **Importuj**. Pasek pokazuje, ile wierszy odczytano.

![Panel katalogu produktów po imporcie, z tym, co pominięto i dlaczego](../../images/catalogue-pl.png)

Pasek pokazuje, ile już odczytano. W trakcie importu aplikacja zużywa więcej
pamięci niż zwykle. Na komputerze, na którym to sprawdzono, cały plik zajął od
pół minuty do trzech minut, zależnie od dysku, z którego go czytano, zużył do
około 3,7 GB pamięci i zostawił około 3,3 miliona produktów, które zajmują około
190 MB na dysku. Starszy komputer potrzebuje więcej czasu. Możesz opuścić ekran i wrócić; import trwa dalej. **Anuluj**
go zatrzymuje i zostawia katalog dokładnie takim, jaki był, bo produkty są
dodawane dopiero po odczytaniu całego pliku.

Po zakończeniu importu plik można usunąć: produkty zostają w aplikacji. Plik
będzie znów potrzebny po przywróceniu kopii zapasowej (patrz niżej), więc
zachowaj go, jeśli masz miejsce, albo wtedy pobierz go ponownie.

Po zakończeniu panel podaje, ile produktów zaimportowano i ile wierszy
pominięto, z powodem dla każdego rodzaju. Wiersz jest pomijany, gdy nie ma
użytecznego kodu kreskowego, nie ma nazwy, ma wartość, która nie może być
prawdziwa, albo brakuje mu energii lub makroskładnika. Aplikacja nie zgaduje
brakujących wartości.

### Korzystanie z katalogu

Dodawanie wpisu się nie zmienia:

- **Po kodzie kreskowym**: wpisz kod i naciśnij **Sprawdź**. Najpierw
  pytany jest katalog, zanim cokolwiek zostanie gdziekolwiek wysłane. Jeśli
  produkt tam jest, ekran powie, że znaleziono go na tym komputerze i nic nie
  zostało wysłane.
- **Po nazwie**: naciśnij **Szukaj**. Produkty z katalogu są wymienione pod
  **Z katalogu produktów**, obok twoich własnych.

Wybranie produktu z katalogu kopiuje go do twoich produktów, więc działa potem
dokładnie jak produkt dodany przez ciebie i zostaje nawet po usunięciu
katalogu.

W trybie offline pole kodu kreskowego jest widoczne tylko wtedy, gdy katalog
zawiera produkty, a przycisk wyszukiwania w Open Food Facts pozostaje ukryty.

### Co warto wiedzieć o katalogu

- **Nie wchodzi do kopii zapasowej ani do eksportu.** To publiczna baza, którą
  można pobrać ponownie, a z nią każda kopia byłaby większa o gigabajty. Po
  przywróceniu kopii zaimportuj plik jeszcze raz. Produkty, które już z niego
  wybrałeś, są w twoich produktach, więc są w kopii.
- **Nazwy produktów są brane w języku ustawionym w aplikacji** w chwili
  importu, jeśli plik ma nazwę w tym języku. Jeśli chcesz drugiego, najpierw
  zmień język.
- **Import nowszego pliku** aktualizuje produkty obecne w obu plikach, a
  pozostałe zachowuje.
- **Usuń katalog** na dole panelu opróżnia go. Twoje własne produkty zostają
  nietknięte.

## Kopiowanie dnia

Poniedziałkowe śniadanie często jest też wtorkowym.

1. Kliknij **Kopiuj dzień**.
2. Wpisz datę, na którą skopiować, w postaci `2026-12-21`.
3. Kliknij **Dodaj**.

Ekran mówi, ile wpisów zostało zapisanych.

Kopiowanie **dodaje** do dnia, na który kopiujesz; nigdy go nie czyści. Nie ma
cofnięcia wyczyszczonego dnia, więc aplikacja go nie proponuje.

## Bilans energii

Pod energią dnia panel **Bilans energii** zestawia to, co zjadłeś, z tym, ile
według Garmina spaliłeś: dla oglądanego dnia, a w tabeli dla tygodnia, który się
na nim kończy.

- **Zjedzone** to suma dziennika z tego dnia.
- **Spalone** to liczba Garmina za cały dzień, spoczynek i ruch razem. Zegarek
  szacuje ją z tętna, ruchu i Twojego profilu; to nie jest pomiar.
- **Bilans** to zjedzone minus spalone. **Deficyt** ma znak minus,
  **nadwyżka** znak plus.

Dzień ma bilans tylko wtedy, gdy są obie liczby i dzień się skończył:

- **brak wpisów** — w dzienniku nic nie ma z tego dnia. Dzień, którego nie
  zapisałeś, to nie dzień, w którym nic nie zjadłeś, więc nie dostaje bilansu
  zamiast fałszywego deficytu.
- **brak danych z Garmina** — spalona energia pochodzi tylko z Garmin Connect
  (zobacz [Podłączenie konta Garmin](garmin.md)). Aplikacja nigdy jej nie
  wymyśla. W trybie offline nic nowego z Garmina nie przychodzi.
- **dzień trwa** — dzisiaj, do północy: obie liczby jeszcze rosną.

Pod tabelą jedno zdanie mówi, ile z siedmiu dni ma bilans i jaka jest ich
średnia, więc średniej z dwóch dni nikt nie weźmie za średnią z tygodnia. Jeśli
część energii zjedzonej w te dni była szacunkiem, panel podaje ile.

## Czego jeszcze tu nie ma

- Skanowania kodu kreskowego aparatem. Kod można wyszukać, wpisując go, ale nic
  jeszcze nie odczytuje go z opakowania.

Jest planowane. Twoje własne produkty, lista ostatnio używanych i katalog
produktów, jeśli go zaimportowano, to ta część bazy jedzenia, która działa
zupełnie bez internetu — a w trybie offline są nią w całości.
