# Veille emploi

Chaque matin, récupère les nouvelles offres (France Travail, Adzuna, pages carrières,
alertes LinkedIn reçues par e-mail), les filtre, les note et les affiche sur une page web.
Les meilleures offres (note ≥ 85) sont aussi envoyées par e-mail.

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
  Adzuna est limité à `max_appels` (32) par exécution.

## Pages carrières

Section `sources.carrieres.entreprises` de `config.yaml`. Pour chaque entreprise : sa plateforme
(`greenhouse`, `lever`, `teamtailor`, `jazzhr`, `recruiterbox`, `smartrecruiters`, `ashby`) et son identifiant, visible dans l'URL de
ses offres (ex. `jobs.lever.co/winamax` → `winamax`). Sans flux public : `plateforme: aucune` + une
`raison` ; l'entreprise est alors listée en bas de la page, à consulter à la main.
Aucune page HTML n'est jamais récupérée, et Welcome to the Jungle est exclu.

À l'étranger, seules les offres en télétravail total sont gardées ; celles réservées à un pays
(« Remote - Malta », « US only »…) sont écartées ; si le pays n'est pas clair, l'offre est gardée
avec l'étiquette « remote, pays à vérifier » (réglages : `sources.carrieres.remote`).

## Doublons, mémoire et note

- **Doublons** : une même offre vue sur plusieurs sources n'apparaît qu'une fois, avec un lien par source
  (même entreprise + intitulé proche + lieu à moins de 15 km). Réglages : section `doublons`.
- **Reprise** : une bonne offre (75/100 ou plus) qui disparaît d'Adzuna reste 7 jours sur la page avec une étiquette
  (`reprise`), car Adzuna retire parfois des annonces encore ouvertes ailleurs.
