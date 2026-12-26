#!/usr/bin/env python3
"""Przepakowuje filmy Gorky 17 z ASF do AVI, żeby Wine/Proton pokazywał obraz, a nie tylko dźwięk.

amstream w Wine otwiera tylko pierwszą ścieżkę pliku ASF, czyli dźwięk. AVI idzie inną drogą i działa.
Obraz MP43 jest kopiowany bez rekompresji, a dźwięk zamieniany na PCM. Dekoder w Protonie nie zna
starszego MPG4 (incubus.asf), więc ten jeden film jest przekodowywany do MP43.
Nazwy plików się nie zmieniają, bo Wine rozpoznaje format po zawartości.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

FPS, RATE, ALIGN = 15, 44100, 4
FOURCC, VERSION = b"MP43", 43
TIMEOUT = 30
ASF_MAGIC = b"\x30\x26\xb2\x75"
DEFAULT_DIR = Path.home() / "Games/gorky17/drive_c/ZOOM PLATFORM/TopWare Interactive/Gorky 17"
ELEMENTS = ["asfdemux", "decodebin", "avdec_msmpeg4v1", "avenc_msmpeg4", "avdec_wmav1", "audioconvert"]
PACKAGES = "python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-ugly gstreamer1.0-libav"
RECODE = "video/x-msmpeg ! decodebin ! videoconvert ! avenc_msmpeg4 pass=quant quantizer=2 gop-size=15"
PCM = ("audio/x-wma; audio/mpeg ! decodebin ! audioconvert ! audioresample ! "
       f"audio/x-raw,format=S16LE,rate={RATE},channels=2")


def read_track(path, branch):
    """Zwraca [(czas, dane, czy_kluczowa)] i opis formatu jednej ścieżki."""
    pipe = Gst.parse_launch(f"filesrc name=src ! asfdemux ! {branch} ! appsink name=out sync=false")
    pipe.get_by_name("src").set_property("location", str(path))
    sink, bus, items, caps = pipe.get_by_name("out"), pipe.get_bus(), [], None
    pipe.set_state(Gst.State.PLAYING)
    try:
        while True:
            sample = sink.emit("try-pull-sample", TIMEOUT * Gst.SECOND)
            if error := bus.pop_filtered(Gst.MessageType.ERROR):
                raise RuntimeError(f"{path.name}: {error.parse_error()[0].message}")
            if sample is None:
                if not sink.get_property("eos"):
                    raise RuntimeError(f"{path.name}: brak danych przez {TIMEOUT} s")
                break
            buf, caps = sample.get_buffer(), sample.get_caps().get_structure(0)
            key = not buf.has_flags(Gst.BufferFlags.DELTA_UNIT)
            # Enkoder przesuwa PTS o 1000 godzin, więc liczy się czas względem segmentu.
            pts = sample.get_segment().to_running_time(Gst.Format.TIME, buf.pts)
            items.append((pts / 1e9, buf.extract_dup(0, buf.get_size()), key))
    finally:
        pipe.set_state(Gst.State.NULL)
    if not items:
        raise RuntimeError(f"{path.name}: brak obrazu lub dźwięku")
    return items, caps


def read_asf(path):
    video, caps = read_track(path, "video/x-msmpeg")
    if caps.get_int("msmpegversion")[1] != VERSION:
        video, caps = read_track(path, RECODE)
    audio, _ = read_track(path, PCM)
    return video, caps, audio


def chunk(tag, data):
    return tag + struct.pack("<I", len(data)) + data + b"\0" * (len(data) & 1)


def lst(kind, data):
    return chunk(b"LIST", kind + data)


def convert(src, dst):
    video, caps, audio = read_asf(src)
    width, height = caps.get_int("width")[1], caps.get_int("height")[1]
    # Puste klatki oznaczają „powtórz poprzednią” i zachowują przerwy z oryginału.
    slots = []
    for pts, data, key in video:
        slots += [(b"", False)] * (round(pts * FPS) - len(slots))
        slots.append((data, key))
    pcm = bytes(round(audio[0][0] * RATE) * ALIGN) + b"".join(a[1] for a in audio)

    movi, index = bytearray(b"movi"), bytearray()

    def add(tag, data, flags):
        index.extend(tag + struct.pack("<III", flags, len(movi), len(data)))
        movi.extend(chunk(tag, data))

    step = RATE // FPS * ALIGN
    for n in range(max(len(slots), -(-len(pcm) // step))):
        if part := pcm[n * step:(n + 1) * step]:
            add(b"01wb", part, 0x10)
        if n < len(slots):
            add(b"00dc", slots[n][0], 0x10 if slots[n][1] else 0)

    big = max(len(s[0]) for s in slots)
    avih = struct.pack("<14I", 1000000 // FPS, 0, 0, 0x110, len(slots), 0, 2, big, width, height, 0, 0, 0, 0)
    vstrh = struct.pack("<4s4sIHHIIIIIIII4H", b"vids", FOURCC, 0, 0, 0, 0, 1, FPS, 0, len(slots), big,
                        0xFFFFFFFF, 0, 0, 0, width, height)
    vstrf = struct.pack("<IiiHH4sIiiII", 40, width, height, 1, 24, FOURCC, width * height * 3, 0, 0, 0, 0)
    astrh = struct.pack("<4s4sIHHIIIIIIII4H", b"auds", b"\0" * 4, 0, 0, 0, 0, ALIGN, RATE * ALIGN, 0,
                        len(pcm) // ALIGN, step, 0xFFFFFFFF, ALIGN, 0, 0, 0, 0)
    astrf = struct.pack("<HHIIHH", 1, 2, RATE, RATE * ALIGN, ALIGN, 16)
    hdrl = lst(b"hdrl", chunk(b"avih", avih)
               + lst(b"strl", chunk(b"strh", vstrh) + chunk(b"strf", vstrf))
               + lst(b"strl", chunk(b"strh", astrh) + chunk(b"strf", astrf)))
    body = b"AVI " + hdrl + chunk(b"LIST", bytes(movi)) + chunk(b"idx1", bytes(index))
    dst.write_bytes(chunk(b"RIFF", body))
    return len(video), len(slots), len(pcm) / RATE / ALIGN


def game_running():
    return subprocess.run(["pgrep", "-x", r"gorky17\.exe"], stdout=subprocess.DEVNULL).returncode == 0


def find(folder, name):
    """Szuka podkatalogu bez względu na wielkość liter."""
    return next((p for p in folder.iterdir() if p.is_dir() and p.name.lower() == name), None)


def repair(avi, backup):
    todo = [p for p in sorted(avi.iterdir()) if p.suffix.lower() == ".asf" and p.open("rb").read(4) == ASF_MAGIC]
    if not todo:
        print("Nie ma nic do zrobienia: filmy są już przepakowane.")
        return
    missing = [e for e in ELEMENTS if not Gst.ElementFactory.find(e)]
    if missing:
        sys.exit(f"Brakuje elementów GStreamera: {', '.join(missing)}\nZainstaluj: sudo apt install {PACKAGES}")
    temp = avi.with_name("avi-nowe")
    temp.mkdir(exist_ok=True)
    try:
        for path in todo:
            frames, slots, sound = convert(path, temp / path.name)
            print(f"{path.name:20} klatki {frames:5}  obraz {slots / FPS:7.2f} s  dźwięk {sound:7.2f} s", flush=True)
        # Gra jest ruszana dopiero, gdy wszystkie filmy się udały i mają kopię.
        backup.mkdir(exist_ok=True)
        for path in todo:
            if not (backup / path.name).exists():
                shutil.copy2(path, backup / path.name)
        for path in todo:
            os.replace(temp / path.name, path)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    print(f"Gotowe: {len(todo)} filmów. Oryginały są w: {backup}")


def restore(avi, backup):
    files = sorted(backup.glob("*")) if backup.is_dir() else []
    if not files:
        sys.exit(f"Nie ma kopii oryginałów w: {backup}")
    for path in files:
        shutil.copy2(path, avi / path.name)
    print(f"Przywrócono {len(files)} oryginalnych filmów.")


def main():
    parser = argparse.ArgumentParser(description="Naprawia filmy Gorky 17 pod Wine/Proton (brak obrazu).")
    parser.add_argument("katalog_gry", nargs="?", type=Path, default=DEFAULT_DIR,
                        help="katalog z gorky17.exe (domyślnie: %(default)s)")
    parser.add_argument("--przywroc", action="store_true", help="przywróć oryginalne filmy z kopii")
    args = parser.parse_args()
    avi = find(args.katalog_gry, "avi") if args.katalog_gry.is_dir() else None
    if not avi:
        sys.exit(f"Nie widzę katalogu avi w: {args.katalog_gry}")
    if game_running():
        sys.exit("Gra jest uruchomiona. Zamknij ją i spróbuj ponownie.")
    backup = avi.with_name("avi-oryginalne")
    if args.przywroc:
        restore(avi, backup)
    else:
        Gst.init(None)
        try:
            repair(avi, backup)
        except RuntimeError as error:
            sys.exit(f"Błąd: {error}\nFilmy w grze nie zostały zmienione.")


if __name__ == "__main__":
    main()
