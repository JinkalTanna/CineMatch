"""Create the required indexes and verify the configured database connection."""
from app import create_app


if __name__ == "__main__":
    app = create_app()
    app.extensions["repo"].db.client.admin.command("ping")
    print("Database connection and indexes are ready (" +
          ("temporary demo" if app.config["DEMO_MODE"] else "MongoDB") + ").")
