"""Validate the active catalog and fit the model once in a smoke run."""
from app import create_app


if __name__ == "__main__":
    app = create_app()
    model = app.extensions["ranker"].get()
    if model.matrix is None:
        raise SystemExit("No usable TF-IDF vocabulary. Check the catalog or TF-IDF configuration.")
    print(f"Fitted {model.matrix.shape[0]} titles and {model.matrix.shape[1]} features.")
    print("Serving processes fit once per catalog version from JSON; no pickle is required.")
