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

    def __init__(self, start, games, sent=False, down=False, postponed=()):
        self.clock, self.games, self.down, self.postponed = start, games, down, postponed
        w.read_games, w.buzzer = self.read, self.buzzer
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
