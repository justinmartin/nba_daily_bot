# 🏀 NBA Daily Bot

Le récap NBA de la nuit, en français, dans ta boîte mail après le dernier match, dès que les récits sont parus.

## Ce qu'il y a dans le mail

- **La nuit en bref** : un récit rédigé par Claude, en français, façon Trashtalk : le tournant des matchs marquants, les facteurs X que la feuille de stats ne montre pas, puis l'actu NBA hors matchs. Claude ne s'appuie que sur les articles et les box scores fournis (aucun joueur ni chiffre inventé).
- **Le tableau des scores** en haut du mail : chaque score renvoie à la carte du match.
- **La perf de la nuit** : la ligne de stats la plus complète, sur une carte aux couleurs de son équipe (voir « Classement des joueurs »).
- **Une carte par match** :
  - aux couleurs du vainqueur, avec les logos en filigrane, dans l'ordre extérieur / domicile ;
  - le bouton **Résumé Trashtalk** si l'article est paru, sinon **Résumé ESPN** ;
  - la **vidéo** officielle de la NBA sur YouTube (résumé complet, sinon un extrait), avec sa miniature ;
  - les deux meilleurs joueurs du vainqueur et le meilleur du perdant.
- **Le Top 5 de la nuit** et le lien vers le **Top 10 officiel** sur YouTube.
- **Ce soir** : le programme de la nuit suivante avec les diffuseurs français.
- **Les actus** : 6 liens. Trashtalk et le flux NBA de The Athletic parus dans la nuit, complétés au besoin par ESPN (papiers, puis résumés de matchs) et les derniers articles de The Athletic, qui peuvent dater de la veille.

Si l'IA ne répond pas, le mail part quand même, avec un court résumé de repli.

### Le rendu

