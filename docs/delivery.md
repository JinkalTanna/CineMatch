# Development summary

## Status

CineMatch was built as a standalone Flask project in the Cloud workspace because the supplied Windows directory was outside the Cloud machine. The archive contains the source, bundled demo data and assets, automated tests, container files, screenshots, and academic and interview documentation. The Cloud demo uses a temporary repository. Windows setup, credentials, and external deployment are described in the README.

## Completed and tested

- Guest landing, search, movie and TV browse, filters, pagination, mood discovery and title details.
- Registration, sign-in, remember cookie, password changes, onboarding, theme switching and account deletion.
- Private watchlist with status updates, favourites, ratings, explicitly marked history, personal analytics and activity export.
- Sparse TF-IDF and cosine scoring, preferences and mood signals, negative feedback, match explanations, cold start, and watched-title exclusions.
- 58 pytest checks, browser smoke at desktop and mobile widths, and a real MongoDB persistence test.
- Container build and demo WSGI smoke, dependency consistency, and a dependency vulnerability scan.

## Live configuration and verification

The app requires a TMDB v3 key or read token, MongoDB URI, database name, and random secret in live mode. MongoDB 8.0 worked locally. TMDB was tested with controlled transport responses. Running the app against authenticated live results and availability, provisioning Atlas or a host, and checking a hosted custom domain still require external configuration. No service was published publicly and no Git remote was created.

## Project layout

```text
CineMatch/
├── app/
│   ├── routes/              HTML and JSON endpoints
│   ├── services/            Catalog, TMDB, validation and repository
│   ├── ml/                  Sparse ranker and mood mappings
│   ├── templates/           Reusable Jinja views
│   └── static/              Bootstrap, app CSS, JavaScript and images
├── data/demo/               Fictional catalog
├── data/processed/          Optional generated live dataset
├── docs/                    Architecture, API, database, screenshots and reports
├── scripts/                 Dataset, model, evaluation and browser utilities
├── tests/                   Pytest and real-MongoDB test
├── config.py, run.py, wsgi.py
├── .env.example, AGENTS.md, PROGRESS.md
├── Dockerfile, docker-compose.yml
└── README.md, requirements.txt, requirements-dev.txt, LICENSE
```

## Dependency versions used in verification

Flask 3.1.3, Flask-Login 0.6.3, Flask-WTF 1.3.0, Flask-Limiter 4.1.1, Requests 2.34.2, PyMongo 4.20.2, mongomock 4.3.0, scikit-learn 1.10.0, pandas 3.1.2, NumPy 2.5.5, SciPy 1.18.1, and Gunicorn 26.2.0. Tests used pytest 9.2.0 and Playwright 1.65.3. Bootstrap 5.3.8 is bundled.

## Run and verify

From the extracted project in Windows PowerShell, install and run the demo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO_MODE = "true"
.\.venv\Scripts\python.exe run.py
```

In a configured live environment use `python -m scripts.create_indexes`, `python -m scripts.prepare_dataset --size 600 --enrich 60`, and `python -m scripts.build_recommender`. Run `python -m scripts.evaluate --k 10` to measure the active catalog. Install the development requirements and run `python -m pytest`. See the README for exact Windows paths and the deployment guide for Docker, Linux Gunicorn and HTTPS configuration.

## Architectural decisions and limits

The demo uses the same repository interface with in-process mongomock storage, which resets on restart. CSRF, account ownership, password hashing, versioned sessions, rate limits, and security headers apply through both normal entry points. Real metadata stays behind the server-side TMDB client. The app caches the fitted sparse model in each worker and ranks against stored interactions on demand. The UI uses clearly labelled expectations for demo scores, provider data and match scores.

Provider availability and real schedules are absent in demo mode. Live title search applies combined filters within the current upstream pages. Provider match filtering is limited to a first-page candidate intersection. Production account cleanup on standalone MongoDB spans multiple documented writes. The project uses generated demo assets and a non-collaborative recommender. Optional future work includes consented relevance evaluation, collaborative ranking, multilingual embeddings and broader candidate retrieval.

[Testing and screenshots](testing-report.md) · [Deployment guide](deployment-guide.md) · [Project report](project-report.md) · [Interview preparation](interview-preparation.md)
