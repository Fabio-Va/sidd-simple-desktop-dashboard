"""Sposta i dati di SiDD in una cartella fuori da AppData (vedi README: sidd_dir.txt).
Da lanciare in un PowerShell normale (non dentro Claude), con SiDD chiusa:
    py -3 move_data.py "C:\\Users\\TUO\\Documents\\SiDD"
Copia (non sposta) tutto il contenuto di %APPDATA%\\SiDD e scrive sidd_dir.txt accanto al programma.
Per tornare indietro basta cancellare sidd_dir.txt."""
import os
import shutil
import sys
from pathlib import Path

import datadir

if len(sys.argv) != 2:
    sys.exit(__doc__)
src = Path(os.environ["APPDATA"]) / "SiDD"
dst = Path(sys.argv[1])
if not (src / "data.json").exists():
    sys.exit(f"Non trovo {src / 'data.json'}")
if (dst / "data.json").exists():
    sys.exit(f"{dst} ha già un data.json: non lo sovrascrivo")
dst.mkdir(parents=True, exist_ok=True)
for item in src.iterdir():
    if item.name in ("sidd.lock",):
        continue
    if item.is_dir():
        shutil.copytree(item, dst / item.name, dirs_exist_ok=True)
    else:
        shutil.copy2(item, dst / item.name)
pointer = datadir.program_dir() / datadir.POINTER
pointer.write_text(str(dst) + "\n", encoding="utf-8")
print(f"Dati copiati in {dst}\nScritto {pointer}\nOra riapri SiDD (dopo aver ricostruito l'exe).")
