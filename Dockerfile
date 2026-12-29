# Image de base : Python 3.13 dans une version allégée de Debian
FROM python:3.13-slim

# Python écrit ses messages immédiatement, sans les garder en mémoire tampon,
# et ne crée pas de fichiers .pyc inutiles dans le conteneur
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Dossier de travail : les chemins par défaut de la commande (config/, donnees/,
# evaluation/) sont relatifs à ce dossier
WORKDIR /app

# Installation du package et de ses dépendances
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir .

# Fichiers publics nécessaires à l'exécution. Le fichier candidat et la base
# sont privés : ils sont exclus par .dockerignore et fournis au lancement
COPY config/ config/
COPY evaluation/jeu_evaluation.jsonl evaluation/

# Bonne pratique de sécurité : le programme ne tourne pas en administrateur (root)
RUN useradd --create-home candidat \
    && mkdir -p donnees \
    && chown -R candidat /app
USER candidat

# Le conteneur se lance comme la commande aicandidate : les arguments donnés
# à docker run deviennent la sous-commande (collecter, trier, pertinentes...)
ENTRYPOINT ["aicandidate"]
CMD ["--help"]
