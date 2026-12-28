"""Synchronous scoped memory. Only the operator owns the bus and its trusted backend."""

from contextlib import closing, contextmanager
import os
from pathlib import Path
import re
import sqlite3
from threading import Lock

from .cache import FactCache, MAX_BYTES


_CAPACITY = 4096
_NAME = re.compile(r"[a-z][a-z0-9_.-]{0,47}")
_KINDS = ("fact", "request", "reply")
_MAX = 2**63 - 1


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _name(value):
    _check(type(value) is str and _NAME.fullmatch(value), "Invalid memory name")
    return value


def _names(values, limit):
    _check(type(values) in (list, tuple) and len(values) <= limit, "Invalid name list")
    result = [_name(v) for v in values]
    _check(len(set(result)) == len(result), "Duplicate name")
    return result


def _kind(value):
    _check(type(value) is str and value in _KINDS, "Invalid memory kind")
    return value


def _text(value):
    _check(
        type(value) is str
        and len(value) <= 4096
        and value.strip()
        and len(value.encode("utf-8")) <= 4096,
        "Expected nonblank text up to 4096 UTF-8 bytes",
    )
    return value


def _replacement(kind, key):
    _check(
        key is None or (kind == "fact" and type(key) is int and 1 <= key <= _MAX),
        "Expected a positive fact ID",
    )
    return key


def _copy(row, scope, kind):
    _check(
        type(row) is dict
        and set(row) == {"id", "source", "scope", "text", "tags", "kind", "replaces"}
        and type(row["id"]) is int
        and 1 <= row["id"] <= _MAX
        and _name(row["scope"]) == scope
        and _kind(row["kind"]) == kind,
        "Invalid storage response",
    )
    return dict(
        id=row["id"],
        source=_name(row["source"]),
        scope=scope,
        text=_text(row["text"]),
        tags=_names(row["tags"], 16),
        kind=kind,
        replaces=_replacement(kind, row["replaces"]),
    )


class _Port:
    __slots__ = ("__bus",)

    def __init__(self, bus):
        self.__bus = bus

    def read(self, scope, *, kind="fact", limit=128):
        return self.__bus._read(self, scope, kind, limit)

    def publish(self, scope, text, *, tags=(), kind="fact", replaces=None):
        return self.__bus._publish(self, scope, text, tags, kind, replaces)


class MemoryBus:
    """Pass a bound port to each module. Storage, grants and source identity stay operator-owned."""

    def __init__(self, store=None, *, cache_bytes=None):
        self._store = RamStore() if store is None else store
        _check(
            all(
                callable(getattr(self._store, k, None))
                for k in ("read", "publish", "stats", "close")
            ),
            "Invalid storage protocol",
        )
        if cache_bytes is None:
            cache_bytes = 0
        _check(type(cache_bytes) is int and 0 <= cache_bytes <= MAX_BYTES, "Invalid cache capacity")
        self._cache = FactCache(cache_bytes if type(self._store) in (RamStore, SQLiteStore) else 0)
        self._lock = Lock()
        self._grants = {}
        self._closed = False

    def _open(self):
        if self._closed:
            raise RuntimeError("Memory bus closed")

    def connect(self, module, *, read=(), write=()):
        with self._lock:
            self._open()
            _name(module)
            _check(
                len(self._grants) < 256 and all(g[0] != module for g in self._grants.values()),
                "Duplicate module or connection limit",
            )
            port = _Port(self)
            self._grants[port] = (module, frozenset(_names(read, 64)), frozenset(_names(write, 64)))
            return port

    def _authorize(self, port, scope, access):
        self._open()
        _name(scope)
        grant = self._grants.get(port)
        if grant is None or scope not in grant[access]:
            raise PermissionError("Memory scope not granted")
        return grant[0]

    def _read(self, port, scope, kind, limit):
        with self._lock:
            self._authorize(port, scope, 1)
            _kind(kind)
            _check(type(limit) is int and 1 <= limit <= 1024, "Invalid read limit")
            cached = kind == "fact" and self._cache.capacity > 0
            if cached:
                page = self._cache.get(scope, limit, self._store._version())
                if page is not None:
                    return page
            rows = self._store.read(scope, kind, limit)
            _check(type(rows) is list and len(rows) <= limit, "Invalid storage result")
            result = [_copy(row, scope, kind) for row in rows]
            _check(
                all(a["id"] < b["id"] for a, b in zip(result, result[1:])),
                "Unordered storage result",
            )
            if cached:
                self._cache.put(scope, limit, result)
            return result

    def _publish(self, port, scope, text, tags, kind, replaces):
        with self._lock:
            source = self._authorize(port, scope, 2)
            _kind(kind)
            tags = _names(tags, 16)
            _text(text)
            _replacement(kind, replaces)
            result = self._store.publish(source, scope, text, tags.copy(), kind, replaces)
            if self._cache.capacity and kind == "fact":
                # A SQLite connection does not see its own writes in PRAGMA data_version.
                own = self._store._version() if type(self._store) is RamStore else None
                self._cache.invalidate(scope, own)
            row = _copy(result, scope, kind)
            _check(
                row["source"] == source
                and row["text"] == text
                and row["tags"] == tags
                and (replaces is None or replaces == row["replaces"]),
                "Invalid stored publication",
            )
            return row

    def stats(self):
        with self._lock:
            self._open()
            records, active = self._store.stats()
            _check(
                type(records) is int
                and type(active) is int
                and 0 <= active <= records <= _CAPACITY,
                "Invalid journal statistics",
            )
            return dict(
                modules=len(self._grants), records=records, active=active, capacity=_CAPACITY
            )

    def cache_stats(self):
        with self._lock:
            self._open()
            return self._cache.stats()

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                self._grants.clear()
                self._cache.clear()
                self._store.close()


