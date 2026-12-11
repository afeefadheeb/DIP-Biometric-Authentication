"""Local-key template storage, with legacy password vault support."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import base64
import json
import os
import re
import sqlite3
from threading import Lock
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
import numpy as np
from .config import ROOT

CONSENT_VERSION = "palmtrace-consent-v1"
_LOCAL_VAULT_LOCK = Lock()


def now():
    return datetime.now(timezone.utc).isoformat()


def validate_id(user_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,31}", user_id or ""):
        raise ValueError("Use a pseudonymous ID of 3-32 letters, numbers, underscores or hyphens.")
    return user_id


class Vault:
    @classmethod
    def open_local(cls, directory):
        """No login: a persistent local key opens a separate classroom database.

        Never overwrite or attempt to decrypt the legacy password-protected vault.
        A missing key for an existing local database is an error, not a silent reset.
        """
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            directory.chmod(0o700)
        path = directory / "palmtrace-local.sqlite3"
        key_path = directory / "local-vault.key"
        with _LOCAL_VAULT_LOCK:
            if not key_path.exists():
                if path.exists():
                    raise ValueError("Local storage key is missing. Restore private/local-vault.key from your backup; existing data was not reset.")
                # Exclusive creation also prevents replacing a key from another process.
                try:
                    descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                except FileExistsError:
                    pass
                else:
                    with os.fdopen(descriptor, "wb") as handle:
                        handle.write(Fernet.generate_key())
            return cls(path, key=key_path.read_bytes())

    def __init__(self, path, password=None, *, key=None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Windows access is inherited from the local user's folder; use BitLocker/OS ACLs.
        if os.name != "nt":
            self.path.parent.chmod(0o700)
        with self.connection() as db:
            db.executescript((ROOT / "schema.sql").read_text())
            salt_row = db.execute("SELECT value FROM metadata WHERE key='salt'").fetchone()
            if salt_row is None:
                if key is None and (password is None or len(password) < 12):
                    raise ValueError("Choose a vault password of at least 12 characters.")
                salt = os.urandom(16)
            else:
                salt = salt_row[0]
            if key is None:
                if password is None:
                    raise ValueError("This legacy vault requires its original password.")
                derived = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode())
                key = base64.urlsafe_b64encode(derived)
            self.cipher = Fernet(key)
            if salt_row is None:
                db.execute("INSERT INTO metadata VALUES ('salt', ?)", (salt,))
                db.execute("INSERT INTO metadata VALUES ('verifier', ?)", (self.cipher.encrypt(b'palmtrace-vault-v1'),))
            else:
                verifier = db.execute("SELECT value FROM metadata WHERE key='verifier'").fetchone()
                try:
                    if not verifier or self.cipher.decrypt(verifier[0]) != b'palmtrace-vault-v1':
                        raise InvalidToken
                except InvalidToken as exc:
                    raise ValueError("Incorrect vault password or damaged vault.") from exc
        if os.name != "nt":
            self.path.chmod(0o600)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def enroll(self, user_id, hand, samples, template, digests, pipeline):
        validate_id(user_id)
        payload = json.dumps({"features":{k:v.tolist() for k,v in template.items()}, "digests":digests}, allow_nan=False)
        encrypted = self.cipher.encrypt(payload.encode())
        try:
            with self.connection() as db:
                db.execute("INSERT INTO users VALUES (?,?,?,?,?,?,?)", (user_id, hand, samples, now(), CONSENT_VERSION, pipeline, encrypted))
        except sqlite3.IntegrityError as exc:
            raise ValueError("That user ID is already enrolled, or enrollment metadata is invalid.") from exc

    def get(self, user_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        if row is None:
            return None
        try:
            payload = json.loads(self.cipher.decrypt(row["template"]))
            features = {k: np.asarray(v, dtype=np.float32) for k,v in payload["features"].items()}
            if set(features) != {"lines", "lbp"} or features["lines"].shape != (576,) or features["lbp"].shape != (3776,):
                raise ValueError("Invalid descriptor dimensions.")
            if not all(np.isfinite(v).all() and abs(np.linalg.norm(v)-1) < 0.001 for v in features.values()):
                raise ValueError("Invalid descriptor values.")
            return {**dict(row), "template": features, "digests":payload["digests"]}
        except (InvalidToken, ValueError, KeyError, TypeError) as exc:
            raise ValueError("Stored template is unavailable or damaged. Delete and re-enroll this ID.") from exc

    def users(self):
        with self.connection() as db:
            return [dict(r) for r in db.execute("SELECT user_id,hand,sample_count,created_at FROM users ORDER BY created_at DESC")]

    def log(self, result):
        keys = ("attempt_id","user_id","timestamp","score","threshold","outcome","reason","duration_ms")
        with self.connection() as db:
            db.execute("INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?)", tuple(result[k] for k in keys))

    def history(self, limit=1000):
        with self.connection() as db:
            return [dict(r) for r in db.execute("SELECT * FROM attempts ORDER BY timestamp DESC LIMIT ?", (limit,))]

    def delete(self, user_id):
        with self.connection() as db:
            db.execute("DELETE FROM attempts WHERE user_id=?", (user_id,))
            db.execute("DELETE FROM users WHERE user_id=?", (user_id,))

    def purge_expired(self, days):
        cutoff = (datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
        with self.connection() as db:
            db.execute("DELETE FROM attempts WHERE user_id IN (SELECT user_id FROM users WHERE created_at < ?)", (cutoff,))
            db.execute("DELETE FROM users WHERE created_at < ?", (cutoff,))
            db.execute("DELETE FROM attempts WHERE timestamp < ?", (cutoff,))
