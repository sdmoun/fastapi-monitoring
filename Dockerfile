FROM python:3.12-slim

WORKDIR /code

# Installer les dépendances d'abord (meilleure utilisation du cache Docker)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Exécuter l'application avec un utilisateur non-root
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
