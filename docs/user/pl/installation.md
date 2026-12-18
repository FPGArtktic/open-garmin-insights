# Instalacja aplikacji

Są dwa sposoby instalacji i wystarczy jeden z nich. Oba dają tę samą aplikację.

> **Nic nie jest jeszcze opublikowane.** Projekt nie ma wydania i nie ma go w
> PyPI, więc poniższe polecenia opisują gotową instalację, ale dzisiaj nie
> działają. Do tego czasu aplikację uruchamia się z kodu źródłowego.

## Który sposób wybrać?

| | Gotowy plik | Polecenie |
|---|---|---|
| Trzeba coś wcześniej zainstalować | Nie | Tak, jedno narzędzie |
| Aktualizacja | Pobranie nowego pliku | Jedno polecenie |
| Dobre, gdy | Nigdy nie używałeś terminala | Terminal Ci nie przeszkadza |

## Sposób 1: gotowy plik

1. Otwórz stronę Releases projektu.
2. Pobierz plik dla swojego systemu: kończący się na `.exe` dla Windows,
   kończący się na `linux-x86_64` dla Linuksa.
3. Kliknij go dwukrotnie.

**W systemie Windows zobaczysz niebieskie ostrzeżenie** z napisem „System
Windows ochronił Twój komputer”. Pojawia się ono przy każdym programie, który
nie wykupił certyfikatu, a ten go nie ma. Kliknij **Więcej informacji**, a potem
**Uruchom mimo to**.

## Sposób 2: polecenie

1. Zainstaluj `uv`, małe narzędzie instalujące programy w Pythonie.
2. Otwórz terminal i wpisz:

   ```
   uv tool install open-garmin-insights
   ```

3. Następnie uruchom aplikację:

   ```
   open-garmin-insights
   ```

## Sprawdzenie, czy się udało

Przeglądarka otworzy się pod adresem zaczynającym się od `http://127.0.0.1:`.
Ten adres oznacza „ten komputer i nic poza nim”: aplikacja nie jest dostępna z
internetu ani z innego komputera w Twojej sieci.

Jeśli przeglądarka nie otworzy się sama, adres zostanie wypisany w terminalu i
możesz go skopiować.

## Gdzie są Twoje dane

Dokładne foldery znajdziesz w rozdziale [Twoja prywatność](privacy.md). Nic nie
jest zapisywane obok samego pliku aplikacji, więc przeniesienie lub usunięcie
tego pliku nigdy nie usuwa Twoich danych.