def _target(row, source, scope):
    if row is None or row["source"] != source or row["scope"] != scope or row["kind"] != "fact":
        raise PermissionError("Fact unavailable for replacement")


def _space(n):
    if n >= _CAPACITY:
        raise RuntimeError("Memory journal full")


class RamStore:
    """Single-owner in-memory backend. Retired rows remain in the append-only journal."""

    def __init__(self):
        self._journal = []
        self._active = {}
        self._latest = {}
        self._retired = set()
        self._generation = 0

    def _version(self):
        return self._generation

    def publish(self, source, scope, text, tags, kind, replaces):
        key = (source, scope)
        if replaces is not None:
            old = (
                self._journal[replaces - 1]
                if replaces <= len(self._journal) and replaces not in self._retired
                else None
            )
            _target(old, source, scope)
        elif kind == "fact":
            old = self._latest.get(key)
            if old and old["text"] == text and old["tags"] == tags:
                return old
        _space(len(self._journal))
        row = dict(
            id=len(self._journal) + 1,
            source=source,
            scope=scope,
            text=text,
            tags=tags,
            kind=kind,
            replaces=replaces,
        )
        stream = self._active.setdefault((scope, kind), {})
        self._journal.append(row)
        if replaces is not None:
            self._retired.add(replaces)
            del stream[replaces]
        stream[row["id"]] = row
        if kind == "fact":
            self._latest[key] = row
            self._generation += 1
        return row

    def read(self, scope, kind, limit):
        stream = self._active.get((scope, kind), {})
        return list(stream.values())[-limit:]

    def stats(self):
        n = len(self._journal)
        return n, n - len(self._retired)

    def close(self):
        self._journal.clear()
        self._active.clear()
        self._latest.clear()
        self._retired.clear()


_APP_ID = 0x55433234
_SCHEMA = (
    "CREATE TABLE journal (id INTEGER PRIMARY KEY, source TEXT NOT NULL, scope TEXT NOT NULL, "
    "body TEXT NOT NULL, tags TEXT NOT NULL, kind TEXT NOT NULL, replaces INTEGER REFERENCES journal(id)) STRICT",
    "CREATE UNIQUE INDEX retired ON journal(replaces)",
    "CREATE INDEX stream ON journal(scope,kind,id)",
    "CREATE INDEX recent ON journal(scope,source,kind,id)",
)
_ACTIVE = "NOT EXISTS (SELECT 1 FROM journal AS n WHERE n.replaces=j.id)"
_SELECT = "SELECT j.id,j.source,j.scope,j.body,j.tags,j.kind,j.replaces FROM journal AS j WHERE "


