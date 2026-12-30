"""python -m unittest discover tests — le déclencheur, avec une fausse horloge et un faux tableau ESPN."""
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import wait_games as w


def paris(day, h, m=0):
    return datetime(2026, 12, day, h, m, tzinfo=w.PARIS)


class Night:
    """games : [(nom, début, fin ou None si jamais fini, détail final)]"""

    def __init__(self, start, games, sent=False, down=False, postponed=(), recap=None):
        self.clock, self.games, self.down, self.postponed = start, games, down, postponed
        w.read_games, w.buzzer = self.read, self.buzzer
        # recap : l'heure de parution du résumé Trashtalk ; par défaut, il est déjà là
        w.trashtalk_recap = lambda day: "Résumé" if recap is None or self.clock >= recap else None
        self.gate = w.Gate(sent, now=lambda: self.clock, sleep=self.sleep)

    def sleep(self, seconds):
        self.clock += timedelta(seconds=seconds)

    def read(self, day):
        if self.down:
            raise OSError("muet")
        out = []
        for name, start, end, detail in self.games:
            off = name in self.postponed
            over = off or (end is not None and self.clock >= end)
            out.append({"id": name, "name": name, "start": start, "over": over, "played": over and not off, "detail": detail if over else "Q4"})
        return out

    def buzzer(self, game):
        return next(end for name, _, end, _ in self.games if name == game["id"])


class TestGate(unittest.TestCase):
    def test_trente_minutes_apres_le_dernier_match(self):
        n = Night(paris(30, 3), [("A", paris(30, 1), paris(30, 3, 30), "Final"), ("B", paris(30, 4, 30), paris(30, 7, 10), "Final")])
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 7, 40))

    def test_attend_le_resume_trashtalk(self):
        n = Night(paris(30, 3), [("B", paris(30, 4, 30), paris(30, 7, 10), "Final")], recap=paris(30, 7, 54))
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 7, 55))
        self.assertIn("trouvé", n.gate.summary)

    def test_relais_pendant_l_attente_de_trashtalk(self):
        n = Night(paris(30, 3), [("B", paris(30, 4, 30), paris(30, 7, 10), "Final")], recap=paris(30, 8, 40))
        self.assertEqual(n.gate.run(), "relay")
        n.gate = w.Gate(False, now=lambda: n.clock, sleep=n.sleep)
        self.assertEqual(n.gate.run(), "go")
        self.assertLess(n.clock, paris(30, 8, 45))

    def test_sans_resume_trashtalk_part_a_8h45(self):
        n = Night(paris(30, 4), [("B", paris(30, 4, 30), paris(30, 7, 10), "Final")], recap=paris(30, 9, 30))
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 8, 45))

    def test_match_tres_tardif_n_attend_plus(self):
        n = Night(paris(30, 5), [("B", paris(30, 5), paris(30, 8, 40), "Final/3OT")], recap=paris(30, 11))
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 9, 10))

    def test_titres_trashtalk(self):
        item = "<item><title><![CDATA[%s]]></title><pubDate>Tue, 29 Dec 2026 07:54:36 GMT</pubDate></item>"
        day = paris(29, 8).date()
        for title in ("Résumé de la nuit NBA : Rudy Gobert", "Résumé NBA de la nuit : Boston", "Résumé de la nuit en NBA : Orlando", "Résumé NBA : Trey Murphy III"):
            self.assertEqual(w.find_recap(item % title, day), title)
        for title in ("Programme NBA : ce soir", "La nuit des Français en NBA", "Résumé de la nuit WNBA"):
            self.assertIsNone(w.find_recap(item % title, day))
        self.assertIsNone(w.find_recap(item % "Résumé NBA de la nuit", paris(30, 8).date()))

    def test_double_prolongation(self):
        n = Night(paris(30, 4), [("A", paris(30, 5), paris(30, 8, 5), "Final/2OT")])
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 8, 35))
        self.assertIn("prolongation", n.gate.summary)

    def test_nuit_courte_pas_avant_6h30(self):
        n = Night(paris(30, 3), [("A", paris(30, 2), paris(30, 4, 31), "Final")])
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 6, 30))

    def test_relais_avant_la_limite_github(self):
        n = Night(paris(29, 22), [("A", paris(30, 4, 30), paris(30, 7), "Final")], sent=True)
        self.assertEqual(n.gate.run(), "relay")
        self.assertEqual(n.clock, paris(29, 22) + w.MAX_RUN)
        self.assertEqual(str(n.gate.day), "2026-12-30")

    def test_match_reporte_ignore(self):
        n = Night(paris(30, 3), [("A", paris(30, 2), paris(30, 6, 20), "Final"), ("B", paris(30, 4), None, "Postponed")], postponed=("B",))
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 6, 50))

    def test_match_sans_fin(self):
        n = Night(paris(30, 6), [("A", paris(30, 4), None, "")])
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 10, 30))

    def test_pas_de_match(self):
        n = Night(paris(30, 5), [])
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 7, 40))

    def test_espn_muet(self):
        n = Night(paris(30, 5), [], down=True)
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 7, 40))

    def test_en_retard_part_tout_de_suite(self):
        n = Night(paris(30, 11), [("A", paris(30, 4), paris(30, 6, 40), "Final")])
        self.assertEqual(n.gate.run(), "go")
        self.assertEqual(n.clock, paris(30, 11))

    def test_deja_envoye_le_matin(self):
        n = Night(paris(30, 9), [], sent=True)
        self.assertEqual(n.gate.run(), "stop")
        self.assertEqual(n.clock, paris(30, 9))


if __name__ == "__main__":
    unittest.main()
