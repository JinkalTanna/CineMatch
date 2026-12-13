# MongoDB collections

| Collection | Fields and purpose | Index |
| --- | --- | --- |
| users | Name, normalized email, password hash, active flag, session version, account and update timestamps, last login | Unique email |
| preferences | User ID, genres, languages, formats, seed titles, moods, region, theme, onboarding state | Unique user ID |
| content_cache | Type and ID, normalized metadata, rich-detail marker, cached and expiry timestamps | Unique type + ID, TTL on expiry |
| watchlist | User ID, type and ID, status and timestamps | Unique user + type + ID |
| favourites | User ID, type and ID, timestamps | Unique user + type + ID |
| ratings | User ID, type and ID, one rating 1–5 and timestamps | Unique user + type + ID |
| watch_history | User ID, type and ID, date watched and timestamps | Unique user + type + ID |
| recent_activity | User ID, type and ID, action and timestamps, retained up to 60 distinct title/action pairs | Unique user + type + ID + action, user + updated timestamp |
| search_history | User ID, query and timestamps, retained up to 20 distinct searches | Unique user + query, user + updated timestamp |

Identifiers reference account documents by ObjectId. Movie and TV IDs can overlap. Unique compound indexes provide one entry per applicable combination. MongoDB indexes enforce uniqueness, while ownership, access and deletion are application rules. Entries do not require a persistent metadata cache row and can survive cache expiry. Unavailable titles remain removable.

Upserts use `$set` for changed fields and `$setOnInsert` for creation time. Patch uses an update scoped to an existing watchlist row. Deletion disables the account and removes dependent personal records, then removes the account document. The delete sequence supports standalone MongoDB without cross-collection transactions. For a production interruption during cleanup, the operator should verify and remove residual personal rows for a disabled account using the collection list above. Timestamps are UTC. Temporary demo Mongo constructs are held by the process and reset at restart.