- Design sombre « courtside », pensé pour le téléphone (452 px de large), en tableaux et styles en ligne pour les messageries.
- La perf de la nuit et le haut de chaque carte de match sont **dessinés en image** (`src/send/perf_card.py`, Pillow, polices Oswald et Inter dans `assets/fonts`). Ils sont joints au mail (images `cid:`), donc s'affichent pareil partout. Si une image ne peut pas être dessinée, le mail reprend la version HTML.
- **Outlook en mode sombre** repeint les fonds HTML en gris, quoi que contienne le mail ; seules les images y échappent. Pour voir le vrai fond, il faut afficher le message en clair dans Outlook (icône soleil du message, ou réglage d'apparence « fond sombre pour les messages » désactivé).

## Comment ça tourne

Tout passe par GitHub Actions (`.github/workflows/nba-daily.yml`) :

- **C'est la fin du dernier match qui déclenche le récap**, pas l'horloge (`scripts/wait_games.py`). Le workflow surveille le tableau d'ESPN toutes les 3 minutes. Quand tous les matchs sont terminés, il attend **30 minutes**, le temps que les récits sortent (médiane 19 min, 87 % parus à 30 min, mesuré sur 108 matchs), puis le **résumé de la nuit de Trashtalk**, et il envoie dès qu'il paraît. Il paraît la plupart des matins, vers 7 h 52 (médiane de 47 résumés) ; sans lui à **8 h 45**, le mail part quand même. Prolongations et matchs retardés décalent l'envoi, les matchs reportés sont ignorés.
- Garde-fous : jamais avant **6 h 30**, 7 h 40 s'il n'y a pas de match ou si ESPN ne répond pas, 10 h 30 au plus tard si un match ne se termine pas.
- Les tâches planifiées de GitHub partent avec **des heures de retard le matin** (4 à 6 h constatées), mais à peu près à l'heure le soir. Le workflow se déclenche donc toutes les heures en soirée (`23 19-23`, UTC), surveille sur place, puis **se relance lui-même** avant la limite de 6 h de GitHub : un « relais » lancé par l'API démarre tout de suite, contrairement à une tâche planifiée.
- Les déclenchements du matin (`23 0-6`) servent de filet de sécurité : si rien n'est parti, le premier qui démarre prend la suite.
- Un seul run à la fois (`concurrency`). Une marque « déjà envoyé » (`actions/cache`, une clé par jour) arrête les doublons en quelques secondes.
- L'heure de Paris est calculée à chaque run, ce qui gère tout seul le passage à l'heure d'été ou d'hiver.
- Un lancement à la main (Actions → NBA Daily Newsletter → Run workflow, case « relais » décochée) envoie le mail **tout de suite**.
- **La notification sur le téléphone** (`src/send/notif.py`) : « NBA Daily » en expéditeur, la perf de la nuit en objet (après un 🏀), les scores en aperçu, les matchs les plus serrés d'abord.
- Tests : `python -m unittest discover tests`.
- En cas d'échec, un mail d'alerte part aux destinataires (`.github/scripts/notify_failure.py`).
- Un job `keepalive` empêche GitHub de désactiver le workflow après 60 jours sans commit.

## Classement des joueurs

La perf de la nuit, le Top 5 et les joueurs de chaque carte sont triés au **Game Score** de John Hollinger (`src/fetch/players.py`), qui résume toute la ligne de stats en un chiffre : points, passes, rebonds, interceptions et contres comptent, tirs ratés, lancers ratés, balles perdues et fautes pénalisent. Un 42-7-13 à 14/24 passe donc devant un 43-3-8 à 14/35.

## Rédaction du résumé

Claude reçoit, pour chaque match, les box scores (dont le +/-), les absents et le récit d'ESPN, plus les articles parus pendant la nuit, à partir de 22 h UTC (`src/fetch/articles.py`) : Trashtalk (articles entiers), Basket USA, Yahoo Sports, Hoops Rumors, RealGM, CBS Sports et The Athletic (titre et résumé du flux public seulement, le site est payant).

Ordre d'essai (`src/model/hf_client.py`) :

1. **Claude, via l'abonnement** : Claude Code en ligne de commande (`claude -p`), avec le modèle `CLAUDE_MODEL` (par défaut `claude-sonnet-5-5`). L'accès passe par le secret `CLAUDE_CODE_OAUTH_TOKEN`, un jeton créé avec `claude setup-token`, **valable 1 an** (créé le 21/10/2026, à renouveler avant le 21/10/2027).
2. **Hugging Face** en secours (`MODEL_ID` puis `MODEL_FALLBACKS`). Il ne sert que si le compte a des crédits.
3. Sinon, le **résumé de repli** en français.

## Sources

| Données | Source |
|---|---|
| Scores, bilans, joueurs | API publique d'ESPN (`site.api.espn.com`) |
| Programme et diffuseurs FR | nba.com/games |
| Top 10 et vidéos des matchs | chaîne YouTube officielle de la NBA (page « Vidéos » et flux RSS) |
| Logos et couleurs des équipes | API d'ESPN |
| Résumés des matchs | Trashtalk (RSS), sinon page « recap » d'ESPN |
| Liens d'actus du mail | Trashtalk (RSS), The Athletic (flux NBA), ESPN (API publique) |
| Matière du récap | Récits et box scores ESPN, Trashtalk, Basket USA, Yahoo Sports, Hoops Rumors, RealGM, CBS Sports, The Athletic |

## Secrets GitHub

| Secret | Rôle |
|---|---|
| `MAIL_SMTP_HOST`, `MAIL_SMTP_PORT`, `MAIL_SMTP_USER`, `MAIL_SMTP_PASSWORD` | Envoi Gmail (mot de passe d'application, pas le mot de passe du compte) |
| `NEWS_RECIPIENT` | Destinataires, séparés par des virgules |
| `CLAUDE_CODE_OAUTH_TOKEN` | Jeton `claude setup-token` (abonnement Claude) |
| `HF_API_TOKEN`, `USE_HF_INF_API` | Secours Hugging Face (facultatif) |
| `MAX_TOKENS`, `TIMEZONE`, `BOT_RUN_TIME`, `CACHE_PATH`, `BALLDONTLIE_API_KEY` | Réglages facultatifs |

## En local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # puis remplir
python run.py test              # génère le mail dans out/ sans l'envoyer
python run.py once              # génère et envoie
python scripts/test_email.py    # vérifie seulement l'envoi SMTP
```

Pour la rédaction par Claude en local, il faut Claude Code installé et connecté (`claude` dans le terminal).

## Organisation du code

```
src/
├── fetch/      scores.py, players.py (ESPN) · schedule.py (programme + diffuseurs) · news.py · youtube.py
│               extras.py : logos, résumés Trashtalk / ESPN, vidéos des matchs · articles.py : matière du récap
├── model/      hf_client.py : Claude Code, puis Hugging Face
├── send/       render.py (mail HTML) · perf_card.py (images) · mailer.py (SMTP, images jointes)
├── config.py   variables d'environnement
└── main.py     orchestration et prompt
assets/fonts/   Oswald et Inter (licence OFL)
run.py          point d'entrée (test | once | schedule)
scripts/        test_email.py
```
