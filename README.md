# Podcast Library

Lecteur web pour podcastothèque personnelle : Flask + SQLite, sans autre dépendance que Flask.

## Fonctionnalités

- **Import RSS** : collez l'URL d'un flux, les fiches podcast et épisodes sont créées automatiquement. Rafraîchissement global en un clic.
- **Lecteur persistant** en bas d'écran : reprise exacte de la lecture, seek, -30 s / +30 s, vitesse 1× à 2×.
- **Suivi de lecture** : non lu (point vide), en cours (anneau orange), lu (point plein). Marquage automatique à 95 % de l'épisode, ou manuel depuis la fiche.
- **Fiches** : page podcast avec progression globale, page épisode avec notes personnelles.
- **Vues** : À la une (reprendre + derniers épisodes), En cours, Non lus, recherche plein texte.
- **Admin** : connexion par mot de passe, import, archivage, suppression.
- **Fichiers locaux / NAS** : réglez `PODCAST_AUDIO_ROOT` et le champ `episodes.local_path`, l'audio est servi avec support du seek (requêtes HTTP Range). Un badge 📁 / 🌐 indique la source de chaque épisode.
- **Écoute hors ligne** : bouton « Télécharger pour hors ligne » sur chaque fiche épisode, ou téléchargement automatique des nouveaux épisodes podcast par podcast (colonne « Auto ⬇ » dans l'admin). Les fichiers sont stockés dans `PODCAST_AUDIO_ROOT/downloads/`.

## Installation

```bash
pip install -r requirements.txt
python app.py          # → http://127.0.0.1:5000
```

Premier mot de passe admin : `changeme` — changez-le via la variable d'environnement :

```bash
ADMIN_PASSWORD='votre-mot-de-passe' python app.py
```

## Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `ADMIN_PASSWORD` | `changeme` | mot de passe admin |
| `PODCAST_DB` | `data/library.db` | emplacement de la base |
| `PODCAST_AUDIO_ROOT` | (vide) | racine des fichiers audio locaux (NAS) |
| `SECRET_KEY` | aléatoire | secret de session (à fixer en production) |

## Déploiement

Fonctionne tel quel sur un PC, un NAS (Docker/Python) ou un petit VPS.
En production, préférez `waitress-serve --port=8000 app:app` ou gunicorn derrière un reverse proxy.
La base SQLite et le dossier `static/` sont les seuls états : sauvegardez-les.

## Docker (recommandé pour un NAS)

```bash
docker compose up -d --build
```

Publié sur le port **8431** du NAS (le port 5000 est réservé par le DSM Synology). Interface : `http://IP-du-NAS:8431`.

Le `docker-compose.yml` monte deux volumes :
- `./data` → base SQLite (persiste entre les mises à jour)
- `/volume1/media/podcasts` → tes fichiers audio (adapte le chemin : dossier du NAS en local, ou point de montage SMB)

À adapter avant le premier lancement : `ADMIN_PASSWORD` et `SECRET_KEY` dans `docker-compose.yml`.

Sur Windows en attendant le NAS : `- /z:/podcasts:/audio` (lecteur `Z:` mappé en SMB) ou directement un dossier local.
