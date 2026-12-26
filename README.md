# Gorky 17 na Linux Mint i Ubuntu

Poprawki do Gorky 17 w [wersji z ZOOM Platform](https://www.zoom-platform.com/product/gorky-17), uruchamianej przez umu i Protona. Najważniejsza przywraca **obraz w filmach**, które domyślnie mają sam dźwięk.

*In English: `filmy.py` fixes Gorky 17 cutscenes that play sound but show no picture under Wine/Proton. Run it with the folder that contains `gorky17.exe`. It keeps a backup, and `--przywroc` restores it.*

Repozytorium nie zawiera gry ani jej filmów. Potrzebny jest własny instalator.

## Mam już grę, brakuje tylko obrazu w filmach

```sh
sudo apt install python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-ugly gstreamer1.0-libav
```

```sh
python3 filmy.py "$HOME/Games/gorky17/drive_c/ZOOM PLATFORM/TopWare Interactive/Gorky 17"
```

Podaj katalog, w którym leży `gorky17.exe`. Oryginały trafiają do `avi-oryginalne` obok katalogu `avi`. Cofnięcie zmian to to samo polecenie z opcją `--przywroc`.

Do odtwarzania filmów potrzebny jest GE-Proton (patrz krok 4).

## Instalacja od zera

1. Zainstaluj 32-bitowe sterowniki graficzne. Bez nich gra kończy się błędem `DxvkError`. Pakiety dotyczą kart Intel i AMD, a dla NVIDII potrzebne są 32-bitowe biblioteki jej sterownika.

   ```sh
   sudo dpkg --add-architecture i386 && sudo apt update
   ```

   ```sh
   sudo apt install libgl1-mesa-dri:i386 libglx-mesa0:i386 mesa-vulkan-drivers:i386
   ```

2. Pobierz [zoom-platform.sh](https://github.com/ZOOM-Platform/zoom-platform.sh) w wersji `55d0ebe`. Stabilna 1.0.1 nie czyta tego instalatora i zgłasza „This doesn't seem to be a ZOOM Platform installer”.

   ```sh
   curl -fL https://zoom-platform.sh/55d0ebe -o zoom-platform.sh
   ```

   ```sh
   sed -i 's/GAMEID="zoominstall"/GAMEID="umu-zoominstall"/' zoom-platform.sh
   ```

   Druga komenda omija błąd `IndexError` w protonfixes, który występuje, gdy `GAMEID` nie ma myślnika.

3. Zainstaluj grę, podając ścieżkę do własnego instalatora:

   ```sh
   sh zoom-platform.sh Gorky-17-English-Setup-1.5.exe ~/Games/gorky17
   ```

4. Podmień skrypt startowy, z którego korzysta wpis w menu:

   ```sh
   cp gorky17.sh ~/Games/gorky17/drive_c/zoom_shortcuts/"Gorky 17.sh"
   ```

   Instalator potrafi zostawić w nim puste ścieżki. Poza tym domyślny UMU-Proton nie ma dekodera filmów i gra wisi na różowym ekranie. `gorky17.sh` używa najnowszego zainstalowanego GE-Protona, a jeśli nie ma żadnego, umu pobierze go przy pierwszym starcie (ok. 600 MB).

5. Napraw filmy, jak w poprzedniej sekcji.

Przy starcie gra pyta o tryb grafiki. Wystarczy zatwierdzić domyślny `DirectDraw HAL/Direct3D HAL`.

## Dlaczego filmy nie mają obrazu

Gra odtwarza filmy przez `amstream`. W Wine `OpenFile` bierze tylko pierwszą ścieżkę źródła, a w plikach ASF z tej gry jest nią dźwięk, więc obraz nigdy nie zostaje podłączony. Plik AVI przechodzi przez osobny rozdzielacz ścieżek i podłączają się obie.

`filmy.py` przepakowuje więc 15 filmów z ASF do AVI:

- Obraz w 14 filmach jest kopiowany bez rekompresji. `incubus.asf` używa starszego kodeka MPG4, którego dekoder w Protonie nie przyjmuje, więc jest przekodowany do MP43.
- Dźwięk jest zamieniany na PCM.
- Nazwy zostają (`.asf`), bo Wine rozpoznaje format po zawartości.

## Na czym sprawdzone

Linux Mint 27 (baza Ubuntu 26.04), X11, Intel UHD 620, GE-Proton11-20, gra 1.5 z ZOOM Platform. W grze obejrzane zostały fragmenty `topware`, `logo`, `introkon` i `incubus`. Pozostałe filmy sprawdzono tylko pod kątem zgodności klatek i czasu z oryginałem. Na czystym Ubuntu, na Waylandzie i na kartach AMD i NVIDIA nie było testów.
