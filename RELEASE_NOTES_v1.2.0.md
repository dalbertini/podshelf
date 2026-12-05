# Podshelf v1.2.0 — minuteur de sommeil et statistiques

## 🌙 Minuteur de sommeil
- Nouveau bouton **lune** dans le lecteur flottant : choisissez **20, 30 ou 60 min**.
- Le bouton affiche le décompte (« 🌙 27 ») ; à l'échéance la lecture se coupe (😴).
- Un clic sur la lune pendant le décompte **annule** le minuteur.

## 📊 Page Statistiques
- Nouvelle entrée **Statistiques** dans le menu latéral.
- Temps d'écoute **cumulé** et **ce mois-ci**, épisodes terminés et en cours, podcasts actifs/archivés.
- Épisodes hors ligne **et place disque utilisée**.
- **Top écoute 🏆** : les 5 podcasts les plus écoutés, avec barres et heures.

## 👤 Pied de panneau discret
- Nom de l'auteur, lien vers le dépôt GitHub, et « Propulsé par Mistral », en bas du menu latéral.

## 🛠️ Sous le capot
- **Fichiers statiques versionnés** (`?v=`) : le navigateur recharge automatiquement le JS et le CSS à chaque mise à jour — fini les bugs « le bouton ne marche pas » après une mise à jour.

## 📦 Installation
Identique aux versions précédentes : `pip install -r requirements.txt && python app.py`, ou `docker compose up -d --build` (port 8431).

## 📜 Licence
MIT.
