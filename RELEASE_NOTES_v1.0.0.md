# Podshelf v1.0.0 — première version publique

🎧 **Podshelf** : votre podcastothèque, élégante et auto-hébergée. Flask + SQLite, déployable en trois minutes sur un PC ou un NAS Docker.

## 📖 Bibliothèque
- **Import RSS** : collez l'URL d'un flux, les fiches podcast et épisodes sont créées automatiquement. Rafraîchissement de tous les flux en un clic.
- **Fiches complètes** : page podcast avec progression globale, page épisode avec description et notes personnelles.
- **Vues dédiées** : À la une, En cours, Non lus, recherche plein texte.
- **Statuts** : 🟠 non lu, anneau orange en cours, point plein lu. Marquage automatique à 95 % ou manuel.

## ▶️ Lecteur
- Barre flottante persistante, fond translucide avec flou, toujours au premier plan.
- **Navigation sans interruption** : parcourez tout le site pendant l'écoute, la lecture ne s'arrête jamais.
- Reprise exacte, seek, ±30 s, vitesse 1× à 2×.

## ⬇️ Hors ligne
- Téléchargement à la demande par épisode, ou automatique pour chaque nouveau épisode d'un podcast choisi.
- Badges 📁 fichier local / 🌐 flux distant.
- Support NAS : chemin local, UNC `\\NAS\...` ou lecteur SMB, avec seek complet (HTTP Range).

## 🐳 Docker / NAS
- `docker compose up -d --build`
- Port **8431** par défaut (5000 réservé par le DSM Synology) → `http://IP-du-NAS:8431`
- Volumes : `./data` (base SQLite) et votre dossier podcasts.

## 🚀 Installation sans Docker
```
pip install -r requirements.txt
python app.py
```

## 📜 Licence
MIT.
