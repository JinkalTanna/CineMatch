# API reference

JSON successes return `{"success":true,"message":"…","data":…}`. Errors return `{"success":false,"message":"…"}` with the appropriate HTTP status. Collections use `data.results`, `data.page` and `data.pages`.

| Method and path | Inputs and behavior | Session |
| --- | --- | --- |
| GET /api/search | q, keyword, kind, genre, year, language, rating, provider, region, sort, page, suggest=1 | Public |
| GET /api/trending | Optional kind and page | Public |
| GET /api/genres | Supported names and live genre-ID maps | Public |
| GET /api/similar/&lt;kind&gt;/&lt;id&gt; | Ranked related titles | Public |
| GET /api/recommendations | Discovery filters, match sort default | Required |
| GET /api/watchlist, /api/favourites, /api/ratings, /api/history | Optional page | Required |
| POST /api/watchlist | content_type, tmdb_id, optional status | Required |
| PATCH /api/watchlist/&lt;kind&gt;/&lt;id&gt; | status, existing entry required | Required |
| POST /api/favourites | content_type, tmdb_id | Required |
| POST /api/ratings | content_type, tmdb_id, integer rating 1–5 | Required |
| POST /api/history | content_type, tmdb_id | Required |
| DELETE /api/&lt;collection&gt;/&lt;kind&gt;/&lt;id&gt; | watchlist, favourites, ratings or history | Required |
| GET /api/activity/stats | Library and history counts, rating distribution, top genres and recent activity | Required |
| GET /api/preferences | Current preferences | Required |
| PATCH /api/preferences | Optional arrays for favourite_genres, preferred_languages, preferred_content_types, selected_favourites (typed keys) and preferred_moods. Optional preferred_region, theme | Required |
| GET /health | Database liveness and app mode | Public |

For authenticated browser writes send the session cookie and the page's CSRF token in `X-CSRFToken`. Flask also accepts standard CSRF form fields. Valid formats are `movie` and `tv`. Watchlist statuses are `planned`, `watching` and `watched`. POST /api/history records explicitly watched status in analytics. Updating watchlist status to watched independently suppresses the title in new recommendations.

```javascript
const token = document.querySelector('meta[name="csrf-token"]').content;
await fetch("/api/ratings", {
  method: "POST",
  headers: {"Content-Type": "application/json", "X-CSRFToken": token},
  body: JSON.stringify({content_type: "movie", tmdb_id: 1, rating: 5})
});
```
