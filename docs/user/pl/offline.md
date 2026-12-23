# Praca bez internetu

Aplikacja może działać na komputerze, który nigdy nie łączy się z internetem,
albo na takim, z którego po prostu wolisz, żeby nic nie wychodziło. Ten rozdział
wyjaśnia, co się wtedy zmienia i jak zainstalować aplikację na komputerze bez
połączenia.

## Czym jest tryb offline

**Tryb offline** to przełącznik. Gdy jest włączony, aplikacja **nie łączy się z
niczym poza Twoim komputerem**: ani z Garminem, ani z Open Food Facts, ani z
żadnym asystentem w internecie. Nie chodzi o to, że przestaje próbować, gdy
połączenie się nie uda; ona w ogóle go nie zaczyna.

Wszystko, co już zapisałeś, zostaje na swoim miejscu, a każdy ekran nadal się
otwiera.

## Włączanie

1. Otwórz **Ustawienia** z listy po lewej stronie.
2. Znajdź panel **Tryb offline** i włącz go.

   *Na górze każdego ekranu pojawia się słowo **Offline** i zostaje tam, dopóki
   przełącznik jest włączony.*

Zmiana działa od razu i zostaje zapamiętana przy następnym uruchomieniu
aplikacji. Wyłącza się go tak samo.

Jeśli uruchamiasz aplikację poleceniem opisanym w rozdziale
[Instalacja aplikacji](installation.md), możesz też dopisać do niego `--offline`:

```
open-garmin-insights --offline
```

Działa to tylko przy tym jednym uruchomieniu i potem jest zapominane.
Zapamiętywany jest przełącznik w Ustawieniach.

## Co nadal działa

- Każdy ekran, każdy wykres i każda liczba, która już jest w bazie.
- [Wysyłanie plików z zegarka](upload.md), także odczytywanie folderu zegarka
  przez aplikację. Kabel USB to nie jest połączenie z internetem.
- Dziennik żywieniowy z Twoimi produktami i przepisami oraz katalog produktów,
  jeśli go zaimportowałeś: zobacz
  [Dziennik żywieniowy](nutrition.md#produkty-bez-internetu-katalog-produktów).
- Masa ciała wpisywana ręcznie.
- [Kopie zapasowe](backup.md) i [eksport do CSV lub JSON](export.md).
- Asystent, z modelem działającym na tym komputerze (zobacz niżej).
- Ten podręcznik, który jest częścią aplikacji.

## Co jest ukryte i dlaczego

Te elementy są **usuwane z ekranu**, gdy tryb offline jest włączony, a nie
zostawiane po to, żeby nie zadziałały po naciśnięciu:

- Logowanie do Garmina i synchronizacja. Ekran Dane mówi zamiast tego, że tryb
  offline jest włączony.
- Wyszukiwanie produktu w Open Food Facts, po kodzie kreskowym i po nazwie.
- Claude jako asystent, bo Claude jest usługą w internecie.

**Tryb offline dotyczy tej aplikacji, a nie reszty Twojego komputera.** Jeśli
folder kopii zapasowych jest folderem, który OneDrive, Dysk Google albo Dropbox
kopiuje do internetu, ten program nadal wyśle kopie zapisane tam przez
aplikację. A program podłączony przez MCP (zobacz
[Podłączanie innego programu](mcp.md)) sam decyduje, dokąd trafia to, co
odczyta.

## Asystent bez internetu

Tryb offline dopuszcza model działający na **tym komputerze** i nic innego.
Adres na innym urządzeniu, nawet w Twoim domu, jest odrzucany. Jak go
skonfigurować, opisuje rozdział
[Ustawienia](settings.md#wybór-modelu-dla-asystenta).

Nic innego w aplikacji nie potrzebuje modelu: bez niego ekran Asystent mówi, że
model nie jest skonfigurowany, a cała reszta działa dalej.

## Instalacja na komputerze bez internetu

Najprostszy sposób to **gotowy plik** opisany w rozdziale
[Instalacja aplikacji](installation.md). To jeden plik, który zawiera wszystko,
czego aplikacja potrzebuje, więc:

1. Na komputerze z internetem pobierz plik dla systemu operacyjnego komputera,
   na którym ma działać.
2. Skopiuj go na komputer bez internetu, na przykład na pendrivie.
3. Kliknij go tam dwukrotnie.

   *Otwiera się przeglądarka, dokładnie tak, jak opisuje rozdział
   [Pierwsze uruchomienie](first-start.md).*

Ten plik nigdy nie potrzebuje internetu do uruchomienia. Włącz tryb offline tak,
jak opisano wyżej, żeby aplikacja nie próbowała łączyć się z Garminem ani z Open
Food Facts.

Jest też sposób dla osób, które korzystają z terminala: instalacja z folderu
plików przygotowanego na komputerze z internetem. Opisuje go polski plik README
projektu (`README.pl.md`), w części „Instalacja bez połączenia z internetem”.

## Jak sprawdzamy, że nic nie wychodzi

To jest sprawdzane testem, a nie tylko obiecane. Test uruchamia aplikację w
trybie offline z danymi w środku, otwiera po kolei każdy ekran i zapisuje każde
połączenie, które własny kod aplikacji próbuje nawiązać z czymś poza komputerem,
oraz każdą stronę, którą przeglądarka wczytuje skądkolwiek indziej niż z
aplikacji. (Dwie części napisane w innych językach, baza danych i biblioteka
łącząca się z Garminem, są odcinane od sieci w inny sposób i sprawdzają to inne
testy.) Obie
listy muszą zostać puste. Potem prosi o każdą rzecz, której tryb offline ma
odmawiać -- Garmina, Open Food Facts, model na innym urządzeniu -- i sprawdza,
że każdej odmówiono.