- **Mémoire** : `data/seen.json` garde pour chaque offre vue son id, son intitulé, son entreprise, sa date de
  publication et sa date de première vue (rien d'autre). Purge automatique après 30 jours (`memoire`).
  Elle n'est enregistrée que par GitHub Actions ; en local, ajouter `--memoriser` pour l'écrire.
- **Pilotage & gestion** (cible F) : postes de bureau à Lyon et autour de Mâcon ; chez Adzuna, seulement les
  annonces dont le texte parle de télétravail.
- **Gestion & administratif** (cible G) : gestionnaire, assistant, back-office, ADV, à Lyon et autour de Mâcon,
  uniquement quand l'annonce parle de télétravail ; `sauf` écarte paie, comptabilité, syndic, sinistres…
- **Autour de Mâcon** (cible E) : à moins de 45 km, recherche sur 30 jours et intitulés plus larges ; `sauf` liste
  les mots de l'intitulé qui écartent une offre.
- **Lieux** : Lyon (40 km), Mâcon (50 km) et Le Creusot (35 km, Chalon-sur-Saône compris) ; Paris seulement à partir
  de 85/100 (`notation.note_min_lieux`) ; ailleurs en France, télétravail total, sauf la cible A (paris sportifs) qui
  couvre tout le pays. Villes toujours écartées : `exclusions_lieux`.
- **Métiers écartés partout** : `exclusions_titre` ; contrats trop courts : `contrat_trop_court`.
- **Étiquettes d'avertissement** (⚠) : section `alertes`. Les annonces étant souvent tronquées, elles sont plus
  fiables sur les offres résumées.
- **Deux notes par offre** : « Stabilité » (gestion, données, hybride, CDI) et « Évolution » (pricing, revenue
  management, paris sportifs, salaire). Menu « Piste » sur la page ; réglages dans `notation.pistes`.
  La meilleure des deux décide de l'e-mail et de l'ordre des résumés.
- **Note /100** : base 40, bonus et malus réglables dans la section `notation` de `config.yaml`.
  Sur la page, survoler la note affiche son détail.

## Automatisation (GitHub Actions + Pages)

- `.github/workflows/quotidien.yml` tourne chaque jour vers **6 h 40, heure de Paris** (minute creuse :
  GitHub retarde ou saute parfois les crons programmés à l'heure pile). Un créneau de **rattrapage
  à 9 h 37** ne tourne que si rien n'a été publié depuis minuit. Le changement d'heure est géré.
  Il collecte les offres, committe `data/seen.json`, puis publie la page sur
  https://bpb1317.github.io/veille-emploi/
- Il se relance aussi quand on modifie `config.yaml` ou le code (chaque lancement consomme ~25 appels Adzuna).
- Lancer à la main : onglet **Actions** du dépôt → « Veille quotidienne » → **Run workflow**,
  ou `gh workflow run quotidien.yml`.
- `.github/workflows/tests.yml` lance les tests à chaque envoi de code (sans appel d'API).
- Les clés sont lues dans les **Secrets** du dépôt (Settings → Secrets and variables → Actions).

## Alertes LinkedIn et e-mail récapitulatif

- Le site LinkedIn n'est **jamais** consulté. L'outil lit seulement mes propres e-mails d'alerte
  emploi LinkedIn dans Gmail, sous le libellé `Alertes LinkedIn` (filtre Gmail sur l'expéditeur
  `jobalerts-noreply@linkedin.com`). La boîte est ouverte **en lecture seule** : rien n'est supprimé
  ni marqué comme lu.
- Les liens des e-mails contiennent des jetons de connexion personnels : seul l'identifiant de
  l'offre est gardé, et le lien affiché est `https://www.linkedin.com/jobs/view/<id>/`.
- Ajouter ou modifier une alerte : directement sur LinkedIn (Emplois → recherche → « Alerte emploi »,
  fréquence quotidienne, par e-mail). Les offres passent ensuite par les mêmes filtres, doublons et note.
- **Autres sites (HelloWork, APEC…)** : même principe avec le libellé `Alertes emploi` (filtre Gmail
  sur `welcometothejungle.com OR indeed.com OR apec.fr OR hellowork.com`). Un lecteur par site dans
  `veille/sources/alertes_emploi.py` (`LECTEURS`) ; les e-mails non reconnus sont ignorés. Les liens
  de ces e-mails sont des redirections de suivi liées au compte : ils ne sont jamais repris, la page
  affiche un lien de recherche public (intitulé + entreprise). WTTJ : alertes « entreprises
  favorites » lues (le site n'est jamais consulté). Indeed : lecteur à écrire quand ses premiers
  e-mails seront arrivés.
- **E-mail récapitulatif** : les offres dont la note atteint `notation.seuil_alerte` (85) sont
  envoyées à `GMAIL_ADRESSE` lors de l'exécution quotidienne, une seule fois par offre (marque
  `alerte` dans `data/seen.json`). Désactiver : `recap: actif: false` dans `config.yaml`.
- Clés : `GMAIL_ADRESSE` et `GMAIL_MOT_DE_PASSE_APPLI` (mot de passe d'application Google,
  myaccount.google.com/apppasswords ; nécessite la validation en deux étapes). Révocable à tout moment.

## Résumés des annonces (Claude)

- Chaque offre retenue reçoit un résumé court, affiché sur la page **et** dans l'e-mail récapitulatif :
  🏢 l'entreprise en une phrase, 🎯 l'enjeu du poste, puis 2 à 4 puces « Missions », 2 à 4 puces
  « Profil » (vraies exigences seulement) et jusqu'à 3 puces « À savoir » (salaire, télétravail,
  déplacements…).
- Fait **une seule fois par offre** : les résumés sont gardés dans `data/resumes.json` et purgés
  comme la mémoire (30 jours).
- **Mode manuel (actuel, gratuit)** — `resume: api: false` :
  1. le passage du matin écrit `data/a_resumer.json` (offres sans résumé, avec leur texte) ;
  2. dans Claude Code : « résume les offres ». Claude lit ce fichier, rédige les résumés dans un
     fichier `{id: résumé}`, lance `python main.py --ajouter-resumes fichier.json`, puis committe
     et pousse `data/resumes.json` ;
  3. ce push déclenche le workflow **Résumés** (`.github/workflows/resumes.yml`) : la page est
     republiée avec les résumés, sans refaire la collecte, et un e-mail « N offre(s) résumée(s) »
     est envoyé (une seule fois par offre).
  - Offres HelloWork venues des alertes (sans texte) : en session, Claude lit la **page publique**
    de l'annonce (sans compte, jamais le lien de suivi de l'e-mail, une page par offre) et ajoute
    au résumé un lien « Annonce complète ». L'APEC refuse ce type d'accès (403) ; LinkedIn, Indeed
    et WTTJ ne sont jamais consultés.
- **Mode API (payant, automatique)** — `resume: api: true` et clé `ANTHROPIC_API_KEY`
  (console.anthropic.com → API Keys, crédit prépayé) : les résumés sont faits pendant le passage du
  matin et figurent dans l'e-mail récapitulatif. Réglages : `modele` (`claude-opus-5-5` ;
  `claude-haiku-5-5` environ 40 fois moins cher), `effort`, `max_par_jour` (plafond de coût).
- Beaucoup de sources ne donnent qu'un extrait (Adzuna tronque, les e-mails d'alerte n'ont pas de
  texte) : le résumé l'indique (« fait à partir d'un extrait ») et ne doit rien inventer.

## Renouveler une clé

1. Régénérer la clé sur francetravail.io, developer.adzuna.com, myaccount.google.com/apppasswords
   ou console.anthropic.com.
2. Mettre la nouvelle valeur dans `.env`.
3. Envoyer dans les Secrets GitHub : `gh secret set -f .env` (puis `gh secret list` pour vérifier les noms).

