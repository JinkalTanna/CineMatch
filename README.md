# CineMatch — Discover Your Next Favourite

CineMatch helps viewers discover movies and TV shows without repeatedly searching unrelated catalogs. It combines TMDB discovery and regional availability with a personal watchlist, ratings, and explainable content recommendations. This is a Computer Science Engineering portfolio project.

## Features

- Guest discovery, title and keyword search, suggestions, filters, mood picks, details and regional providers.
- Registration, onboarding, watchlist statuses, favourites, five-star ratings, watch history, activity, and export.
- Personalised ranking with TF-IDF, sparse cosine similarity, preference signals, dislike penalties, and match explanations.
- Dark and light themes and a clearly labelled, self-contained demo with 20 fictional titles and temporary accounts.

## Quick start on Windows

Extract the project to a folder you control and open it in PowerShell. Python 3.12 is the verified version.

```powershell
cd CineMatch
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO_MODE = "true"
$env:PORT = "5050"
.\.venv\Scripts\python.exe run.py
```

Open **http://127.0.0.1:5050/**. Demo mode requires no API key or MongoDB server. Accounts and activity disappear when the process stops. Use a practice password. The demo catalog includes clearly labelled fictional movies, TV series, books, and videos, including a reproducible cross-format recommendation example. “Where to watch” stays hidden in demo mode because demo titles never invent provider availability or playback links. Prefer one worker for demo storage.

After sign-in, choose a viewer profile. Each profile has separate preferences, saved items, ratings, history, feedback, and recommendations. New accounts receive a **Main** profile; use **Switch profile** to add or change viewers.

On macOS/Linux, create the same virtual environment, run `.venv/bin/python -m pip install -r requirements.txt`, then `DEMO_MODE=true .venv/bin/python run.py`.

## Live mode

