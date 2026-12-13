# Testing report

## Automated results

| Check | Observed result |
| --- | --- |
| Python 3.12.14 / pytest 9.2.0 | 58 passed |
| MongoDB 8.0 integration | Verified startup, indexes, typed-id upserts and persistence across two app instances. The test database was removed after the check. |
| TMDB adapter | Controlled HTTP responses exercised authentication, timeout, cache, retries, malformed data and failure codes. The official endpoint was reachable and returned 401 without credentials. |
| Playwright / Chromium | Passed at 1440 px desktop and 390 px mobile. Covered global suggestions, light theme persistence, registration, five-step onboarding, watchlist, favourites, ratings, watch history, favourite-title selection, activity, exclusion of watched titles, navigation, and account deletion. |
| Docker / Gunicorn | Container image built using the Cloud proxy CA as a build-only secret. A single-worker demo container served both /health and /. |
| pip check | No broken requirements. |
| pip-audit | No known vulnerabilities reported for resolved runtime dependencies at the time of the check. |

The suite emitted one upstream Flask-Login deprecation warning for calling `datetime.utcnow()` when calculating a remember-cookie expiry. It passed the cookie and session assertions.

The fitted demo model contained 20 titles and 676 features. In the 4-profile offline check at K=10, coverage was 0.70 for the personalised ranker and 0.50 for the popularity baseline. Mean pairwise genre Jaccard distance was 0.8611 and 0.8667 respectively. These figures are properties of the fictional catalog. Relevance metrics require held-out labels and were omitted.

## Evidence

[Desktop landing](screenshots/landing.png) · [Signed-in dashboard](screenshots/dashboard.png) · [Mobile landing](screenshots/mobile.png)

Live TMDB catalog results and regional provider payloads need a valid user-supplied credential for end-to-end verification. Real MongoDB was tested locally with mocked catalog data. Atlas, hosted HTTPS and Windows execution were outside the Linux test environment.
