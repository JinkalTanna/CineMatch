"""Persistence for account data and bounded activity lists."""
from datetime import datetime, timezone

from bson import ObjectId
from pymongo import DESCENDING, MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

ITEM_COLLECTIONS = ("watchlist", "favourites", "ratings", "watch_history")
PERSONAL = ("preferences", *ITEM_COLLECTIONS, "feedback", "recent_activity", "search_history")


def now():
    return datetime.now(timezone.utc)


class Repository:
    def __init__(self, db):
        self.db = db

    @classmethod
    def connect(cls, config):
        if config["DEMO_MODE"]:
            from mongomock import MongoClient as TemporaryClient

            return cls(TemporaryClient(tz_aware=True).cinematch_demo)
        client = MongoClient(config["MONGO_URI"], serverSelectionTimeoutMS=4000,
                             tz_aware=True)
        client.admin.command("ping")
        return cls(client[config["MONGO_DB_NAME"]])

    def indexes(self):
        self.db.users.create_index("email", unique=True)
        # Replace legacy account-only uniqueness before profiles are used.
        for collection in ("preferences", *ITEM_COLLECTIONS):
            try:
                self.db[collection].drop_index("user_id_1" if collection == "preferences"
                                               else "user_id_1_content_type_1_tmdb_id_1")
            except Exception:  # Index absent on a new database.
                pass
        self.db.preferences.create_index([("user_id", 1), ("profile_id", 1)], unique=True)
        self.db.profiles.create_index([("user_id", 1), ("name", 1)], unique=True)
        for name in ITEM_COLLECTIONS:
            self.db[name].create_index(
                [("user_id", 1), ("profile_id", 1), ("content_type", 1), ("tmdb_id", 1)], unique=True
            )
        self.db.feedback.create_index(
            [("user_id", 1), ("profile_id", 1), ("content_type", 1), ("tmdb_id", 1)], unique=True
        )
        self.db.content_cache.create_index([("content_type", 1), ("tmdb_id", 1)], unique=True)
        self.db.content_cache.create_index("expires_at", expireAfterSeconds=0)
        for name in ("recent_activity", "search_history"):
            self.db[name].create_index([("user_id", 1), ("updated_at", -1)])
        self.db.recent_activity.create_index(
            [("user_id", 1), ("content_type", 1), ("tmdb_id", 1), ("activity_type", 1)],
            unique=True,
        )
        self.db.search_history.create_index([("user_id", 1), ("query", 1)], unique=True)

    def ensure_default_profile(self, uid, name="Main"):
        """Create one default profile and attach legacy account activity once.

        Records retain their user_id for account ownership; profile_id adds the
        per-viewer boundary. The conditional update makes this migration safe to
        call at every sign-in and on older databases.
        """
        profile = self.db.profiles.find_one_and_update(
            {"user_id": uid, "is_default": True},
            {"$setOnInsert": {"user_id": uid, "name": name, "is_default": True,
                               "created_at": now(), "updated_at": now()}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
        for collection in PERSONAL:
            self.db[collection].update_many(
                {"user_id": uid, "profile_id": {"$exists": False}},
                {"$set": {"profile_id": profile["_id"]}},
            )
        return profile

    def profiles(self, uid):
        self.ensure_default_profile(uid)
        return list(self.db.profiles.find({"user_id": uid}).sort([("is_default", DESCENDING), ("created_at", 1)]))

    def profile(self, uid, profile_id):
        if isinstance(profile_id, (str, ObjectId)) and ObjectId.is_valid(profile_id):
            return self.db.profiles.find_one({"_id": ObjectId(profile_id), "user_id": uid})
        return None

    def create_user(self, name, email, password_hash):
        stamp = now()
        try:
            return self.db.users.insert_one(dict(
                full_name=name, email=email, password_hash=password_hash,
                is_active=True, session_version=0, created_at=stamp, updated_at=stamp,
            )).inserted_id
        except DuplicateKeyError:
            return None

    def user(self, user_id):
        if isinstance(user_id, (str, ObjectId)) and ObjectId.is_valid(user_id):
            return self.db.users.find_one({"_id": ObjectId(user_id), "is_active": True})
        return None

    def preferences(self, uid, profile_id=None):
        key = {"user_id": uid}
        if profile_id is not None:
            key["profile_id"] = profile_id
        return self.db.preferences.find_one(key, {"_id": 0, "user_id": 0, "profile_id": 0}) or {}

    def update_preferences(self, uid, values, profile_id=None):
        key = {"user_id": uid}
        if profile_id is not None:
            key["profile_id"] = profile_id
        return self.upsert("preferences", key, values)

    def items(self, collection, uid, limit=0, profile_id=None):
        key = {"user_id": uid}
        if profile_id is not None:
            key["profile_id"] = profile_id
        return list(self.db[collection].find(key, {"user_id": 0, "profile_id": 0})
                    .sort([("updated_at", DESCENDING), ("_id", DESCENDING)]).limit(limit))

    def item(self, collection, uid, kind, ident, profile_id=None):
        return self.db[collection].find_one(self.item_key(uid, kind, ident, profile_id))

    @staticmethod
    def item_key(uid, kind, ident, profile_id=None):
        key = {"user_id": uid, "content_type": kind, "tmdb_id": ident}
        if profile_id is not None:
            key["profile_id"] = profile_id
        return key

    def upsert(self, collection, key, values):
        stamp = now()
        changes = {"$set": {**values, "updated_at": stamp},
                   "$setOnInsert": {"created_at": stamp}}
        try:
            return self.db[collection].find_one_and_update(
                key, changes, upsert=True, return_document=ReturnDocument.AFTER
            )
        except DuplicateKeyError:
            return self.db[collection].find_one_and_update(
                key, changes, return_document=ReturnDocument.AFTER
            )

    def touch(self, collection, key, maximum, values=None):
        uid = key["user_id"]
        self.upsert(collection, key, values or {})
        stale = list(self.db[collection].find({"user_id": uid}, {"_id": 1})
                     .sort([("updated_at", -1), ("_id", -1)]).skip(maximum))
        if stale:
            self.db[collection].delete_many(
                {"user_id": uid, "_id": {"$in": [doc["_id"] for doc in stale]}}
            )

    def delete_account(self, uid, version):
        # Disable access before removing dependent data, then remove the account.
        account = self.db.users.update_one(
            {"_id": uid, "session_version": version}, {"$set": {"is_active": False}}
        )
        if not account.matched_count:
            return False
        for name in PERSONAL:
            self.db[name].delete_many({"user_id": uid})
        self.db.users.delete_one({"_id": uid, "is_active": False})
        return True
