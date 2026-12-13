# Interview preparation

## 30-second introduction

CineMatch is a Flask app for discovering movies and TV, keeping a personal library and getting explainable recommendations. TMDB supplies live metadata and MongoDB stores preferences, ratings and activity. A scikit-learn ranker combines TF-IDF and cosine similarity with genre and language preferences. A bundled fictional catalog supports a reproducible demo without credentials.

## One-minute explanation

A guest can browse and search. Once signed in, a user chooses genres, languages, formats, and favourites. The app vectorizes descriptions and selected metadata and builds a profile from activity. A favourite influences the profile more than a view, while one- and two-star ratings penalize similar candidates. The final score adds signals for quality and popularity. Flask-WTF protects state changes, and every personal mutation uses owner-scoped keys. I tested the browser workflow, bounded TMDB transport behavior, and persistence across application instances using real MongoDB.

## Three-minute walkthrough

1. Search for a demo title and open its detail page. Explain how the combined movie or TV type and ID is shared across the catalog, library and model.
2. Register a demo account. Walk through genres, language, format, favourite title and mood. Open For You and read one explanation aloud.
3. Rate a second title, favourite it and mark it watched. Reload For You and inspect watched exclusion, then visit Activity. Explain how ratings and history are stored independently.
4. Show the ranker's feature representation, sparse positive and negative cosine similarities, available-term normalization, and diversity pass. Describe a controlled ranking test.
5. Open Settings and show export and deletion. Discuss what credentials live operation requires and what the project verified through controlled responses.

## Demonstration script

Use a practice account. Select Science Fiction, English, and The Quiet Orbit. Open The Last Signal, add it to the watchlist, rate it five stars, and mark it watched. Verify one watched movie in Activity and its absence from discovery recommendations. Use Happy mood to contrast with science fiction picks. Toggle the theme, export the activity and delete the practice account.

## Technical questions

1. **Why build CineMatch?** It provides one coherent application for external APIs, persistence, user feedback and explainable ranking.
2. **What problem does it solve?** It helps a viewer find and track titles that match their taste and region.
3. **Why Python?** Flask, PyMongo and scikit-learn cover web, database and ML needs in one language.
4. **Why Flask?** Its factory and Blueprints fit the scope and leave architectural choices explicit.
5. **What is a Blueprint?** A Flask object that groups related routes. The project separates auth, discovery, library and personal endpoints.
6. **What is an application factory?** A function returning a configured Flask instance. Tests can supply overrides and isolated storage.
7. **Why MongoDB?** The app stores flexible arrays and optional metadata. Compound indexes provide unique typed identities.
8. **What is a REST API?** It uses resource-oriented URLs and standard methods. Read a watchlist with GET, add with POST, change status with PATCH and remove with DELETE.
9. **How does TMDB integration work?** The server calls the official API using a key or token, then translates movie and TV payloads into one shape.
10. **Where do keys live?** Environment variables or a private .env file. Credentials never appear in browser requests to the app.
11. **What is authentication?** Establishing a user's identity, here by verifying a password and creating a signed session.
12. **How are passwords stored?** Werkzeug generates salted scrypt hashes and verifies supplied passwords against them.
13. **How does account session revocation work?** The account has a session version. Password changes increment it, invalidating existing identities.
14. **What is CSRF?** An unwanted state-changing request a site causes a browser to make with its current session. Flask-WTF checks a session-bound token.
15. **What is content-based filtering?** Suggesting items whose metadata resembles titles and attributes the user likes.
16. **What is collaborative filtering?** Estimating preferences from the behaviour of multiple users. CineMatch can consider it when sufficient consented data exists.
17. **What is TF-IDF?** A numerical representation based on relevance of each term within a document and its rarity across the catalog.
18. **What is cosine similarity?** A dot product divided by the product of the vectors' Euclidean lengths.
19. **What metadata is used?** Overview, genres, keywords, and a bounded amount of cast and creator metadata.
20. **How do ratings affect ranking?** Four and five stars reinforce a title vector. One and two stars strengthen a negative vector. Three stars are neutral.
21. **What is cold start?** The app has limited interaction history for a new account. It first uses stated preferences and seed titles.
22. **What happens before onboarding?** Initial picks emphasize vote-adjusted quality and popularity.
23. **How is the final score calculated?** Use a weighted average of available positive terms, subtract similarity to disliked material, and clip to [0,1].
24. **Why use a logarithm for popularity?** It reduces the influence of extremely high popularity counts.
25. **What makes the result explainable?** The UI shows supported genre, language, format, mood and vector similarity signals.
26. **What does a match percentage express?** The configured ranking score on a 0–100 scale. Calibrating a probability would require observed outcomes.
27. **How do you evaluate a recommender?** Use controlled ranking checks, coverage and diversity. Use Precision@K, Recall@K and MRR only when held-out relevance data is available.
28. **How does caching improve performance?** It reduces repeated TMDB requests and saves refitting work when catalog features are unchanged.
29. **How are duplicates prevented?** A compound unique index and atomic upsert include the account, type and TMDB ID.
30. **How are personal records scoped?** The user ID comes from the active session and is included in every private collection query.
31. **Why use content type with the ID?** Movie and TV IDs use separate namespaces and may overlap.
32. **What protects cookies?** HTTP-only, SameSite Lax, expiry and Secure in production.
33. **How is untrusted input handled?** Validate typed values, construct filters in server code and use Jinja's output escaping.
34. **Why distinguish a view from a watch?** A page view is a weak signal. Watch history requires an explicit action.
35. **Why sparse matrices?** Each title uses only a small share of the vocabulary, so sparse storage saves memory.
36. **Why avoid all-pairs similarity?** Recommending for one profile requires one or two comparisons per candidate. All-pairs storage grows quadratically.
37. **Where does provider data come from?** TMDB exposes regional JustWatch availability. Providers and categories depend on the selected country and title.
38. **How are transient API errors handled?** The service uses connect and read timeouts, bounded retry, response caching and generic user messages.
39. **How does demo mode differ?** It uses fictional titles and synthetic community scores, with temporary per-process account storage.
40. **How would you deploy it?** Gunicorn serves Flask behind HTTPS. A compatible MongoDB service persists records, and the host supplies credentials via environment variables.
41. **What limitations remain?** Rankings are constrained by candidate metadata, filters can produce short upstream pages, and there is no human-labelled evaluation set.
42. **How is analytics data calculated?** It aggregates the active owner's watch history, list, favourites and ratings.
43. **What happens during account deletion?** After password and confirmation checks, the repository disables access and removes associated personal documents.
44. **What would you add later?** Consent-based evaluation, stronger multilingual representations, collaborative ranking and a semantic search comparison.

## Resume bullets

- Built a Flask and MongoDB discovery app with owner-scoped watchlists, ratings, history, and explainable recommendations.
- Implemented sparse TF-IDF and cosine ranking with preference weighting, negative feedback and cold-start handling.
- Tested account, recommendation and persistence workflows and prepared Windows, Docker and Gunicorn setup instructions.

## Important files and concepts

Review `app/__init__.py` for the app factory, `app/routes/auth.py` for sessions, `app/services/repository.py` for indexes, `app/services/tmdb.py` for upstream integration and `app/ml/engine.py` for ranking. Practise explaining sparse vectors, smoothing, CSRF, owner scoping and the limits of offline evaluation.
