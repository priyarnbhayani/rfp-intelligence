"""Opt-in single-reviewer archive. One private deployment per reviewer."""
import os
import hashlib
import hmac
import secrets


def password_hash(password, salt=None):
    if len(password) < 14:
        raise ValueError("Use a unique passphrase of at least 14 characters.")
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**17, r=8,
                            p=1, maxmem=256 * 1024**2)
    return salt + "." + digest.hex()


def authenticate(password):
    expected = os.environ.get("RFP_ARCHIVE_HASH", "")
    return bool(expected and len(password) >= 14 and
                hmac.compare_digest(password_hash(password, expected.split(".")[0]), expected))


def archive(action, record=None):
    """Called only after UI authentication. Never store provider secrets or model clients."""
    from pymongo import MongoClient
    owner = os.environ["RFP_ARCHIVE_OWNER"]
    with MongoClient(os.environ["RFP_MONGO_URI"], tls=True, serverSelectionTimeoutMS=5000) as client:
        records = client.rfp_review.documents
        if action == "list":
            return list(records.find({"owner": owner}, {"name": 1, "id": 1}))
        key = {"owner": owner, "id": record["id"]}
        if action == "save":
            records.replace_one(key, {**record, **key}, upsert=True)
        elif action == "restore":
            return records.find_one(key)
        elif action == "delete":
            records.delete_one(key)


if __name__ == "__main__":
    from getpass import getpass
    print(password_hash(getpass("New archive passphrase: ")))
