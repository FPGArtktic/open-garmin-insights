# Ustawienia

Ekran Ustawienia to miejsce, w którym mówisz aplikacji, jak ma się zachowywać.
Wszystko na nim działa od razu; nic nie wymaga ponownego uruchomienia.

**Nic tutaj nie zmienia żadnego pomiaru.** Twój zegarek zapisał metry, sekundy i
kilogramy i to właśnie zostaje w bazie, cokolwiek wybierzesz poniżej. Ustawienia
zmieniają sposób, w jaki te liczby są Ci pokazywane, i to, gdzie trafiają nowe
pliki — nigdy to, co zostało zapisane.

## Język

Angielski albo polski. Przy pierwszym uruchomieniu aplikacja wybiera go na
podstawie języka Twojego komputera, a zmienić możesz go tutaj albo na pasku na
górze okna. **Oba robią dokładnie to samo** i oba są zapamiętywane: wybrany
język jest tym, od którego aplikacja zacznie następnym razem — i w tej
przeglądarce, i w każdej innej.

Ten ekran istnieje dla rzeczy, które nie mają gdzie indziej mieszkać, a nie
dlatego, że kontrolka na pasku jest w czymś gorsza. Jeśli korzystasz tylko z
paska, ten panel nigdy nie będzie Ci potrzebny.

## Jednostki

Metryczne albo imperialne (US). **Metryczne, dopóki tego nie zmienisz**, tak
samo w interfejsie angielskim jak w polskim, bo to właśnie zapisuje zegarek.

Imperialne pokazują odległości w milach, krótsze w jardach, wysokość w stopach,
tempo na milę, prędkość w milach na godzinę, wagę w funtach, a temperaturę w
stopniach Fahrenheita.

Język i jednostki są od siebie niezależne. Polski z jednostkami imperialnymi to
całkiem zwyczajne połączenie i nadal pisze przecinek dziesiętny, bo język
decyduje o tym, jak liczba jest zapisana, a jednostki o tym, która to liczba.

## Tryb offline

Włącz go, a **nic nie opuści tego komputera**. Synchronizacja z Garminem,
wyszukiwanie produktów, kafelki map i sprawdzanie aktualizacji są wyłączone i
ukryte, a nie zostawione na ekranie po to, żeby nie zadziałały po naciśnięciu.
Trasa nadal jest rysowana z pozycji zapisanych przez zegarek; po prostu nie ma
pod nią mapy.

