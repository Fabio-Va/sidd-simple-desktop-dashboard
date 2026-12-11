"""Dove stanno i dati di SiDD: solo libreria standard, usato da SiDD e da sidd_api.

Di solito è la cartella dati dell'utente (%APPDATA%\\SiDD). Se accanto al programma (SiDD.exe,
sidd.py, sidd_api.py) c'è un file `sidd_dir.txt` con un percorso, i dati stanno lì. Serve quando
un programma impacchettato (come l'app Claude per Windows) vede un %APPDATA% suo, diverso dal
tuo: una cartella fuori da AppData è la stessa per tutti."""
import os
import sys
from pathlib import Path

POINTER = "sidd_dir.txt"


def program_dir():
    """Cartella del programma (accanto a SiDD.exe o ai .py)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def override():
    """Cartella indicata da sidd_dir.txt, o None."""
    try:
        text = (program_dir() / POINTER).read_text(encoding="utf-8-sig")
    except OSError:
        return None
    line = next((x.strip().strip('"') for x in text.splitlines() if x.strip() and not x.startswith("#")), "")
    return Path(os.path.expandvars(line)).expanduser() if line else None
