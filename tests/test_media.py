"""Prove del carosello: python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import media  # noqa: E402


class Titles(unittest.TestCase):
    def test_titles(self):
        cases = {
            "(1997) Jackie Brown - BluRay.mkv": "Jackie Brown (1997)",
            "(1986) Aliens - Scontro Finale - Extended.mkv": "Aliens - Scontro Finale (1986)",
            "(2011) Mission Impossible - Protocollo Fantasma - Hybrid IMAX.mkv":
                "Mission Impossible - Protocollo Fantasma (2011)",
            "(2010) Fair Game - Caccia alla spia - Upscaled, BluRay.mp4": "Fair Game - Caccia alla spia (2010)",
            "(2008) Non Mi Scaricare - DVDRip.avi": "Non Mi Scaricare (2008)",
            "(2012) Lincoln - BluRay (2).mkv": "Lincoln (2012)",
            "Magazine.Dreams/Magazine.Dreams.2023.1080p.MA.WEB-DL.DDP5.1.x265-NeoNoir.mkv": "Magazine Dreams (2023)",
            "After Saga/After (2019) Doppio Audio Ita Eng Più Sub)1080p H264 By Hyoga1983.mkv": "After (2019)",
            "x/First Man (2018) IMAX (1080p BluRay x265 ITA ENG MULTISUB) - [GEGE].mkv": "First Man (2018)",
            "x/[2007] Hannibal Lecter - Le origini del male UNRATED [1080p.x265.10bit.ITA-ENG] (by.phadron).mkv":
                "Hannibal Lecter - Le origini del male (2007)",
            "x/I feel pretty-Come ti divento bella (2018).1080p.H264.italian.english.Ac3-5.1,sub.ita.eng-MIRCrew.mkv":
                "I feel pretty-Come ti divento bella (2018)",
            "x/La recluta - The Rookie (1990).720p.h264.ita.eng.multisub-MIRCrew mux by robbyrs.mkv":
                "La recluta - The Rookie (1990)",
            "Vacanze/IMG_2041.jpg": "IMG_2041",
            "Magazine.Dreams/Magazine.Dreams.2023.1080p.x265 ENG SUB ITA.mkv": "Magazine Dreams (2023)",
            "The.Death.Of.Robin.Hood.2026.1080p.WEB-DL[Ben The Men].mp4": "The Death Of Robin Hood (2026)",
            "The.End.of.Oak.Street.2160p.SDR.ITA-ENG.MULTI.WEBRip.x265.AAC-V3SP4EV3R.mkv": "The End of Oak Street",
            "Hope 1080.mkv": "Hope",
            "(2025) No other choice - Repack.mkv": "No other choice (2025)",
            "Changeling - El Intercambio  (2008) 1080p h264 Ac3 Ita Eng MultiSub-MIRCrew.mkv":
                "Changeling - El Intercambio (2008)",
        }
        for rel, want in cases.items():
            self.assertEqual(media.title(rel), want, rel)


class Posters(unittest.TestCase):
    def test_queries(self):
        self.assertEqual(media.poster_queries("Insonnia D'Amore - Sleepless in Seattle", "1993"),
                         ["Insonnia D'Amore - Sleepless in Seattle 1993 film", "Sleepless in Seattle 1993 film",
                          "Insonnia D'Amore 1993 film"])
        self.assertEqual(media.poster_queries("Argo", None), ["Argo film"])

    def test_is_film(self):
        self.assertTrue(media.is_film_page("1997 film by Quentin Tarantino", "1997"))
        self.assertTrue(media.is_film_page("2012 American film", "2011"))
        self.assertFalse(media.is_film_page("2005 novel", "2005"))
        self.assertFalse(media.is_film_page("1990 film", "2010"))
        self.assertFalse(media.is_film_page("American television series", None))


class Scan(unittest.TestCase):
    def test_scan_skips_extras_and_uses_posters(self):
        with tempfile.TemporaryDirectory() as d:
            def touch(p):
                p = os.path.join(d, p)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").close()
            for p in ["b.mkv", "a.jpg", "notes.txt", "Film (2020)/Film.mkv", "Film (2020)/poster.jpg",
                      "Film (2020)/Extras/Trailer.mkv", "Film (2020)/sample-film.mkv", "Foto/IMG_1.png"]:
                touch(p)
            items = media.scan(d)
            self.assertEqual([i["rel"] for i in items], ["a.jpg", "b.mkv", "Film (2020)/Film.mkv", "Foto/IMG_1.png"])
            film = items[2]
            self.assertEqual(film["kind"], "video")
            self.assertTrue(film["poster"].endswith("poster.jpg"))
            self.assertEqual(items[0]["kind"], "image")


if __name__ == "__main__":
    unittest.main()
