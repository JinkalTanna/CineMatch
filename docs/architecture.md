# Architecture

```mermaid
flowchart LR
    Browser["Browser · Jinja HTML and Fetch"] <-->|HTTPS| Flask["Flask app factory and Blueprints"]
    Flask --> Auth["Flask-Login and Flask-WTF"]
    Flask --> Repo["Owner-scoped repository"]
    Repo -->|Live| Mongo[(MongoDB)]
    Repo -->|Explicit demo| Temp[(Temporary mongomock database)]
    Flask --> Catalog["Catalog service"]
    Catalog --> Cache["Bounded TMDB response cache and metadata TTL"]
    Cache --> TMDB["TMDB HTTPS API"]
    Catalog --> JSON["Prepared JSON or fictional demo catalog"]
    Flask --> ML["TF-IDF and weighted ranker"]
    Catalog --> ML
    Repo --> ML
```

The application factory configures dependencies before serving requests and reports missing live settings at startup. Public browsing and personal actions share typed movie/TV identifiers. Routes render pages or return a consistent JSON envelope. JS progressively enhances standard links and forms.

A Flask process owns its TMDB response cache and fitted model. The ranker compares catalog metadata signatures before rebuilding. Each request computes current user ranking from stored activity. MongoDB retains user documents and can share rate limits across processes. Docker and direct operation use the same WSGI factory.

Details views write activity through a CSRF-protected POST from the browser. Browsing and suggestion GETs are read-only with respect to user data. A global search form records a bounded recent-search entry by POST and redirects to GET results.
