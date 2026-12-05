# 🎧 Podshelf

**Votre podcastothèque, élégante et auto-hébergée.**

Podshelf est un lecteur web pour votre bibliothèque de podcasts : import RSS, suivi de lecture, notes personnelles et écoute hors ligne, dans une interface fine et moderne. Léger par conception : **Flask + SQLite**, sans dépendance lourde, déployable en trois minutes sur un PC ou un NAS Docker.

![Licence](https://img.shields.io/badge/licence-MIT-orange)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dépendances](https://img.shields.io/badge/d%C3%A9pendances-Flask%20seulement-green)

---

## ✨ Fonctionnalités

### 📖 Bibliothèque
- **Import RSS** : collez l'URL d'un flux, les fiches podcast et épisodes sont créées automatiquement. Rafraîchissement de tous les flux en un clic.
- **Fiches complètes** : page podcast (progression globale, épisodes filtrables) et page épisode (description, **notes personnelles**).
- **Vues dédiées** : À la une (reprendre + derniers épisodes), En cours, Non lus, et **recherche plein texte** (titres, podcasts, notes).
- **Statuts de lecture** : 🟠 point vide = non lu, anneau orange = en cours, point plein = lu. Marquage automatique à 95 % de l'épisode, ou manuel.

### ▶️ Lecteur
- **Barre flottante persistante** : visible en permanence au-dessus du contenu, fond translucide avec flou, elle ne quitte jamais l'écran.
- **Navigation sans interruption** : cliquez partout dans le site, la lecture continue. Seul le contenu central change.
- **Reprise exacte** : la position est sauvegardée automatiquement ; un épisode interrompu reprend là où vous l'aviez laissé, sur n'importe quel épisode, à 10 secondes près.
- **Contrôles confort** : seek, -30 s / +30 s, vitesse 1× à 2×, épisode **⏮ précédent / ⏭ suivant**.
- **Minuteur de sommeil** 🌙 : 20, 30 ou 60 minutes, décompte visible sur le bouton, pause automatique à l'échéance, un clic pour annuler.

### 🎟️ File d'écoute

- **Mise de côté** : bouton ➕ sur chaque épisode, partout dans l'interface.
- **File ordonnée** : page dédiée dans le menu avec compteur en direct, réordonnancement et retrait libres.
- **Enchaînement automatique** : un épisode terminé quitte la file et le suivant démarre tout seul. Le bouton ⏭ privilégie la file avant de passer à l'épisode suivant du podcast.

### 📊 Statistiques

- Temps d'écoute cumulé et du mois, épisodes terminés ou en cours, podcasts actifs et archivés.
- **Top écoute** : vos 5 podcasts les plus écoutés, avec heures et progression.
- Hors ligne : nombre d'épisodes stockés et place disque utilisée.

### ⬇️ Hors ligne & fichiers locaux
- **Téléchargement à la demande** : bouton « Télécharger pour hors ligne » sur chaque fiche épisode.
- **Téléchargement en masse** : sur la fiche d'un podcast, cochez les épisodes (« Tout sélectionner » disponible) et lancez tout en une fois, avec progression en direct.
- **Téléchargement automatique** : par podcast, chaque nouvel épisode importé est stocké localement.
- **Distinction visuelle** : badge 📁 (fichier local) ou 🌐 (flux distant) sur chaque épisode.
- **NAS** : les fichiers audio résident dans un dossier de votre choix (chemin local, UNC `\\NAS\...` ou lecteur SMB mappé), servis avec support HTTP Range pour le seek.

### 🛠️ Administration
- Connexion par mot de passe, import/refresh, archivage et suppression des podcasts.

## 🖼️ Aperçu

![Podshelf, fiche podcast en thème sombre](docs/screenshots/home.png)

*Podshelf suit automatiquement le thème du système : ici, la fiche d'un podcast avec la liste de ses épisodes, durées et statuts de lecture.*

![Le lecteur flottant de Podshelf](docs/screenshots/player.png)

*Le lecteur flottant : barre persistante au-dessus du contenu, navigation sans interruption, reprise exacte, ±30 s et vitesse réglable.*

## 🚀 Démarrage rapide

```bash
pip install -r requirements.txt
python app.py          # → http://127.0.0.1:5000
```

Premier mot de passe admin : `changeme` — changez-le :

```bash
ADMIN_PASSWORD='votre-mot-de-passe' python app.py
```

## ⚙️ Configuration

Tout se règle par variables d'environnement, aucune ligne du code à modifier :

| Variable | Défaut | Rôle |
|---|---|---|
| `ADMIN_PASSWORD` | `changeme` | mot de passe admin |
| `PODCAST_DB` | `data/library.db` | emplacement de la base SQLite |
| `PODCAST_AUDIO_ROOT` | *(vide)* | racine des fichiers audio locaux (NAS, lecteur SMB…) |
| `SECRET_KEY` | aléatoire | secret de session (à fixer en production) |

Exemple sur Windows avec un NAS :

```powershell
$env:PODCAST_AUDIO_ROOT = "\\MONNAS\media\podcasts"
python app.py
```

## 🐳 Docker (recommandé pour un NAS)

```bash
git clone https://github.com/dalbertini/podshelf.git
cd podshelf
# éditez docker-compose.yml : ADMIN_PASSWORD, SECRET_KEY, chemin du dossier podcasts
docker compose up -d --build
```

Publié sur le port **8431** du NAS (le port 5000 est réservé par le DSM Synology).
Interface : `http://IP-du-NAS:8431`.

Volumes :
- `./data` → base SQLite (persiste entre les mises à jour du conteneur)
- `/volume1/media/podcasts` → vos fichiers audio (adaptez : dossier local du NAS ou point de montage SMB)

## 🗺️ Feuille de route

- [x] Import RSS et fiches podcast/épisode
- [x] Lecteur persistant avec reprise et vitesses
- [x] Statuts de lecture et notes personnelles
- [x] Téléchargement hors ligne (manuel et automatique)
- [x] Déploiement Docker pour NAS
- [x] Téléchargement en masse depuis la liste des épisodes
- [x] Minuteur de sommeil
- [x] Statistiques d'écoute
- [x] File d'écoute avec enchaînement automatique et pistes ⏮/⏭
- [ ] **PWA** : installer Podshelf comme application mobile sans passer par un store
- [ ] Scanner de dossier : associer une bibliothèque MP3 existante aux épisodes
- [ ] Import OPML en masse (avec écran de sélection)
- [ ] Synchronisation multi-appareils des positions de lecture

## 🤝 Contribuer

Issues et pull requests bienvenues sur [github.com/dalbertini/podshelf](https://github.com/dalbertini/podshelf).

## 📜 Licence

MIT — voir [LICENSE](LICENSE). Copyright (c) 2026 David Albertini.
