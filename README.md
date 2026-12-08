# Veille emploi

Chaque matin, récupère les nouvelles offres (France Travail, Adzuna, pages carrières),
les filtre, les note et les affiche sur une page web.

## Lancer en local

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python main.py                     # toutes les sources
.\.venv\Scripts\python main.py --sources adzuna    # une seule source
.\.venv\Scripts\python -m pytest -q                # tests
```

La page est générée dans `site/index.html` (ouvrir le fichier dans le navigateur).

Les clés sont lues dans `.env` (copier `.env.example` en `.env` et le remplir).
Ce fichier n'est **jamais** committé (`.gitignore`).

## Modifier les recherches

Tout est dans `config.yaml` :

- `cibles` : intitulés recherchés, contexte (cible A), zones ;
- `lieux` : villes de référence et rayons ;
- `exclusions` : mots qui éliminent une offre (stage, alternance…) ;
- `sources.france_travail.recherches` / `sources.adzuna.recherches` : requêtes envoyées aux API.
  Adzuna est limité à `max_appels` (25) par exécution.

## Pages carrières

Section `sources.carrieres.entreprises` de `config.yaml`. Pour chaque entreprise : sa plateforme
(`greenhouse`, `lever`, `teamtailor`, `jazzhr`, `recruiterbox`) et son identifiant, visible dans l'URL de
ses offres (ex. `jobs.lever.co/winamax` → `winamax`). Sans flux public : `plateforme: aucune` + une
`raison` ; l'entreprise est alors listée en bas de la page, à consulter à la main.
Aucune page HTML n'est jamais récupérée, et Welcome to the Jungle est exclu.

À l'étranger, seules les offres en télétravail total sont gardées ; celles réservées à un pays
(« Remote - Malta », « US only »…) sont écartées ; si le pays n'est pas clair, l'offre est gardée
avec l'étiquette « remote, pays à vérifier » (réglages : `sources.carrieres.remote`).

## Doublons, mémoire et note

- **Doublons** : une même offre vue sur plusieurs sources n'apparaît qu'une fois, avec un lien par source
  (même entreprise + intitulé proche + lieu à moins de 15 km). Réglages : section `doublons`.
- **Mémoire** : `data/seen.json` garde pour chaque offre vue son id, son intitulé, son entreprise, sa date de
  publication et sa date de première vue (rien d'autre). Purge automatique après 30 jours (`memoire`).
  Elle n'est enregistrée que par GitHub Actions ; en local, ajouter `--memoriser` pour l'écrire.
- **Note /100** : base 40, bonus et malus réglables dans la section `notation` de `config.yaml`.
  Sur la page, survoler la note affiche son détail.

## Automatisation (GitHub Actions + Pages)

- `.github/workflows/quotidien.yml` tourne chaque jour à **7 h, heure de Paris**. Deux crons UTC sont
  programmés (5 h et 6 h) et seul celui qui tombe à 7 h locale s'exécute : le changement d'heure est géré.
  Il collecte les offres, committe `data/seen.json`, puis publie la page sur
  https://bpb1317.github.io/veille-emploi/
- Il se relance aussi quand on modifie `config.yaml` ou le code (chaque lancement consomme ~16 appels Adzuna).
- Lancer à la main : onglet **Actions** du dépôt → « Veille quotidienne » → **Run workflow**,
  ou `gh workflow run quotidien.yml`.
- `.github/workflows/tests.yml` lance les tests à chaque envoi de code (sans appel d'API).
- Les clés sont lues dans les **Secrets** du dépôt (Settings → Secrets and variables → Actions).

## Renouveler une clé

1. Régénérer la clé sur francetravail.io ou developer.adzuna.com.
2. Mettre la nouvelle valeur dans `.env`.
3. Envoyer dans les Secrets GitHub : `gh secret set -f .env` (puis `gh secret list` pour vérifier les noms).

*(Documentation complétée aux étapes suivantes.)*
