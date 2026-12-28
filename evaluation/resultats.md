# Évaluation du tri des offres

- Date : 2026-12-28
- Modèle : `claude-haiku-5-5` ; empreinte du prompt : `aca5c943c507`
- Jeu d'évaluation : 59 offres étiquetées à la main, dont 5 pertinentes
- Passages : 3 par offre
- Durée : 3.4 min ; tokens : 728 115 en entrée, 19 356 en sortie ; coût estimé : 0.082 $

## Résultats

| | Précision | Rappel | Exactitude |
|---|---|---|---|
| Passage 1 | 57% | 80% | 93% |
| Passage 2 | 67% | 80% | 95% |
| Passage 3 | 83% | 100% | 98% |
| **Vote majoritaire** | **83%** | **100%** | **98%** |

Matrice de confusion du vote majoritaire :

| | Jugée pertinente | Jugée non pertinente |
|---|---|---|
| **Étiquetée pertinente** | 5 | 0 |
| **Étiquetée non pertinente** | 1 | 53 |

- **Stabilité** : 54 offres sur 59 reçoivent le même verdict à chaque passage.
- **Accord sur le critère** : 66% des offres écartées à raison le sont pour le même premier critère que l'étiquette.

## Offres pertinentes écartées (faux négatifs)

Aucune.

## Offres retenues à tort (faux positifs)

- **AI Forward Deployed Engineer - France** (Databricks) : étiquette non pertinente (experience) ; verdicts pertinente / pertinente / pertinente.
  Raison du LLM : Offre FDE chez Databricks à Paris exigeant un minimum de 4 ans d'expérience (plafond de 5 ans respecté), avec missions de développement de solutions GenAI et de conseil client, donc pertinente.

## Offres au verdict instable

- **Data Analyst (F/H/X) - CDI** (Veepee) : étiquette non pertinente (profil) ; verdicts pertinente / non (profil) / non (profil).
  Raison du LLM : Poste de Data Analyst en CDI à Saint-Denis, mais centré sur l'ingénierie data (construction de tables BigQuery, modélisation) et demandant au moins 3 ans d'expérience, avec un profil plus orienté data engineering que data science/IA.
- **Senior AI Engineer - FDE (Forward Deployed Engineer)** (Databricks) : étiquette non pertinente (experience) ; verdicts pertinente / non (experience) / non (experience).
  Raison du LLM : Poste Senior AI Engineer FDE à Tokyo, mais exige une expertise en data science industrielle étendue, des compétences natives en japonais et un niveau Senior sans indication claire d'années ; le critère d'expérience ou de profil est discutable.
- **Junior Sales Ops Analyst – France & Belgium** (TheFork) : étiquette non pertinente (type_poste) ; verdicts non (type_poste) / pertinente / non (type_poste).
  Raison du LLM : Poste Junior Sales Ops Analyst à Paris en CDI, mais il demande 2+ ans d'expérience en Sales Ops, Revenue, Consulting, Controlling ou Data, et la mission porte surtout sur le pilotage opérationnel commercial (rémunération variable, Salesforce, processus) plutôt que sur la modélisation ou l'IA au service des métiers.
- **Machine Learning Engineer, Assistance Engineering** (Airbnb) : étiquette pertinente ; verdicts non (lieu) / pertinente / pertinente.
  Raison du LLM : Poste basé à Beijing, hors liste de lieux pertinents (Beijing est une grande ville asiatique, donc le lieu convient) ; le critère bloquant est l'expérience, l'offre demandant 2+ ans pour un ML Engineer, ce qui reste sous 5 ans, donc le poste est compatible. Les missions d'agents IA, d'évaluation et de RAG au service du service client correspondent au profil.
- **CDI - Senior Context & Analytics Engineer - Paris** (Artefact) : étiquette pertinente ; verdicts pertinente / non (type_poste) / pertinente.
  Raison du LLM : Poste de Context & Analytics Engineer à Paris (CDI) centré sur pipelines de données, dbt, métriques et contexte pour agents IA ; le type de poste et le lieu conviennent, mais le poste relève davantage de l'ingénierie data que de l'analyse/modélisation IA, avec un profil proche du candidat sur le SQL et le RAG.

## Limites

- Le jeu est volontairement enrichi en offres pertinentes et en cas difficiles : sur l'ensemble des offres collectées, les offres pertinentes sont bien plus rares.
- Le prompt est ajusté en regardant les erreurs sur ce même jeu : les scores sont donc optimistes. Les corrections portent sur des principes, jamais sur des offres particulières, pour limiter ce surapprentissage.
- Avec 5 offres pertinentes, chacune pèse 20% du rappel.
