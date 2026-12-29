# AICandidate

[![CI](https://github.com/rbarteau/aicandidate/actions/workflows/ci.yml/badge.svg)](https://github.com/rbarteau/aicandidate/actions/workflows/ci.yml)
[![Docker](https://github.com/rbarteau/aicandidate/actions/workflows/docker.yml/badge.svg)](https://github.com/rbarteau/aicandidate/pkgs/container/aicandidate)

**Un LLM qui trie les offres d'emploi à ma place, évalué et industrialisé.**

AICandidate collecte les offres publiées par une liste d'entreprises, puis demande à un LLM de
juger chacune d'elles selon le profil et les critères d'un candidat : type de poste, lieu,
contrat, expérience demandée et adéquation au profil. Le candidat ne lit plus que les offres
retenues, chacune accompagnée de la raison du verdict. Rien n'est envoyé automatiquement :
l'outil propose, le candidat décide.

## En chiffres

| | |
|---|---|
| Offres collectées (moins de 90 jours) | 2 926, dans 19 entreprises |
| Offres retenues par le LLM | **8** (0,3 %) |
| Coût du tri complet | environ 1,40 $ avec Claude Haiku 5.5 |
| Rappel mesuré sur le jeu d'évaluation | **100 %** à chaque passage |
| Précision mesurée sur le jeu d'évaluation | 57 à 67 % selon le passage |
| Tests automatisés | plus de 140 |

## Fonctionnement

```mermaid
flowchart LR
    A[API Greenhouse<br/>et Lever] -->|collecter| B[Filtre de date<br/>moins de 90 jours]
    B --> C[(SQLite)]
    C -->|trier| D[LLM<br/>verdict structuré]
    D --> C
    C -->|pertinentes| E[Offres retenues<br/>et leurs raisons]
    F[Jeu d'évaluation<br/>59 offres étiquetées] -->|evaluer| D
```

| Commande | Rôle |
|---|---|
| `aicandidate collecter` | Interroge les API publiques de recrutement, garde les offres de moins de 90 jours et les enregistre |
| `aicandidate trier` | Fait juger par le LLM les offres qui n'ont pas de verdict à jour |
| `aicandidate pertinentes` | Affiche les offres retenues, avec la raison donnée par le LLM |
| `aicandidate evaluer` | Mesure la qualité du tri sur le jeu d'évaluation et écrit un rapport |

## Choix de conception

**Le code pour ce qui est objectif, le LLM pour ce qui demande du jugement.** La date de
publication et le dédoublonnage sont traités par du code : c'est gratuit et exact. Le LLM
n'intervient que là où il faut lire et interpréter une offre.

**Des sorties structurées.** Le LLM répond dans un schéma Pydantic (`Verdict`) : une raison
courte, un booléen et le premier critère non rempli, choisi dans une liste fermée. Le SDK
contraint la réponse à ce schéma, et une cohérence entre les champs est vérifiée (une offre
pertinente n'a pas de critère bloquant, une offre écartée en a un). La raison est placée en
premier, pour que la décision s'appuie sur elle.

**Le rappel avant la précision.** Rater une bonne offre coûte plus cher que lire une offre de
trop. Le prompt le dit explicitement : en cas de doute, l'offre est retenue, et une information
absente de l'offre ne l'élimine pas.

**Un prompt générique, des préférences privées.** Le code ne contient que la mécanique du tri.
Le profil et les critères du candidat sont dans un fichier local ignoré par Git, validé par
Pydantic au chargement : un critère manquant ou inconnu est signalé avant tout appel payant.
L'outil peut ainsi servir à n'importe quel candidat (voir `config/candidat.exemple.toml`).

**Le versionnement du prompt.** Chaque verdict enregistre une empreinte (SHA-256) de tout ce qui
détermine la réponse : le prompt complet, le modèle, l'effort de réflexion et le schéma de
réponse. Modifier une virgule du profil périme les verdicts concernés, qui sont rejugés au tri
suivant ; rien n'est jamais payé deux fois pour rien.

**Un tri reprenable.** Chaque verdict est enregistré dès qu'il est rendu : un tri interrompu
reprend là où il s'était arrêté. Une réponse illisible est ignorée et retentée plus tard ; une
erreur grave (clé invalide, crédit épuisé) arrête le tri sans perdre les verdicts déjà rendus.

**Mesurer avant d'optimiser.** Deux optimisations envisagées ont été abandonnées après calcul :

- un tri en deux étages (les titres d'abord, les descriptions ensuite) : le tri complet coûte
  déjà moins de 2 $, la complexité ne se justifiait pas ;
- la mise en cache du prompt : la partie fixe fait environ 1 000 tokens, sous le seuil minimal de
  mise en cache de l'API.

**Un seul passage en production.** L'évaluation montre que juger chaque offre trois fois et
garder le vote majoritaire stabilise les cas limites. Ce gain ne justifie pas de tripler le coût
en production : l'incertitude est acceptée, et mesurée.

## Évaluation

Le tri est évalué sur 59 offres réelles étiquetées à la main : des cas évidents, des pièges de
lieu, de contrat et d'expérience, et des intitulés ambigus. Les LLM n'étant pas déterministes,
chaque offre est jugée trois fois.

| | Précision | Rappel | Exactitude |
|---|---|---|---|
| Passage 1 | 67 % | 100 % | 97 % |
| Passage 2 | 57 % | 100 % | 95 % |
| Passage 3 | 57 % | 100 % | 95 % |
| Vote majoritaire | 67 % | 100 % | 97 % |

- **Aucune offre pertinente écartée**, à aucun passage.
- **Stabilité** : 55 offres sur 59 reçoivent le même verdict à chaque passage. Les offres
  instables sont de vrais cas limites, à la frontière de deux métiers.
- **Coût de l'évaluation** : 177 appels, 3 minutes et demie, 0,08 $.

Le rapport complet, avec chaque erreur et la raison donnée par le LLM, est dans
[`evaluation/resultats.md`](evaluation/resultats.md). Son historique Git retrace l'évolution du
prompt.

**Limites, assumées :**

- Le jeu est enrichi en offres pertinentes et en cas difficiles. Il ne compte que 4 offres
  pertinentes : chacune pèse 25 % du rappel.
- Le prompt a été ajusté en regardant les erreurs sur ce même jeu : les scores sont donc
  optimistes. Les corrections ont porté sur des principes (juger les missions plutôt que
  l'intitulé, accepter les noms de villes dans toutes les langues), jamais sur des offres
  particulières.
- Le LLM rend souvent le bon verdict sans respecter l'ordre des critères : l'accord sur le
  critère bloquant n'est que de 58 %. C'est une information d'analyse, pas de décision.

## Installation

### Avec Docker

```bash
docker pull ghcr.io/rbarteau/aicandidate:latest
```

Les données, la clé d'API et le profil du candidat ne sont **jamais** dans l'image : ils sont
fournis au lancement.

```bash
# Collecter les offres (la base est écrite dans le dossier local donnees/)
docker run --rm -v "$PWD/donnees:/app/donnees" ghcr.io/rbarteau/aicandidate collecter

# Les faire trier par le LLM
docker run --rm --env-file .env \
  -v "$PWD/donnees:/app/donnees" \
  -v "$PWD/config/candidat.toml:/app/config/candidat.toml:ro" \
  ghcr.io/rbarteau/aicandidate trier

# Afficher les offres retenues
docker run --rm -v "$PWD/donnees:/app/donnees" ghcr.io/rbarteau/aicandidate pertinentes
```

### En local

Python 3.13 ou supérieur.

```bash
git clone https://github.com/rbarteau/aicandidate.git
cd aicandidate
pip install -e ".[dev]"
```

### Configuration

1. **La clé d'API** : créer un fichier `.env` à la racine, contenant
   `ANTHROPIC_API_KEY=...`. Ce fichier est ignoré par Git.
2. **Le profil du candidat** : copier `config/candidat.exemple.toml` vers
   `config/candidat.toml`, puis décrire son profil et ses critères. Ce fichier est ignoré par Git.
3. **Les entreprises suivies** : `config/entreprises.toml`.

Puis :

```bash
aicandidate collecter
aicandidate trier --limite 20   # un essai sur 20 offres
aicandidate trier               # le tri complet
aicandidate pertinentes
aicandidate evaluer             # après une modification du prompt ou du profil
```

`trier` et `evaluer` acceptent `--modele` et `--effort` (`low`, `medium` ou `high`).

## Industrialisation

- **Développement piloté par les tests** (pytest) : plus de 140 tests, écrits pour l'essentiel avant le code.
  Les API de recrutement et le LLM sont remplacés par des faux dans les tests : aucun appel
  réseau, aucun coût, et des tests sur des données réelles enregistrées (fixtures JSON).
- **Intégration continue** (GitHub Actions) : lint et formatage (ruff), puis tests, à chaque
  push et pull request.
- **Docker** : l'image est construite à chaque pull request et publiée sur le registre de
  GitHub à chaque fusion et à chaque version. Elle tourne sans droits d'administrateur.
- **Secrets** : aucun secret sur GitHub, ni dans le dépôt, ni dans l'image. L'évaluation, qui
  appelle le vrai LLM, est lancée en local, et son rapport est commité.
- **Git** : une branche et une pull request par fonctionnalité.

## Structure

```
src/aicandidate/
├── providers/       une classe par plateforme de recrutement (Greenhouse, Lever)
├── collecte.py      collecte des offres, toutes plateformes confondues
├── filtres.py       filtre de date
├── stockage.py      base SQLite : offres et verdicts
├── candidat.py      profil et critères du candidat
├── prompt.py        construction du prompt
├── verdict.py       schéma de la réponse du LLM
├── classifieur.py   interface Classifieur et implémentation Claude
├── tri.py           boucle de tri reprenable
├── evaluation.py    métriques et rapport d'évaluation
└── cli.py           ligne de commande
tests/               tests unitaires et fixtures
evaluation/          jeu d'évaluation étiqueté et rapport
```

## Feuille de route

- **Élargir les sources** : ajouter SmartRecruiters, très utilisé par les grands groupes
  français, et les instances européennes de Greenhouse. L'architecture le permet : il suffit
  d'une nouvelle classe héritant de `Provider`.
- **Préparer les candidatures** : choix du CV adapté, brouillon de lettre de motivation, et
  brouillon d'e-mail à valider, jamais envoyé automatiquement.
- **Affiner le tri** : des raisons plus courtes, et le respect de l'ordre des critères.
- **Collecte planifiée** dans le cloud.

## Auteur

Robin Barteau, data scientist. Projet personnel, mené pour automatiser ma propre recherche
d'emploi et pour pratiquer l'industrialisation d'un projet d'IA de bout en bout.
