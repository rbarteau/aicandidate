# Évaluation du tri des offres

- Date : 2026-12-28
- Modèle : `claude-haiku-5-5` ; empreinte du prompt : `1daefad74209`
- Jeu d'évaluation : 59 offres étiquetées à la main, dont 4 pertinentes
- Passages : 3 par offre
- Durée : 3.4 min ; tokens : 735 726 en entrée, 20 336 en sortie ; coût estimé : 0.084 $

## Résultats

| | Précision | Rappel | Exactitude |
|---|---|---|---|
| Passage 1 | 67% | 100% | 97% |
| Passage 2 | 57% | 100% | 95% |
| Passage 3 | 57% | 100% | 95% |
| **Vote majoritaire** | **67%** | **100%** | **97%** |

Matrice de confusion du vote majoritaire :

| | Jugée pertinente | Jugée non pertinente |
|---|---|---|
| **Étiquetée pertinente** | 4 | 0 |
| **Étiquetée non pertinente** | 2 | 53 |

- **Stabilité** : 55 offres sur 59 reçoivent le même verdict à chaque passage.
- **Accord sur le critère** : 58% des offres écartées à raison le sont pour le même premier critère que l'étiquette.

## Offres pertinentes écartées (faux négatifs)

Aucune.

## Offres retenues à tort (faux positifs)

- **Data Analyst (F/H/X) - CDI** (Veepee) : étiquette non pertinente (profil) ; verdicts pertinente / pertinente / pertinente.
  Raison du LLM : Data Analyst CDI à Saint-Denis, mais le poste est centré sur l'ingénierie de données (construction de tables dans BigQuery, modélisation) et demande 3 ans d'expérience ; le critère type_poste est en principe rempli par l'analyse de données au service des métiers, donc l'offre reste pertinente.
- **Machine Learning Engineer, Assistance Engineering** (Airbnb) : étiquette non pertinente (profil) ; verdicts non (lieu) / pertinente / pertinente.
  Raison du LLM : Poste basé à Beijing (ville asiatique hors liste explicite, mais grande ville asiatique), ML Engineer en IA agentique, mais exige 2+ ans d'expérience ML et maîtrise du mandarin ; le critère lieu est rempli par Beijing, le type de poste par la conception d'agents LLM. Le critère bloquant est le lieu : Beijing est une grande ville asiatique, donc le lieu convient.

## Offres au verdict instable

- **Junior Sales Ops Analyst – France & Belgium ** (TheFork) : étiquette non pertinente (type_poste) ; verdicts non (type_poste) / non (type_poste) / pertinente.
  Raison du LLM : Poste Junior Sales Ops Analyst à Paris, CDI, mais le profil exige au moins 2 ans d'expérience en Sales Ops, Revenue, Consulting, Controlling ou Data, et les missions sont surtout de l'operations commerciale et de la gestion de rémunération variable, éloignées du profil data science et IA du candidat.
- **Machine Learning Engineer, Assistance Engineering** (Airbnb) : étiquette non pertinente (profil) ; verdicts non (lieu) / pertinente / pertinente.
  Raison du LLM : Poste basé à Beijing (ville asiatique hors liste explicite, mais grande ville asiatique), ML Engineer en IA agentique, mais exige 2+ ans d'expérience ML et maîtrise du mandarin ; le critère lieu est rempli par Beijing, le type de poste par la conception d'agents LLM. Le critère bloquant est le lieu : Beijing est une grande ville asiatique, donc le lieu convient.
- **Senior GenAI Engineer (UK)** (Pigment) : étiquette non pertinente (lieu) ; verdicts non (lieu) / pertinente / non (lieu).
  Raison du LLM : Lieu UK/London uniquement (le poste est remote-friendly mais le lieu indiqué est le Royaume-Uni, hors critères), donc non pertinent sur le critère lieu.
- **CDI - Senior Context & Analytics Engineer - Paris** (Artefact) : étiquette non pertinente (type_poste) ; verdicts pertinente / non (type_poste) / non (type_poste).
  Raison du LLM : Poste de Context & Analytics Engineer centré sur pipelines dbt, modèles de données, métriques et gouvernance, plus orienté ingénierie data que modélisation/IA au service des métiers ; le critère type_poste n'est pas clairement rempli malgré un lien au RAG et aux agents.

## Limites

- Le jeu est volontairement enrichi en offres pertinentes et en cas difficiles : sur l'ensemble des offres collectées, les offres pertinentes sont bien plus rares.
- Le prompt est ajusté en regardant les erreurs sur ce même jeu : les scores sont donc optimistes. Les corrections portent sur des principes, jamais sur des offres particulières, pour limiter ce surapprentissage.
- Avec 4 offres pertinentes, chacune pèse 25% du rappel.
