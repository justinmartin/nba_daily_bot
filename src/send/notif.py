"""
Ce que montre la notification du mail sur le téléphone, avant même de l'ouvrir : l'objet (la perf de la nuit)
et l'aperçu (les scores, les matchs les plus serrés d'abord).
"""
from src.fetch.players import rank


def subject(performers, games_count=0):
    """« 🏀 Triple-double de Cooper Flagg : 39-11-10 », « 🏀 Luka Doncic : 40 pts, 10 ast »"""
    if not performers:
        return f"🏀 Les résultats de la nuit : {games_count} match{'s' if games_count > 1 else ''}"
    p = max(performers, key=rank)
    stats = {k: int(p.get(k) or 0) for k in ("pts", "reb", "ast", "blk", "stl")}
    tens = [k for k, v in stats.items() if v >= 10]
    if len(tens) >= 3:
        kind = {3: "Triple-double", 4: "Quadruple-double"}.get(len(tens), "Quintuple-double")
        return f"🏀 {kind} de {p['name']} : {'-'.join(str(stats[k]) for k in tens)}"
    parts = [f"{stats['pts']} pts"]
    for key, label, floor in (("reb", "reb", 8), ("ast", "ast", 7), ("blk", "ctr", 4), ("stl", "int", 4)):
        if stats[key] >= floor:
            parts.append(f"{stats[key]} {label}")
    return f"🏀 {p['name']} : {', '.join(parts[:3])}"


def preview(games):
    """« Hawks 112-111 Bulls · Pacers 120-118 Clippers · … », le vainqueur en premier."""
    close = sorted(games, key=lambda g: g["margin"])
    return " · ".join(f"{g['winner']} {g['winner_score']}-{g['loser_score']} {g['loser']}" for g in close)