def _verify(db):
    _check(
        db.execute("PRAGMA application_id").fetchone() == (_APP_ID,)
        and db.execute("PRAGMA user_version").fetchone() == (1,)
        and db.execute("SELECT count(*) FROM sqlite_schema").fetchone() == (len(_SCHEMA),)
        and {x[0] for x in db.execute("SELECT sql FROM sqlite_schema")} == set(_SCHEMA),
        "Expected an existing journal",
    )
    active = {}
    for index, raw in enumerate(db.execute(_SELECT + "1 ORDER BY j.id"), 1):
        row = _unpack(raw)
        _check(index <= _CAPACITY and row["id"] == index, "Invalid journal sequence")
        _copy(row, row["scope"], row["kind"])
        if row["replaces"] is not None:
            _check(
                active.pop(row["replaces"], None) == (row["source"], row["scope"]),
                "Invalid replacement chain",
            )
        if row["kind"] == "fact":
            active[index] = (row["source"], row["scope"])


def _connect(path, mode):
    db = sqlite3.connect(
        path.as_uri() + "?mode=" + mode,
        uri=True,
        isolation_level=None,
        timeout=0.25,
        check_same_thread=False,
    )
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8192)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        return db
    except Exception:
        db.close()
        raise


def _open_db(path):
    _check(
        isinstance(path, (str, os.PathLike)) and str(path) not in ("", ":memory:"),
        "Expected a local path",
    )
    file = Path(path).absolute()
    _check(
        not str(file).startswith(("\\\\", "//")) and not file.is_symlink(),
        "Expected local database file",
    )
    if file.exists():
        _check(file.is_file(), "Expected local database file")
        with closing(_connect(file, "ro")) as probe:
            _verify(probe)
        db = _connect(file, "rw")
        fresh = False
    else:
        # Reserve the name exclusively so setup cannot initialize a pre-existing foreign file.
        with file.open("xb"):
            pass
        db = _connect(file, "rw")
        fresh = True
    try:
        if fresh:
            db.execute("BEGIN IMMEDIATE")
            db.execute("PRAGMA application_id=" + str(_APP_ID))
            db.execute("PRAGMA user_version=1")
            for statement in _SCHEMA:
                db.execute(statement)
            db.commit()
        _verify(db)
        return db
    except Exception:
        db.close()
        raise


def _unpack(record):
    if record is None:
        return None
    i, source, scope, text, tags, kind, replaces = record
    return dict(
        id=i,
        source=source,
        scope=scope,
        text=text,
        tags=tags.split(",") if tags else [],
        kind=kind,
        replaces=replaces,
    )


class SQLiteStore:
    """Single-owner local file. One immediate transaction covers all checks and the append."""

    def __init__(self, path):
        try:
            self._db = _open_db(path)
        except (OSError, sqlite3.Error) as e:
            raise ValueError("Cannot open memory journal") from e

    @contextmanager
    def _operation(self, write=False):
        try:
            with self._db as db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        except sqlite3.Error as e:
            raise RuntimeError("Memory storage unavailable") from e

    def _version(self):
        with self._operation() as db:
            return db.execute("PRAGMA data_version").fetchone()[0]

    def publish(self, source, scope, text, tags, kind, replaces):
        with self._operation(True) as db:
            if replaces is not None:
                row = db.execute(_SELECT + "j.id=? AND " + _ACTIVE, (replaces,)).fetchone()
                _target(_unpack(row), source, scope)
            elif kind == "fact":
                row = db.execute(
                    _SELECT
                    + "j.scope=? AND j.source=? AND j.kind=? AND "
                    + _ACTIVE
                    + " ORDER BY j.id DESC LIMIT 1",
                    (scope, source, kind),
                ).fetchone()
                old = _unpack(row)
                if old and old["text"] == text and old["tags"] == tags:
                    return old
            _space(db.execute("SELECT count(*) FROM journal").fetchone()[0])
            cursor = db.execute(
                "INSERT INTO journal(source,scope,body,tags,kind,replaces) VALUES(?,?,?,?,?,?)",
                (source, scope, text, ",".join(tags), kind, replaces),
            )
            return dict(
                id=cursor.lastrowid,
                source=source,
                scope=scope,
                text=text,
                tags=tags,
                kind=kind,
                replaces=replaces,
            )

    def read(self, scope, kind, limit):
        with self._operation() as db:
            rows = db.execute(
                _SELECT + "j.scope=? AND j.kind=? AND " + _ACTIVE + " ORDER BY j.id DESC LIMIT ?",
                (scope, kind, limit),
            ).fetchall()
            return [_unpack(row) for row in reversed(rows)]

    def stats(self):
        with self._operation() as db:
            return db.execute("SELECT count(*),count(*)-count(replaces) FROM journal").fetchone()

    def close(self):
        self._db.close()
