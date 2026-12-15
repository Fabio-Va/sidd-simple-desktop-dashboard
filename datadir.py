"""Dove stanno i dati di SiDD: solo libreria standard, usato da SiDD e da sidd_api.

Di solito è la cartella dati dell'utente (%APPDATA%\\SiDD). Se accanto al programma (SiDD.exe,
sidd.py, sidd_api.py) c'è un file `sidd_dir.txt` con un percorso, i dati stanno lì. Serve quando
un programma impacchettato (come l'app Claude per Windows) vede un %APPDATA% suo, diverso dal
tuo: una cartella fuori da AppData è la stessa per tutti.

Qui anche le regole con cui SiDD e sidd_api scrivono lo stesso data.json senza perdersi modifiche: writing()
(una scrittura alla volta), merge() (cosa ha cambiato chi, chiave per chiave) e replace() (che riprova su Windows)."""
import contextlib
import time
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


def merge(base, ours, theirs):
    """data.json cambiato da SiDD (ours) e da fuori (theirs) a partire da base: chiave per chiave, si prende la
    modifica di SiDD solo dove da fuori non è cambiato niente; se è cambiata da tutte e due, vince quella di fuori."""
    out = dict(theirs)
    for k, v in ours.items():
        if v != base.get(k) and theirs.get(k) == base.get(k):
            out[k] = v
    return out


@contextlib.contextmanager
def writing(path, wait=3.0):
    """Una scrittura di data.json alla volta tra SiDD e sidd_api: dal controllo «è cambiato?» al salvataggio
    nessun altro deve poter scrivere in mezzo."""
    lock = path.with_suffix(".write.lock")
    end = time.monotonic() + wait
    fd = None
    while fd is None:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except OSError:
            try:
                if time.time() - lock.stat().st_mtime > 10:
                    lock.unlink()  # rimasto da un programma chiuso a metà scrittura
                    continue
            except OSError:
                pass
            if time.monotonic() > end:
                raise TimeoutError(f"data file busy: {lock}")
            time.sleep(0.02)
    try:
        yield
    finally:
        os.close(fd)
        with contextlib.suppress(OSError):
            lock.unlink()


def replace(tmp, path, tries=20):
    """tmp.replace(path), che su Windows fallisce finché un altro programma sta leggendo il file: riprova."""
    for n in range(tries):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.05)
