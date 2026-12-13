FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=1000:1000 . .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 1000 --create-home cinematch
USER cinematch
EXPOSE 5000
CMD ["sh", "-c", "exec gunicorn --workers 2 --threads 4 --timeout 45 --bind 0.0.0.0:${PORT:-5000} wsgi:app"]
