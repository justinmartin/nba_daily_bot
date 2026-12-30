"""L'objet et l'aperçu du mail, tels qu'ils s'affichent dans la notification."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.send import notif


def player(name, pts, reb=0, ast=0, blk=0, stl=0, score=0):
    return dict(name=name, pts=pts, reb=reb, ast=ast, blk=blk, stl=stl, score=score)


class TestNotif(unittest.TestCase):
    def test_triple_double(self):
        self.assertEqual(notif.subject([player("Luka Doncic", 40, 4, 10, score=30), player("Cooper Flagg", 39, 11, 10, 3, 3, score=40)]),
                         "🏀 Triple-double de Cooper Flagg : 39-11-10")

    def test_stats_marquantes_seulement(self):
        self.assertEqual(notif.subject([player("Luka Doncic", 40, 4, 10)]), "🏀 Luka Doncic : 40 pts, 10 ast")

    def test_sans_joueurs(self):
        self.assertEqual(notif.subject([], 9), "🏀 Les résultats de la nuit : 9 matchs")

    def test_matchs_serres_d_abord(self):
        g = lambda w, a, b, l: dict(winner=w, winner_score=a, loser_score=b, loser=l, margin=a - b)
        self.assertEqual(notif.preview([g("Lakers", 131, 113, "Rockets"), g("Hawks", 112, 111, "Bulls")]), "Hawks 112-111 Bulls · Lakers 131-113 Rockets")


if __name__ == "__main__":
    unittest.main()
