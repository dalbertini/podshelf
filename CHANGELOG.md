# Changelog

## [1.0.0] - 2026-12-05

Première version publique complète.

### Ajouté
- **Bibliothèque** : import RSS (guid, durées iTunes aux deux formats, images), rafraîchissement global en un clic, fiches podcast et épisode, notes personnelles par épisode.
- **Vues** : À la une (dernières écoutes + reprise), En cours, Non lus, recherche plein texte.
- **Lecteur** : barre flottante persistante, reprise exacte de lecture, seek, ±30 s, vitesse 1× à 2×, **navigation sans interruption** (seul le contenu central de la page change, la lecture ne s'arrête jamais).
- **Suivi de lecture** : non lu / en cours / lu, marquage automatique à 95 %, manuel depuis la fiche.
- **Hors ligne** : téléchargement à la demande par épisode, téléchargement automatique par podcast, badges 📁/🌐, suppression du fichier local.
- **Administration** : connexion par mot de passe, import, archivage, suppression.
- **Déploiement** : Dockerfile et docker-compose.yml prêts pour NAS (port 8431, le 5000 étant réservé par le DSM Synology), volumes `/data` (base) et `/audio` (fichiers).
- README complet en français.

### Technique
- Flask + SQLite, aucune autre dépendance applicative.
- Migration automatique de la base (`podcasts.auto_download`).
- Servage des fichiers locaux avec support HTTP Range (seek).
- Nettoyage des noms de fichiers hors ligne avec translittération des accents.
