"""One writer per vault. Only encrypted records and opaque lookup keys reach disk."""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .domain import Fault, require, timestamp, validate_claim

SCHEMA = 1
LIMIT = 256


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def seal(key, aad, record):
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(key).encrypt(nonce, encode(record), aad)


def open_record(key, aad, blob):
    require(key is not None, "key_missing")
    try:
        raw = AESGCM(key).decrypt(blob[:12], blob[12:], aad)
        return json.loads(raw)
    except (InvalidTag, ValueError, TypeError) as exc:
        raise Fault("integrity_failure") from exc


def private_file(path):
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    info = os.fstat(fd)
    if not (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and info.st_nlink == 1
        and info.st_mode & 0o077 == 0
    ):
        os.close(fd)
        raise Fault("unsafe_storage")
    return fd


class Vault:
    def __init__(self, keys, root=None, clock=timestamp, checkpoint=None):
        self.keys = keys
        self.root = Path(root) if root is not None else None
        self.clock = clock
        self.checkpoint = checkpoint or (lambda _: None)
        self.owner = os.getuid()

    @contextmanager
    def session(self):
        fd = None
        db = None
        try:
            path = ":memory:"
            if self.root is not None:
                self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
                info = self.root.lstat()
                require(
                    stat.S_ISDIR(info.st_mode)
                    and info.st_uid == self.owner
                    and not info.st_mode & 0o077,
                    "unsafe_storage",
                )
                fd = private_file(self.root / "lab.lock")
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise Fault("busy") from exc
                path = self.root / "vault.sqlite"
                os.close(private_file(path))
            db = sqlite3.connect(path, isolation_level=None)
            self.db = db
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA max_page_count=4096")
            self._initialize()
            self.recover()
            yield self
        except sqlite3.Error as exc:
            raise Fault("storage_error") from exc
        finally:
            if db is not None:
                db.close()
            if fd is not None:
                os.close(fd)

    def _initialize(self):
        db = self.db
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            require(not db.execute("SELECT name FROM sqlite_master").fetchone(), "invalid_schema")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE meta(owner INTEGER, namespace TEXT, last_seen INTEGER)")
            db.execute(
                "CREATE TABLE profiles(slot TEXT PRIMARY KEY, key_id TEXT UNIQUE, "
                "expires INTEGER, state TEXT, ciphertext BLOB)"
            )
            db.execute(
                "INSERT INTO meta VALUES(?,?,?)", (self.owner, secrets.token_hex(16), self.clock())
            )
            db.execute(f"PRAGMA user_version={SCHEMA}")
            db.execute("COMMIT")
        require(version in (0, SCHEMA), "invalid_schema")
        meta = db.execute("SELECT owner,namespace,last_seen FROM meta").fetchall()
        require(len(meta) == 1, "invalid_schema")
        owner, self.namespace, last = meta[0]
        require(owner == self.owner, "wrong_owner")
        require(self.clock() >= last, "clock_rollback")
        db.execute("UPDATE meta SET last_seen=?", (self.clock(),))

    def slot(self, claim):
        validate_claim(claim)
        return hashlib.sha256(encode([self.namespace, self.owner, claim])).hexdigest()

    def aad(self, slot, key_id, expires):
        return encode([SCHEMA, self.owner, self.namespace, slot, key_id, expires])

    def recover(self):
        rows = self.db.execute(
            "SELECT slot,key_id FROM profiles WHERE state!='active' OR expires<=?", (self.clock(),)
        ).fetchall()
        for slot, key_id in rows:
            self._retire(slot, key_id)

    def _retire(self, slot, key_id):
        self.db.execute("UPDATE profiles SET state='deleting' WHERE slot=?", (slot,))
        self.checkpoint("deleting")
        self.keys.delete(key_id)
        require(self.keys.get(key_id) is None, "key_retirement_failed")
        self.checkpoint("retired")
        self.db.execute("DELETE FROM profiles WHERE slot=?", (slot,))

    def erase(self, claim):
        slot = self.slot(claim)
        row = self.db.execute("SELECT key_id FROM profiles WHERE slot=?", (slot,)).fetchone()
        require(row, "unknown_claim")
        self._retire(slot, row[0])

    def available(self, claim):
        require(
            not self.db.execute(
                "SELECT 1 FROM profiles WHERE slot=?", (self.slot(claim),)
            ).fetchone(),
            "duplicate_claim",
        )
        require(
            self.db.execute("SELECT count(*) FROM profiles").fetchone()[0] < LIMIT, "vault_full"
        )

    def create(self, claim, record):
        self.available(claim)
        slot, key_id = self.slot(claim), secrets.token_hex(32)
        expires = record["expires"]
        require(expires > self.clock(), "expired")
        key = secrets.token_bytes(32)
        blob = seal(key, self.aad(slot, key_id, expires), record)
        self.db.execute(
            "INSERT INTO profiles VALUES(?,?,?,'pending',NULL)", (slot, key_id, expires)
        )
        try:
            self.keys.put(key_id, key)
            require(self.keys.get(key_id) == key, "key_write_failed")
            self.checkpoint("key_written")
            self.db.execute(
                "UPDATE profiles SET state='active',ciphertext=? WHERE slot=?", (blob, slot)
            )
        except Exception:
            self._retire(slot, key_id)
            raise

    def _active(self, claim):
        slot = self.slot(claim)
        row = self.db.execute(
            "SELECT key_id,expires,ciphertext FROM profiles WHERE slot=? AND state='active'",
            (slot,),
        ).fetchone()
        require(row, "unknown_claim")
        key_id, expires, blob = row
        if expires <= self.clock():
            self._retire(slot, key_id)
            raise Fault("expired")
        key = self.keys.get(key_id)
        aad = self.aad(slot, key_id, expires)
        record = open_record(key, aad, blob)
        require(record["claim"] == claim and record["expires"] == expires, "integrity_failure")
        require(
            record["accepted"] is True and record["raw_retention"] is False, "integrity_failure"
        )
        return slot, key, aad, record

    def read(self, claim):
        return self._active(claim)[3]

    def update_counts(self, claim, outcome):
        slot, key, aad, record = self._active(claim)
        require(record["evaluate"], "evaluation_denied")
        record["counts"][outcome] += 1
        self.db.execute(
            "UPDATE profiles SET ciphertext=? WHERE slot=?", (seal(key, aad, record), slot)
        )
