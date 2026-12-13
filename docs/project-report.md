# CineMatch project report

## Abstract

CineMatch is a web application for discovering movies and TV shows. It combines a third-party catalog with personal preferences and activity to compute explainable, content-based rankings. A fictional demo dataset supports reproduction without external credentials.

## Introduction and problem

Viewers must choose from large catalogues with uneven regional availability, and may lose track of what they want to watch across services. Generic popularity pages are easy to browse but can miss specific interests. Platform-specific recommendation and availability systems can help within a single service, while their explanations and catalogue coverage vary.

CineMatch provides a single discovery interface and a user-owned library. Its main objectives are to support useful cold-start discovery, incorporate explicit and implicit feedback, explain ranking signals, and demonstrate full-stack engineering. Scope covers metadata discovery and personal organisation. Provider links lead to availability information.

## Requirements and implementation

Functional requirements include guest discovery and details, title suggestions and search, region-aware provider data, user authentication and onboarding, ranked recommendations, watchlist, favourites, ratings, and watch history. Settings support exports and account deletion. Non-functional requirements include server-side credential protection, mobile layout, predictable responses to upstream failures, efficient sparse ranking, and testable modules.

A modern laptop can run demo mode with Python 3.12 and a Chromium or equivalent browser. Live mode requires internet access to TMDB and a MongoDB service. A Linux production host requires a compatible WSGI server and HTTPS ingress. Storage requirements depend on the catalogue size and account activity. The recommended initial live catalogue is 600 items, with controlled enrichment of 60 titles.

The implementation followed incremental steps. First the app factory and service interfaces established demo and live configuration. Catalog normalization and repository indexes provided common content references. HTML and API routes then connected account functions and discovery. Finally, controlled ranking tests, browser automation and real-database checks exercised integration paths. [System architecture](architecture.md) · [Database design](database-design.md)

## Use cases

```mermaid
flowchart LR
    Guest[Guest] --> Discover([Browse, search or pick a mood])
    Guest --> Details([Read title details and providers])
    Guest --> SignUp([Register or sign in])
    Member[Member] --> Discover
    Member --> Details
    Member --> Preferences([Set preferences])
    Member --> Library([Manage watchlist, ratings and favourites])
    Member --> History([Mark, inspect or clear watch history])
    Member --> Picks([View explainable picks])
    Member --> Account([View activity, export or delete account])
```

## Data flow level 0

```mermaid
flowchart LR
    Viewer[Viewer] -->|Queries, preferences, feedback| App((CineMatch))
    App -->|Discovery results and personal history| Viewer
    App -->|Authenticated metadata requests| TMDB[TMDB]
    TMDB -->|Title metadata and availability| App
```

## Data flow level 1

```mermaid
flowchart LR
    User[Viewer] --> Auth((1 Authentication))
    User --> Discover((2 Discovery))
    User --> Activity((3 Preferences and library))
    User --> Rank((4 Recommendation))
    Auth <-->|Account and session version| Owners[(Accounts)]
    Discover <-->|Live metadata| TMDB[TMDB]
    Discover <-->|Cached fields| Catalog[(Metadata cache)]
    Activity <-->|Owner scoped reads and writes| Personal[(Personal records)]
    Personal --> Rank
    Discover --> Rank
    Rank --> User
```

## Sequence

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask
    participant R as Repository
    participant C as Catalog
    participant M as Ranker
    B->>F: POST rating with CSRF token
    F->>R: Authenticate session version
    F->>C: Validate title when saving a new record
    F->>R: Owner-scoped atomic rating upsert
    F-->>B: Successful JSON response
    B->>F: GET personalised recommendations
    F->>R: Read preferences and interactions
    F->>C: Load catalog candidates
    F->>M: Compute relevant scores using current signals
    M-->>F: Sorted results and explanations
    F-->>B: Render recommendations
```

## Activity flow

```mermaid
flowchart TD
    Open([Open watch history]) --> Session{Signed in?}
    Session -->|No| Login[Sign in]
    Login --> Open
    Session -->|Yes| Records[Read only the user's history]
    Records --> Choice{Choose an action}
    Choice -->|Browse| View[Render history]
    Choice -->|Clear| Confirm{Confirmed?}
    Confirm -->|No| View
    Confirm -->|Yes| Post[CSRF-protected clear request]
    Post --> Records
```

## Collection relationships

```mermaid
flowchart LR
    U[(users)] -->|User ObjectId| P[(preferences)]
    U -->|User ObjectId| W[(watchlist)]
    U -->|User ObjectId| F[(favourites)]
    U -->|User ObjectId| R[(ratings)]
    U -->|User ObjectId| H[(watch_history)]
    U -->|User ObjectId| A[(recent_activity)]
    U -->|User ObjectId| S[(search_history)]
    W -.->|Optional metadata via type + ID| C[(content_cache)]
    F -.-> C
    R -.-> C
    H -.-> C
    A -.-> C
```

Arrows represent application-level references. MongoDB itself enforces unique indexes over the relevant typed keys.

## Recommendation flowchart and equations

```mermaid
flowchart TD
    A[Load and deduplicate catalog] --> B[Normalize and combine text features]
    B --> C[Fit sparse TF-IDF]
    C --> D[Compare with positive and negative profile vectors]
    E[Genres, languages, formats and optional mood] --> F[Calculate weighted score]
    D --> F
    F --> G[Apply candidate filters and remove watched and disliked titles]
    G --> H[Diversity re-ranking of close scores]
    H --> I[Return scores and explanations]
```

For vectors x and y, cosine similarity is (x · y)/(‖x‖ ‖y‖). The final score is the weighted mean of the available nonnegative signals minus the weighted negative similarity, clipped to [0,1]. Bayesian-style vote smoothing limits the influence of titles with few votes. The UI displays the resulting score multiplied by 100 and rounded. [Algorithm details](recommendation-algorithm.md)

## Modules and testing

The Flask account module manages identity and sessions. Discovery routes use the server-side TMDB adapter and shared catalog. The library module handles user-owned collections. The ranker builds an in-memory sparse model and scores candidate records. Jinja and vanilla JavaScript provide desktop and mobile interactions.

Pytest covers behavior with isolated demo storage and a real MongoDB integration test. TMDB transport tests use controlled HTTP responses. Chromium exercises registration, five-step preferences, search suggestions, rating, watched history, theme changes and account removal. See recorded test counts and limitations. [Testing report](testing-report.md)

## Limitations and future scope

Live TMDB verification requires credentials. Coverage and output depend on the available metadata and interactions. The pipeline has no calibrated probability or collaborative signal. Future research could compare a popularity baseline with collaborative or embedding-based models on held-out, consented data and measure recommendation quality across languages.

## Conclusion

CineMatch brought together web engineering, document storage and explainable recommendations. The demo makes the user journey reproducible, and the live design adds third-party catalog metadata and MongoDB persistence when configured.

## References

- TMDB API endpoints and attribution rules. [TMDB Developer documentation](https://developer.themoviedb.org/)
- Flask application, configuration and security patterns. [Flask documentation](https://flask.palletsprojects.com/)
- Index structure and TTL semantics. [MongoDB indexes](https://www.mongodb.com/docs/manual/indexes/)
- Sparse feature extraction and cosine similarity. [scikit-learn text feature extraction](https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction)
