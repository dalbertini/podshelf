# Changelog

## [1.3.0] - 2026-12-05

File d'écoute et navigation entre pistes.

### Ajouté
- **File d'écoute** : bouton ➕ sur chaque épisode (toutes les listes, fiche podcast, fiche épisode), page « File » dans le menu avec compteur en direct, réordonnancement ▲▼, retrait, et **enchaînement automatique** en fin d'épisode.
- **⏮ / ⏭ piste précédente / suivante** dans le lecteur : « suivant » privilégie la file d'écoute, sinon l'épisode suivant du même podcast ; « précédent » revient à l'épisode précédent du podcast.
- **Numéro de version** affiché discrètement en bas du panneau latéral (défini par `PODSHELF_VERSION` dans `app.py`).

## [1.2.0] - 2026-12-05

Minuteur de sommeil, statistiques et pied de page.

### Ajouté
- **Minuteur de sommeil** 🌙 : bouton lune dans le lecteur, choix 20/30/60 min, décompte affiché sur le bouton, pause automatique à l'échéance (😴), un clic annule.
- **Page Statistiques** : temps d'écoute cumulé et du mois, épisodes terminés/en cours, podcasts actifs et archivés, épisodes hors ligne et place disque occupée, top 5 des podcasts les plus écoutés.
- **Pied de panneau latéral** discret : nom de l'auteur, lien GitHub, « Propulsé par Mistral ».
- **Versionnement des fichiers statiques** (`?v=`) : le navigateur recharge automatiquement JS et CSS à chaque mise à jour de l'application.

## [1.1.0] - 2026-12-05

Téléchargement en masse et corrections de la navigation.

### Ajouté
- **Téléchargement hors ligne en masse** : sur la fiche d'un podcast, case à cocher par épisode, « Tout sélectionner », barre flottante « Télécharger N épisode(s) hors ligne ». Téléchargement en tâche de fond (serveur), progression en direct (épisode en cours, X/Y, échecs), rafraîchissement automatique de la liste à la fin. Les épisodes déjà téléchargés ne sont pas re-téléchargés.
- Barre d'état visible même en naviguant ailleurs pendant un téléchargement.

### Corrigé
- **405 Method Not Allowed à la connexion admin** : le formulaire de connexion vise désormais explicitement `/admin/login` ; la navigation sans rechargement met la barre d'adresse à jour avec l'URL réelle après redirections.
- **Barre de téléchargement invisible** : elle apparaît désormais dès la première case cochée.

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
