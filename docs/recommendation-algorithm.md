# Recommendation algorithm

1. Read the original demo JSON, locally prepared live JSON, or a small trending and popular fallback. Deduplicate on content type and identifier. Fill missing optional values, normalize Unicode and case, and clean punctuation.
2. Combine overview, namespaced genre and keyword phrases, up to four cast names and two creators. Genre tokens repeat once to strengthen them. Multiword phrases remain intact. Stop-word removal is disabled by default for multilingual text. Feature count, minimum document frequency and maximum n-gram size are configurable.
3. Fit a sparse TF-IDF matrix. A term's score is proportional to within-document term frequency multiplied by inverse document frequency. The implementation uses sublinear term frequency and scikit-learn's smoothed inverse document frequency. Empty vocabulary falls back to non-vector signals.
4. Sum the sparse vectors of distinct positive title seeds with their strongest applicable weight. A favourite or five-star rating receives weight 5, a four-star rating 3, a watched or saved title 1, and a recent view 0.25. Three-star ratings are neutral. A one- or two-star rating removes the positive signal for that item and adds it to a separate negative vector.
5. Compute cosine similarity for one positive and one negative vector against the catalog. For vectors x and y, cosine is their dot product divided by the product of their Euclidean norms. The app does not compute or store an all-pairs matrix.
6. Calculate a weighted average using available components. Default weights are similarity .45, genre .25, language .15, quality .10, popularity .05 and optional mood .30. Quality is `(votes × rating/10 + 50 × .6) / (votes + 50)`. Popularity is scaled logarithmically against the catalog maximum. Subtract `.35 × cosine to disliked profile` and clip to [0,1].
7. Apply candidate filters and watched, disliked and onboarding-seed exclusions. Break close ties by using more primary genres and formats. The UI shows `round(100 × score)` when the ranking has personal or mood signals. Explanations come from the contributing matched genre, language, metadata similarity, format or mood.

A genre or language preference works before the user provides any activity. With neither preferences nor signals, the ranker uses quality and popularity and omits match percentages. Changing a rating triggers different ranking inputs on the next request. A match score measures the available ranking signals on a 0–100 scale. It has no probabilistic calibration.

## Evaluation

`python -m scripts.evaluate --k 10` reports coverage and average pairwise genre Jaccard distance for several genre profiles and a popularity baseline. The coverage denominator is the full fitted catalog. To evaluate human relevance, pass `--labels file.json` with a JSON array containing `preferences` and `relevant` typed title keys for each profile. Use held-out interactions that were never included among the seed titles. The script then calculates Precision@K, Recall@K and Mean Reciprocal Rank. Coverage and diversity depend on the corpus and selected profiles.

TMDB supplies uneven metadata coverage across formats and languages. Short or missing descriptions limit vector quality. The version in this project has no collaborative component and no natural language embeddings. See [Testing](testing-report.md) for the observed fixture results.
