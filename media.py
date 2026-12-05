"""Cartella di foto e video per il carosello: elenco dei file e titoli leggibili (senza Qt, si può provare da solo)."""
import os
import re

IMAGES = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
VIDEOS = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".webm", ".mpg", ".mpeg", ".ts"}
# sottocartelle di contenuti speciali, non da mostrare
SKIP_DIRS = {"extras", "extra", "bonus", "featurettes", "featurette", "sample", "samples", "trailers", "trailer",
             "behind the scenes", "deleted scenes", "interviews", "shorts", "other", "$recycle.bin"}
# immagini che fanno da copertina ai video della stessa cartella
POSTER = re.compile(r"(poster|cover|folder|fanart|locandina|copertina)", re.I)
MAX_FILES = 20000


def scan(folder):
    """Elenco ordinato di {"rel", "kind" ("image"|"video"), "poster" (percorso o "")}. Le immagini-copertina
    di una cartella con video diventano la copertina di quei video invece che voci a sé."""
    items = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d.casefold() not in SKIP_DIRS and not d.startswith("."))
        files = sorted(files, key=str.casefold)
        vids = [f for f in files if os.path.splitext(f)[1].casefold() in VIDEOS and "sample" not in f.casefold()]
        imgs = [f for f in files if os.path.splitext(f)[1].casefold() in IMAGES]
        posters = [f for f in imgs if POSTER.search(f)] if vids else []
        poster = os.path.join(root, posters[0]) if posters else ""
        for f in sorted(vids + [i for i in imgs if i not in posters], key=str.casefold):
            kind = "video" if f in vids else "image"
            rel = os.path.relpath(os.path.join(root, f), folder).replace("\\", "/")
            items.append({"rel": rel, "kind": kind, "poster": poster if kind == "video" else ""})
            if len(items) >= MAX_FILES:
                return items
    return items


TAGS = re.compile(r"^(blu-?ray|uhd|4k|web(-?dl|rip)?|hdtv|dvd(rip)?|brrip|bdrip|extended( edition| cut)?|"
                  r"director'?s cut|unrated( edition)?|imax|hybrid( imax)?|upscaled|open matte|remastered|"
                  r"\d{3,4}p|x26[45]|h26[45]|hevc|10bit|ita|eng|multisub|repack|proper|\(\d+\))$", re.I)
TAG_WORDS = re.compile(r"\s+(unrated|extended|imax|remastered|uncut|director'?s cut)\b.*$", re.I)


def title(rel):
    """Titolo leggibile dal nome del file: «(1997) Jackie Brown - BluRay.mkv» → «Jackie Brown (1997)»,
    «Magazine.Dreams.2023.1080p.WEB-DL.mkv» → «Magazine Dreams (2023)»."""
    name, year = title_parts(rel)
    return f"{name} ({year})" if year else name


def title_parts(rel):
    """(titolo, anno o None) dal nome del file."""
    name = re.sub(r"\s*\(\d\)$", "", os.path.splitext(os.path.basename(rel))[0])  # copie: «… (2)»
    year = None
    m = re.match(r"^\s*[\[(]((?:19|20)\d\d)[\])]\s*(.*)$", name)  # anno all'inizio: «(1997) Titolo»
    if m:
        year, name = m.group(1), m.group(2)
    if name.split(" ")[0].count(".") >= 2:  # «Magazine.Dreams.2023.1080p.x265 ENG SUB»
        name = name.replace(".", " ").replace("_", " ")
    if year is None:
        m = re.search(r"[\s.(\[]((?:19|20)\d\d)(?=[\s.)\]]|$)", name)
        if m and m.start() > 0:
            year, name = m.group(1), name[:m.start()]
        else:  # senza anno: si taglia dalla prima sigla tecnica («Hope 1080», «… 2160p SDR ITA»)
            m = re.search(r"[\s\[(](480|576|720|1080|2160)p?\b|[\s\[(](SDR|HDR|WEB-?DL|WEBRip|BluRay|BDRip|DVDRip)\b",
                          name, re.I)
            if m and m.start() > 0:
                name = name[:m.start()]
    name = re.sub(r"\[[^\]]*\]|\([^)]*\b(\d{3,4}p|x26[45]|h26[45]|ita|eng)\b[^)]*\)", " ", name, flags=re.I)
    parts = [p.strip() for p in re.split(r"\s+-\s+", name) if p.strip()]
    is_tag = lambda p: all(TAGS.match(x.strip()) for x in p.split(",") if x.strip())  # «Upscaled, BluRay»
    parts = [p for p in parts if not is_tag(p)] or parts[:1]
    name = TAG_WORDS.sub("", " - ".join(parts))
    name = re.sub(r"\s{2,}", " ", name).strip(" -.")
    if not name:
        name = os.path.splitext(os.path.basename(rel))[0]
    return name, year


def poster_queries(name, year):
    """Ricerche da provare su Wikipedia: il titolo intero e, per «Titolo italiano - Original title», ogni parte."""
    parts = [p.strip() for p in re.split(r"\s+-\s+", name) if p.strip()]
    qs = [name] + ([p for p in reversed(parts)] if len(parts) > 1 else [])
    out = []
    for q in qs:
        s = f"{q} {year} film" if year else f"{q} film"
        if s not in out:
            out.append(s)
    return out


def is_film_page(description, year):
    """La pagina trovata parla di un film di quell'anno? (descrizione Wikipedia, es. «1997 film by …»)."""
    d = (description or "").casefold()
    if "film" not in d or "series" in d:
        return False
    if not year:
        return True
    years = {str(int(year) + k) for k in (-1, 0, 1)}  # uscite in anni diversi a seconda del paese
    return any(y in d for y in years)
