# Pierwsze uruchomienie

## Co się dzieje

1. Aplikacja tworzy folder na Twoje dane, jeśli jeszcze go nie ma.
2. Tworzy pustą bazę danych — jeden plik, w którym znajdzie się wszystko.
3. Uruchamia mały serwer na Twoim własnym komputerze.
4. Przeglądarka otwiera się na ekranie Przegląd.

Nic nigdzie nie jest wysyłane i nikt nie prosi Cię o założenie konta. Konta nie
ma: aplikacja jest Twoja i działa wyłącznie na Twoim komputerze.

## Wybór języka

Aplikacja sprawdza język systemu i sama wybiera polski albo angielski. Aby go
zmienić, użyj przełącznika języka na pasku na górze okna. Zmiana działa od razu,
bez ponownego uruchamiania.

## Jasny i ciemny motyw

Obok niego, na tym samym pasku, jest przełącznik jasnego i ciemnego motywu.
Dopóki sam nie wybierzesz, aplikacja idzie za ustawieniem systemu.

## Jeśli ekrany są puste

Bo są. W bazie nie ma nic, dopóki czegoś nie dodasz, a każdy ekran mówi to
wprost, zamiast pokazywać wykres z niczego. Przegląd mówi to raz, a jego przycisk
otwiera ekran Dane, na którym wgrywa się pliki i łączy konto Garmin.

## Jeśli adres jest już zajęty

Aplikacja sama wybierze kolejny wolny i powie, którego użyła. Nie musisz nic
robić.

## Jeśli odmawia uruchomienia i wspomina o OneDrive albo Dropboxie

W Windowsie aplikacja nie ma własnego okna, więc pierwszym znakiem jest po
prostu to, że nic się nie otwiera. Komunikat trafia do pliku
`open-garmin-insights.log` w folderze z Twoimi danymi; mówi, że folder z danymi
leży w folderze, który program synchronizujący kopiuje do internetu, i podaje
nazwę znalezionej usługi. W Linuksie, gdzie uruchamia się ją z terminala, ten
sam komunikat pojawia się tam.

Dzieje się tak tylko wtedy, gdy sam przeniosłeś tam folder z danymi — aplikacja
nigdy go tam nie umieszcza. Odmawia, zamiast działać dalej, i warto wiedzieć
dlaczego: baza danych to jeden plik, do którego w danej chwili może pisać tylko
jeden program. Program synchronizujący jest drugim. Może wysłać plik w połowie
zapisu albo trzymać go otwarty, gdy aplikacja go potrzebuje, a skutkiem jest
uszkodzona baza — nie dziś, tylko któregoś dnia, którego nie da się przewidzieć,
i to na jedynej kopii wszystkiego, co zapisałeś.

Wskaż folder z danymi w zwykłym miejscu i uruchom ponownie. **Z kopiami
zapasowymi jest inaczej**: one *mają* być kopiowane gdzie indziej, a folder
synchronizowany jest dla nich dobrym miejscem — pod warunkiem, że mają hasło.
