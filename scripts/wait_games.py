#!/usr/bin/env python3
"""
Le déclencheur du récap : attend la fin du dernier match de la nuit, puis 30 minutes, le temps que les récits
et les vidéos sortent. Prolongations, match retardé ou reporté : c'est le tableau d'ESPN qui décide, pas l'horloge.

Écrit dans $GITHUB_OUTPUT :
  go=true     le récap peut partir
  relay=true  le run GitHub approche de sa limite de 6 h : il faut se relancer et continuer à attendre
  today       le jour d'envoi à Paris (clé de « déjà envoyé »)

Bibliothèque standard seulement : tourne avant l'installation des dépendances.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
API = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"

# 30 min : 87 % des récits ESPN sont alors parus (108 matchs du 16 au 29/12/2026, médiane 19 min)
AFTER_BUZZER = timedelta(minutes=30)
EARLIEST = (6, 30)     # jamais de mail avant 6 h 30, même si la nuit finit tôt
DEFAULT = (7, 40)      # pas de match (mail du programme) ou ESPN muet
LATEST = (10, 30)      # garde-fou : on n'attend pas un match au-delà
FIRST_CHECK = timedelta(hours=2)    # un match dure 2 h 30 environ : inutile de regarder avant
POLL = 180             # secondes entre deux coups d'œil
MAX_RUN = timedelta(hours=5, minutes=35)  # le job s'arrête à 5 h 55
TOO_EARLY = timedelta(hours=12)


def fetch(path):
    with urllib.request.urlopen(API + path, timeout=20) as response:
        return json.load(response)


def parse(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_games(day):
    """Les matchs de la nuit qui précède `day` : ESPN les range à la date américaine de la veille."""
    games = []
    for e in fetch(f"scoreboard?dates={day - timedelta(days=1):%Y%m%d}").get("events", []):
        status = e["status"]
        games.append({
            "id": e["id"], "name": e.get("shortName", ""), "start": parse(e["date"]),
            "over": status["type"]["state"] == "post",   # terminé, reporté ou annulé
            "played": bool(status["type"].get("completed")),
            "detail": status["type"].get("shortDetail", ""),
        })
    return games


def buzzer(game):
    """L'heure de la dernière action du match, ou None."""
    try:
        times = [p["wallclock"] for p in fetch(f"summary?event={game['id']}").get("plays", []) if p.get("wallclock")]
        return parse(max(times)) if times else None
    except Exception as e:
        print(f"⚠️ Heure de fin illisible pour {game['name']} : {e}")
        return None


def at(day, clock):
    return datetime(day.year, day.month, day.day, *clock, tzinfo=PARIS)


def hm(moment):
    return moment.astimezone(PARIS).strftime("%-H h %M")


class Gate:
    """`now` et `sleep` sont remplaçables pour les tests."""

    def __init__(self, sent_today, now=lambda: datetime.now(timezone.utc), sleep=time.sleep):
        self.now, self.sleep = now, sleep
        self.started = now()
        self.day = self.started.astimezone(PARIS).date()
        if sent_today:
            self.day += timedelta(days=1)
        self.summary = ""

    def wait_until(self, moment):
        """Attend `moment` ; False si le run doit passer le relais avant."""
        limit = self.started + MAX_RUN
        delay = (min(moment, limit) - self.now()).total_seconds()
        if delay > 0:
            self.sleep(delay)
        return moment <= limit

    def run(self):
        """« go », « relay » ou « stop »."""
        earliest, latest = at(self.day, EARLIEST), at(self.day, LATEST)
        if earliest - self.now() > TOO_EARLY:
            print("Envoi dans plus de 12 h : les déclenchements du soir s'en chargeront.")
            return "stop"
        ends, last_seen = {}, None
        while True:
            try:
                games = read_games(self.day)
            except Exception as e:
                print(f"⚠️ ESPN ne répond pas : {e}")
                games = None

            if games is None:
                # Sans nouvelles d'ESPN : on réessaie, et à 7 h 40 on envoie quand même
                if self.now() >= at(self.day, DEFAULT):
                    self.summary = "ESPN ne répond pas : envoi à l'heure par défaut."
                    return "go"
                target = min(self.now() + timedelta(seconds=POLL), at(self.day, DEFAULT))
            elif not games:
                self.summary = "Pas de match cette nuit : envoi à l'heure par défaut."
                return "go" if self.wait_until(at(self.day, DEFAULT)) else "relay"
            elif all(g["over"] for g in games):
                for g in games:
                    if g["played"] and g["id"] not in ends:
                        ends[g["id"]] = (buzzer(g) or self.now(), g)
                if not ends:
                    self.summary = "Tous les matchs sont reportés : envoi à l'heure par défaut."
                    return "go" if self.wait_until(at(self.day, DEFAULT)) else "relay"
                end, last = max(ends.values(), key=lambda x: x[0])
                go_at = max(end + AFTER_BUZZER, earliest)
                extra = " après prolongation" if "OT" in last["detail"] else ""
                self.summary = (f"🏁 Dernier match : {last['name']}, terminé à {hm(end)}{extra}. "
                                f"{len(ends)} match(s) joué(s). Récap lancé à {hm(max(go_at, self.now()))}.")
                print(self.summary, flush=True)
                return "go" if self.wait_until(go_at) else "relay"
            else:
                left = [g for g in games if not g["over"]]
                if self.now() >= latest:
                    self.summary = f"⚠️ {len(left)} match(s) toujours pas terminé(s) à {hm(latest)} : envoi quand même."
                    return "go"
                seen = ", ".join(f"{g['name']} ({g['detail']})" for g in left)
                if seen != last_seen:
                    print(f"[{hm(self.now())}] {len(left)} match(s) à finir : {seen}", flush=True)
                    last_seen = seen
                target = max(self.now() + timedelta(seconds=POLL), max(g["start"] for g in left) + FIRST_CHECK)
                target = min(target, max(latest, self.now()))
            if not self.wait_until(target):
                return "relay"


def main():
    gate = Gate(os.getenv("SENT_TODAY") == "true")
    # Lancement à la main : tout de suite
    result = "go" if os.getenv("MANUAL") == "true" else gate.run()
    if os.getenv("MANUAL") == "true":
        gate.day = gate.started.astimezone(PARIS).date()
    print(f"→ {result} pour le {gate.day}")
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"go={str(result == 'go').lower()}\nrelay={str(result == 'relay').lower()}\ntoday={gate.day}\n")
    if gate.summary and os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(gate.summary + "\n")


if __name__ == "__main__":
    main()
