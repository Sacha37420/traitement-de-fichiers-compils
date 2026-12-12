FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
# gunicorn et non runserver (serveur de développement). Réglages et raisons :
# gunicorn.conf.py.
# enregistrer_ia (contrat modal-ia I4) envoie lab-ai.json à oauth-hub ; son échec ne
# bloque pas le démarrage, celui de migrate si.
CMD ["sh", "-c", "python manage.py migrate --no-input && { python manage.py enregistrer_ia || true; } && exec gunicorn -c gunicorn.conf.py config.wsgi:application"]
