# Immagine piccola con Python 3.14, la stessa versione della CI.
FROM python:3.14-slim
WORKDIR /app
# Log subito visibili (niente buffer) e nessun file .pyc scritto mentre gira.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# Prima solo le dipendenze: se cambia solo il codice, Docker riusa questo strato.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
# I file restano di root e solo root li può scrivere (chmod go-w): l'utente
# "app" che fa girare il server li legge ma non li può cambiare, qualunque
# permesso avessero sul computer dove si costruisce l'immagine.
RUN chmod -R go-w /app && useradd --create-home app
USER app
EXPOSE 8000
# Docker chiede /healthz ogni 10 secondi, con Python (nell'immagine non c'è curl).
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request as u; u.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/healthz', timeout=2)"
# La porta arriva da PORT (Render la sceglie lui), altrimenti 8000. "exec" fa
# prendere a uvicorn il posto della shell: così riceve lui il segnale di stop e
# si chiude subito e bene, invece di essere ucciso dopo 10 secondi.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