Wszystko, co nie potrzebuje internetu, działa dokładnie jak wcześniej: pliki
wgrane z zegarka, każdy ekran, każdy wykres i każda liczba, która już jest w
bazie. Produkty nadal można znaleźć po kodzie kreskowym i po nazwie, jeśli
zaimportowano katalog produktów: zobacz
[Dziennik żywieniowy](nutrition.md#produkty-bez-internetu-katalog-produktów).

To ten sam przełącznik co opcja `--offline` opisana w rozdziale
[Praca bez internetu](offline.md#włączanie). Zmiana tutaj działa od razu i zostaje
zapamiętana, więc następnym razem nie musisz uruchamiać aplikacji inaczej.

### Jak często synchronizuje się Garmin

Pod przełącznikiem pole **Synchronizacja z Garmin** ustala, jak często aplikacja
sama pobiera nowe dane z Garmina: co godzinę, co 3, 6, 12 albo 24 godziny.
Domyślnie co 6 godzin. Przycisk **Synchronizuj teraz** na ekranie Dane działa w
każdej chwili, niezależnie od tego wyboru. W trybie offline to pole jest ukryte,
bo nic się nie synchronizuje. Zobacz [Podłączenie konta Garmin](garmin.md).

## Prywatność trasy

Trasa zwykle zaczyna się i kończy w Twoim domu, dlatego każda mapa trasy pomija
część śladu blisko jego pierwszego i ostatniego punktu. Pole **Ukryte wokół
startu i mety** ustala, ile: 100, 200, 300, 500 metrów albo 1 kilometr (w jardach
i milach, jeśli wybrałeś jednostki imperialne). Domyślnie 300 metrów.
To najmniej, ile jest ukryte: ukryty obszar sięga w jedną stronę nawet dwa razy
dalej, żeby jego środek nie wskazywał Twoich drzwi. Dlaczego i przed czym to
chroni, a przed czym nie, opisuje [Mapy i filmy z trasy](privacy.md#mapy-i-filmy-z-trasy).

1. Otwórz listę pod **Ukryte wokół startu i mety** i wybierz odległość.
   Zapisuje się od razu i używa jej każda mapa, film i obraz z trasy, także
   aktywności zaimportowanych wcześniej.

**Wyłączone: pokaż cały ślad** jest na tej samej liście, ale nie zapisuje się od
razu. Najpierw okno mówi, co to znaczy: każda mapa trasy pokaże wtedy dokładnie,
gdzie zaczęła się i skończyła każda aktywność, a przy większości z nich to Twój
dom, i każdy, kto zobaczy Twój ekran albo jego zrzut, zobaczy to miejsce.

2. Aby mimo to wyłączyć, wybierz **Wyłączone: pokaż cały ślad**, przeczytaj okno
   i naciśnij **Pokaż cały ślad**.
   Pod listą panel mówi teraz, że ukrywanie jest wyłączone.

Jeśli zamiast tego naciśniesz **Anuluj**, nic się nie zmieni. Wybierz odległość
w dowolnej chwili, żeby znów włączyć ukrywanie.

## Twoje posiłki

**Posiłki** to lista posiłków twojego dziennika, w kolejności, w jakiej pokazuje
je dziennik. Nazwy nadała im aplikacja przy pierwszym uruchomieniu, w języku, w
którym ją uruchomiono, i tutaj możesz to zmienić.

Aby zmienić nazwę posiłku:

1. Wpisz nową nazwę w jego polu.
2. Kliknij **Zapisz nazwę**.

   Nowa nazwa pojawia się na ekranie Dieta każdego dnia, razem ze wszystkim, co
   wpisałeś już pod starą.

Aby dodać posiłek:

1. Wpisz jego nazwę w polu **Nowy posiłek**.
2. Kliknij **Dodaj posiłek**.

   Pojawia się na końcu listy i na końcu ekranu Dieta.

Aby przesunąć posiłek, kliknij strzałkę w górę albo w dół obok niego. Ekran
Dieta pokazuje posiłki w nowej kolejności.

Kosz obok posiłku usuwa go i jest widoczny tylko przy posiłku, w którym nic nie
wpisano. Posiłek z wpisami pokazuje zamiast niego ich liczbę, bo usunięcie go
zabrałoby te wpisy z każdego dnia, w którym je dodałeś, i zmieniło sumy tych
dni. Takiemu posiłkowi lepiej zmienić nazwę, niż go usuwać.

Dwa posiłki nie mogą mieć tej samej nazwy, nawet jeśli jedna jest zapisana
wielkimi literami, a druga nie. Dziennik zawsze ma co najmniej jeden posiłek i
mieści najwyżej dwanaście.

## Cele na dni tygodnia

**Cele na dni tygodnia** to lista siedmiu dni tygodnia. Każdy dzień jest
porównywany z twoim codziennym celem, tym ustawionym na ekranie Dieta, chyba że
nadasz mu tutaj własny cel: na przykład lżejszą niedzielę albo więcej energii w
dniu długiego biegu.

Aby nadać dniowi własny cel:

1. Kliknij **Ustaw własny** obok dnia.

   Pod listą otwiera się formularz, wypełniony na początek twoim codziennym
   celem.

2. Wpisz energię na ten dzień, a jeśli chcesz, także białko, węglowodany,
   tłuszcz i wodę.
3. Kliknij **Zapisz**.

   Dzień pokazuje na liście własne wartości, a na ekranie Dieta ten dzień jest
   porównywany z nimi, z oznaczeniem, że ma własny cel.

Aby zmienić własny cel dnia, kliknij **Zmień** obok niego. Aby przywrócić dniowi
codzienny cel, kliknij **Użyj codziennego**: własne wartości dnia znikają i
znowu obowiązuje cel codzienny.

## Gdzie trafiają kopie zapasowe

Są tu dwie rzeczy: folder, do którego zapisywane są kopie, i to, ile z nich jest
przechowywanych. *Kiedy* są zapisywane, ustawiasz na ekranie Dane, razem z
hasłem — patrz [Kopie zapasowe i przywracanie danych](backup.md).

1. Wpisz pełną ścieżkę folderu albo naciśnij **Użyj folderu domyślnego**, żeby
   wskazać ten w Twoich Dokumentach.
2. Naciśnij **Zapisz**.
3. Ekran napisze poniżej, gdzie kopie trafiają od teraz.

Jeśli folderu jeszcze nie ma, aplikacja go utworzy. Jeśli nie może — ścieżka
prowadzi do wnętrza pliku albo na dysk, na którym nie da się pisać — powie o tym
i niczego nie zmieni, żebyś mógł to poprawić zamiast odkrywać problem dopiero
wtedy, gdy przyjdzie pora na pierwszą kopię.

Ścieżka względna, czyli taka, która nie zaczyna się od początku dysku, jest
odrzucana celowo. Zostałaby odczytana jako „względem miejsca, z którego
aplikacja akurat została uruchomiona”, a to nie jest miejsce, które wybrałeś,
ani takie, które potrafiłbyś potem odnaleźć.

**Kopie już zapisane zostają tam, gdzie są.** To ustawienie zmienia tylko to,
dokąd trafi następna. Jeśli chcesz mieć stare w nowym folderze, przenieś je sam;
to zwykłe pliki.

Jeśli wskazany folder wygląda na taki, który odbija Twój program chmurowy, ekran
to napisze. Ma to znaczenie, bo kopia zapisywana tam według harmonogramu musi
być zaszyfrowana, a więc jej hasło musi zostać zapamiętane; o to poprosi Cię
ekran Dane.

### Ile przechowywać

Od 1 do 365. Porządkowane są wyłącznie kopie, **które ten komputer zapisał
według harmonogramu**: kopia wyeksportowana ręcznie i wszystko, co do folderu
włożył inny komputer, zostają nietknięte.

## Wybór modelu dla asystenta

Panel **Asystent** mówi, który model odpowiada na ekranie Asystenta: żaden
(asystent wyłączony), model lokalny albo Claude. Nic innego w aplikacji nie
potrzebuje modelu: każdy ekran, każdy wykres i każda liczba działają całkiem bez
niego. Jak zadać mu pytanie, opisuje rozdział
[Pytania do asystenta](assistant.md).

Model lokalny działa na Twoim komputerze, w programie, który instalujesz osobno — ten
projekt sprawdzał Ollamę i llama.cpp. Aplikacja nigdy nie pobiera ani nie
instaluje modelu.

1. Wpisz adres, pod którym ten program nasłuchuje. Ollama zwykle ma
   `http://127.0.0.1:11434`. `http://` można pominąć.
2. Naciśnij **Zapytaj, co oferuje**. To tylko sprawdza; nic nie zapisuje.
3. Modele, które ten program ma, zostaną wypisane. Wybierz jeden, a adres i model
   zapiszą się razem. Jeśli asystent był wyłączony, zacznie używać tego modelu;
   jeśli używa Claude, nadal będzie używał Claude.

Nikt nie powinien musieć wpisywać identyfikatora modelu — stąd przycisk.

Pod listą jest pole **Model** z samym identyfikatorem. Wybór powyżej wypełnia je,
a jednocześnie to ono pokazuje jutro, który model jest zapisany — lista istnieje
tylko wtedy, gdy ekran jest otwarty. Można do niego wpisywać i czasem trzeba:
program, który nie odpowiada na **Zapytaj, co oferuje**, nadal może być tym,
którego chcesz użyć, a wtedy identyfikator jest jedynym sposobem, żeby nazwać
model. Naciśnij **Zapisz**, a adres i model zostaną zapisane jako para.

Są parą, bo jedno bez drugiego jest bezużyteczne: identyfikator modelu nic nie
znaczy bez adresu, pod którym ten model działa. Dlatego **Zapisz** zapisuje oba —
i tak samo zapisuje się program, który przeniósł się na inny port: wpisz nowy
adres i naciśnij Zapisz, a wybrany wcześniej model zostaje bez zmian.

### Co znaczą oznaczenia obok modelu

**niesprawdzony** jest przy każdym modelu i nie jest to formalność. Asystent
działa tak, że prosi model o wywołanie własnych funkcji tej aplikacji — żeby
sprawdzić produkt, żeby odczytać tydzień treningów. Model, który pięknie pisze i
nigdy ich nie wywołuje, jest tu bezużyteczny, a to, czy dany model potrafi to
zrobić, ten projekt sprawdza model po modelu. Kilka zostało sprawdzonych, a
wyniki, razem z tym, co każdy zrobił źle, są w pliku README projektu. Aplikacja
mimo to oznacza każdy model jako niesprawdzony, bo nazwa na tej liście to ta,
którą nadał mu program udostępniający model, i z samej nazwy nie da się poznać,
który wynik do niej należy. Uczciwiej jest to napisać niż pokazać listę
wyglądającą jak menu.

**niewczytany** znaczy, że ten program wie o modelu, ale nie wczytał go do
pamięci. Można go wybrać; trzeba tylko liczyć się z tym, że pierwsza odpowiedź
potrwa znacznie dłużej niż kolejne, bo z dysku schodzi kilka gigabajtów.

### Gdy nic nie odpowiada

Komunikat mówi, która z możliwych rzeczy faktycznie się wydarzyła, bo każda
wymaga czego innego:

- **To nie jest adres.** Litera w numerze portu, niezamknięty nawias, słowo
  tam, gdzie powinien być adres. `http://` można pominąć — `127.0.0.1:11434`
  zostanie zrozumiane — ale reszta musi wyglądać jak adres.
- **Pod tym adresem nic nie odpowiedziało.** Program nie jest uruchomiony albo
  adres lub port są niepoprawne.
- **Odpowiadał zbyt wolno.** Często jest po prostu zajęty wczytywaniem modelu;
  spróbuj ponownie, gdy skończy.
- **Coś odpowiedziało, ale nie listą modeli.** Zwykle pod tym portem nasłuchuje
  inny program.
- **Tryb offline dopuszcza model na tym komputerze i nic poza tym.** Tryb offline
  celowo pozwala korzystać z lokalnego modelu — model na Twoim komputerze nie
  jest połączeniem z internetem. Adres gdziekolwiek indziej pozostaje odrzucony,
  a w trybie offline zostanie odrzucony także przy naciśnięciu Zapisz, zamiast
  zapisać się i zawieść później.

### Korzystanie z Claude

Claude to usługa firmy Anthropic, w internecie, płatna za użycie. Potrzebujesz
konta Anthropic i **klucza API** — hasła dla programów — który tworzysz w Claude
Console, w części **API keys**.

1. W panelu **Asystent**, w polu **Asystent używa**, wybierz
   **Claude (Anthropic)**. Poniżej pojawi się panel **Claude**.
2. Wklej klucz w pole **Klucz API** i naciśnij **Zapisz klucz**. Panel pokaże
   **Klucz jest zapisany w systemowym pęku kluczy**, a pole się opróżni: klucz
   nigdy więcej nie jest pokazywany.
3. Naciśnij **Pokaż modele dostępne dla tego klucza** i wybierz jeden. Zapisze
   się od razu.

Klucz jest przechowywany w systemowym pęku kluczy — magazynie haseł wbudowanym w
system operacyjny, na przykład w Menedżerze poświadczeń Windows — i nigdzie
indziej: ani w bazie, ani w kopii zapasowej, ani w eksporcie, ani w dzienniku.
**Usuń klucz** go stamtąd usuwa. Jeśli komputer nie ma działającego pęku kluczy,
panel to mówi i klucza nie da się zapisać.

Przy Claude Twoje pytania i liczby, które asystent odczytuje, żeby na nie
odpowiedzieć, są wysyłane do Anthropic, a Anthropic obciąża Twoje konto za każdą
odpowiedź. W trybie offline Claude nie jest w ogóle oferowany; jeśli był wybrany
wcześniej, panel mówi, że nie jest używany.

### Sprawdzanie połączenia

**Sprawdź połączenie**, w panelu **Asystent**, zadaje wybranemu modelowi jedno
trywialne pytanie i mówi, ile trwała odpowiedź: „Model gemma3:4b odpowiedział w
2,4 s.” Nie idą z nim żadne Twoje dane. Model lokalny, który dopiero się wczytuje,
za pierwszym razem odpowiada wolno, więc tu warto się o tym przekonać, a nie na
ekranie Asystenta. Jeśli się nie uda, komunikat mówi, co zawiodło, jak w części
[Gdy nic nie odpowiada](#gdy-nic-nie-odpowiada).

### Dodatkowe instrukcje

Asystent stosuje stały zestaw reguł zapisanych w aplikacji: odpowiadaj na
podstawie danych, nigdy nie podawaj kalorii, które z nich nie pochodzą, mów, gdy
danych brakuje, nie udzielaj porad medycznych. **Dodatkowe instrukcje** są
dopisywane po tych regułach — na przykład „odpowiadaj krótkimi zdaniami” — i nie
mogą zastąpić żadnej z nich. **Pokaż stałe reguły** pokazuje cały tekst dokładnie
tak, jak jest wysyłany, z Twoimi instrukcjami na końcu; nie da się go edytować.

## Podłączenie innego programu

Program mówiący w MCP — na przykład Claude Desktop — może czytać te dane i
dopisywać kilka rzeczy do dziennika pod adresem pokazanym tutaj. **Kopiuj**
umieszcza go w schowku. Co może, czego nie może i co wtedy opuszcza Twój
komputer: [Podłączanie innego programu](mcp.md).

Adres jest na Twoim własnym komputerze i nie wymaga ani konta, ani hasła. Nic
spoza Twojego komputera nie jest w stanie się pod niego dostać.

## O aplikacji

Ostatni panel przydaje się wtedy, gdy coś pójdzie nie tak i trzeba powiedzieć, z
czego się korzysta: wersja aplikacji, wersja bazy danych w środku i dwa foldery,
których używa — jeden na samą bazę, drugi na pliki, które zapisuje dla Ciebie.
