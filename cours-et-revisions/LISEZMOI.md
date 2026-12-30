# Mise en ligne
1. `pip install -r requirements.txt`
2. Variables : `ANTHROPIC_API_KEY`, `SITE_URL` (https://votre-domaine), `EDITEUR`, `CONTACT`
3. Démarrage : `gunicorn --workers 1 --threads 8 --timeout 90 serveur:app`

- Essai sur votre ordinateur : variable `DEV=1`, puis `python serveur.py`
- Statistiques : `python serveur.py stats` (conservez `stats.db` sur un disque persistant)
- Sans proxy devant le serveur : `PROXY=0`
