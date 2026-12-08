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

## Renouveler une clé

1. Régénérer la clé sur francetravail.io ou developer.adzuna.com.
2. Mettre la nouvelle valeur dans `.env`.
3. Envoyer dans les Secrets GitHub : `gh secret set -f .env` (puis `gh secret list` pour vérifier les noms).

*(Documentation complétée aux étapes suivantes.)*
