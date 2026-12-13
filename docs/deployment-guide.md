# Deploy CineMatch

## Local Docker

Install Docker with Compose. Copy `.env.example` to `.env`. Set `DEMO_MODE=true` to run the bundled demo, or configure your live key, secret and `DEMO_MODE=false`. Run `docker compose up --build` and open `http://127.0.0.1:5000/`. The example binds only to loopback, uses a private Compose network and persists the MongoDB volume. MongoDB is deliberately configured for this isolated local stack. Run dataset preparation on the host, where `data/processed` can be written. The app container reads that directory through a bind mount. Retain the directory when copying the project.

## Linux host and managed service

Use Python 3.12. In Render or a comparable WSGI hosting service, create a Python web service from your repository. Use these commands.

```sh
pip install -r requirements.txt
gunicorn --workers 2 --threads 4 --timeout 45 --bind "0.0.0.0:${PORT:-5000}" wsgi:app
```

Set `APP_ENV=production`, `DEMO_MODE=false`, `SECRET_KEY`, `MONGO_URI`, `MONGO_DB_NAME`, and either `TMDB_ACCESS_TOKEN` or `TMDB_API_KEY`. Configure a shared supported `RATELIMIT_STORAGE_URI` such as your MongoDB service when using multiple processes. Set `DEFAULT_REGION` if your audience is outside India. Configure the hosting health check to call `/health`.

Use the provider's HTTPS ingress and attach a custom domain via its DNS and certificate instructions if desired. Production session cookies require HTTPS. Configure any trusted proxy or ingress rate limiting to reflect the real client address, since the app only reads its direct peer by default. Never accept untrusted forwarded IP headers. Allow MongoDB Atlas connections from the hosting egress. Use dedicated credentials scoped to application data and the rate-limit store, with permissions to create its indexes.

Prepared JSON is optional. With a persistent disk, prepare metadata during a controlled maintenance job and make the result accessible at `data/processed/catalog.json`. On an ephemeral host, mount or deliver a private permitted catalog file at deploy time, or rely on the fallback. User data lives in MongoDB. Keep secrets in the host environment and redact them from logging. Respect TMDB terms for caching, attribution and refresh. Verify current provider pricing for the service, persistent storage, and database before configuring billing.

For startup errors check the health path, Atlas access rules, the MongoDB database name and API credentials. TMDB 401 or 403 responses generally indicate API credentials or permissions. A failure specific to regional providers can also reflect data coverage in that market. See the hosting service's current runtime and domain documentation before deployment. [Render Python web services](https://render.com/docs/deploy-flask) · [MongoDB Atlas connect](https://www.mongodb.com/docs/atlas/connect-to-database-deployment/)