1. Copy `.env.example` to `.env` using `Copy-Item .env.example .env` in PowerShell. Clear any earlier PowerShell demo setting with `Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue` so `.env` can take effect.
2. Run `.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"` and place the output in `SECRET_KEY`. The key must be at least 32 characters.
3. Install and start MongoDB locally, or create a MongoDB Atlas cluster and scoped database user. Set `MONGO_URI` and `MONGO_DB_NAME`. Use an Atlas IP access list or private connectivity appropriate for your host. The app checks connectivity and creates indexes at startup.
4. Set `DEMO_MODE=false`. Books use the public Open Library endpoint configured by `OPEN_LIBRARY_BASE_URL`, so live book search works without an API key or TMDB credentials. Keep MongoDB running for accounts and saved items.
5. For movies and TV, request either a TMDB **API Read Access Token** or a v3 API key from [TMDB API settings](https://www.themoviedb.org/settings/api), then set `TMDB_ACCESS_TOKEN` or `TMDB_API_KEY`. If TMDB is not configured or cannot be reached, books and configured YouTube search remain available; streaming availability stays hidden.
6. For videos, in [Google Cloud Console](https://console.cloud.google.com/), create or select a project, enable **YouTube Data API v3** under **APIs & Services → Library**, then create an API key under **APIs & Services → Credentials → Create credentials → API key**. Restrict it to YouTube Data API v3 before using it outside local development, then set `YOUTUBE_API_KEY`. Results link to their original YouTube pages. Missing provider credentials, limits, or outages leave the other formats usable.
6. Run the following PowerShell commands.

```powershell
.\.venv\Scripts\python.exe -m scripts.create_indexes
.\.venv\Scripts\python.exe -m scripts.prepare_dataset --size 600 --enrich 60
.\.venv\Scripts\python.exe -m scripts.build_recommender
.\.venv\Scripts\python.exe run.py
```

If you previously started demo mode in the same PowerShell session, restart live mode with:

```powershell
Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue
$env:PORT = "5050"
.\.venv\Scripts\python.exe run.py
```

To return to the fictional demo without changing `.env`, use `$env:DEMO_MODE = "true"` before starting the app. Environment variables take precedence over `.env`; close the prior server before changing modes.

Dataset preparation is optional for startup in live mode. Without a prepared catalog the ranker uses popular and trending movie and TV candidates. The preparation command stores a JSON catalog locally, and each process fits a sparse model when it first needs it and when ranking metadata changes. Refresh prepared metadata according to your TMDB agreement. See [Deployment](docs/deployment-guide.md) for Linux WSGI, Docker and hosting.

## Architecture and ranking

Flask Blueprints handle public, authentication and personal routes. Jinja renders HTML using Bootstrap 5 and custom CSS. Vanilla JavaScript provides suggestions, onboarding and progressive enhancements. PyMongo persists account-owned profiles and profile-scoped activity. TMDB supplies movies and TV series, Open Library supplies books, and YouTube Data API supplies videos. Pandas deduplicates and normalizes the shared dataset representation and NumPy, SciPy and scikit-learn calculate scores.

| Path | Responsibility |
| --- | --- |
| `app/routes/` | HTML and JSON endpoints, auth and library operations |
| `app/services/` | Typed validation, MongoDB, catalog and TMDB services |
| `app/ml/engine.py` | TF-IDF, sparse profiles, ranking, mood mapping and explanations |
| `app/templates/`, `app/static/` | Responsive templates, JavaScript, styling and artwork |
| `data/demo/`, `data/processed/` | Bundled fiction and locally generated live catalog |
| `scripts/` | Preparation, model smoke, evaluation and browser smoke |
| `tests/`, `docs/` | Automated checks and documentation |
| `config.py`, `run.py`, `wsgi.py` | Environment configuration and entry points |

The default score weights are 45% content similarity, 25% genre preference, 15% language, 10% vote-adjusted quality and 5% popularity. Available terms are renormalized. Mood adds an optional term, and resemblance to disliked titles subtracts from the result. See the [recommendation algorithm](docs/recommendation-algorithm.md) for details and evaluation.

## Tests and screenshots

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip_audit -r requirements.txt
```

Set `TEST_MONGO_URI` to a disposable MongoDB server to enable the live-storage test. The test creates and removes a randomly named database. For browser tests, start the demo, then run these commands in another terminal.

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m scripts.browser_smoke --screenshots docs/screenshots
```

[Landing](docs/screenshots/landing.png) · [Dashboard](docs/screenshots/dashboard.png) · [Mobile](docs/screenshots/mobile.png) · [Testing report](docs/testing-report.md)

## Security and limitations

Passwords are hashed with Werkzeug, and Flask-WTF protects state changes with CSRF tokens. Authenticated records are scoped to the current user. Production cookies require HTTPS. The supplied rate-limiter shares limits across processes when configured with shared storage. Content responses use security headers and API credentials remain server-side.

Live search filters apply within upstream result pages when combined with a title query. Mixed-format pages merge the upstream movie and TV pages. Provider filtering in For You intersects the fitted catalog with the first page of provider discovery. Demo schedules and provider availability require live configuration. The model ranks from available metadata and user signals. Offline coverage and diversity measurements describe this corpus only. Similarity ranking does not incorporate other users’ behaviour. Potential extensions include semantic retrieval, collaborative filtering, and relevance evaluation using consented interactions.

## Documentation and attribution

[Architecture](docs/architecture.md) · [Database](docs/database-design.md) · [API](docs/api-documentation.md) · [Project report](docs/project-report.md) · [Interview guide](docs/interview-preparation.md) · [Development summary](docs/delivery.md)

Original code is licensed under the [MIT License](LICENSE). Bootstrap retains its [upstream license](app/static/css/BOOTSTRAP-LICENSE.txt). Demo artwork was generated for CineMatch. TMDB branding and live metadata, artwork, and availability are subject to third-party terms. This product uses the TMDB API but is not endorsed or certified by TMDB. Regional availability is supplied by JustWatch via TMDB. [TMDB API documentation and attribution](https://developer.themoviedb.org/docs/faq)
