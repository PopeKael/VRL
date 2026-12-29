"""Catalogue operations. Source files are opened read-only."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import base64
import binascii
import io
import json
import os
from pathlib import Path
import sqlite3
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError
from operation_state import BatchActivity
from . import metadata
from .characters import CharacterProfiles

_thumbnails = BatchActivity('vrl', 'VRL thumbnails', 'Generating thumbnails')

CATEGORIES = ("characters", "environments", "objects", "costumes", "poses", "visual styles")
KINDS = ("photograph", "generated", "production")
ORIGINS = ("photograph", "generated", "other")
PURPOSES = ("unspecified", "reference", "production", "other")
MAX_BYTES = 24 * 1024 * 1024
FORMATS = {"PNG": ("image/png", ".png"), "JPEG": ("image/jpeg", ".jpg"), "WEBP": ("image/webp", ".webp")}


def now():
    return datetime.now(timezone.utc).isoformat()


def uid():
    return str(uuid.uuid4())


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class Conflict(ValueError):
    def __init__(self, message, asset_id=None):
        super().__init__(message)
        self.asset_id = asset_id


def inspect_image(data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Image must be between 1 byte and 24 MiB.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in FORMATS or image.width * image.height > 40_000_000:
                raise ValueError("Use PNG, JPEG or WebP up to 40 megapixels.")
            fmt, size = image.format, image.size
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid image.") from exc
    return FORMATS[fmt], size


SCHEMA = """
CREATE TABLE IF NOT EXISTS assets(
 id TEXT PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
 title TEXT NOT NULL, description TEXT NOT NULL, tags TEXT NOT NULL,
 provenance TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0,
 root TEXT, relative_path TEXT NOT NULL, mime TEXT NOT NULL,
 width INTEGER NOT NULL, height INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS refs(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
 description TEXT NOT NULL, tags TEXT NOT NULL, master_id TEXT REFERENCES assets(id),
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS versions(
 ref_id TEXT NOT NULL REFERENCES refs(id), asset_id TEXT NOT NULL REFERENCES assets(id),
 ordinal INTEGER NOT NULL, created_at TEXT NOT NULL,
 PRIMARY KEY(ref_id, asset_id), UNIQUE(ref_id, ordinal)
);
CREATE TABLE IF NOT EXISTS events(
 seq INTEGER PRIMARY KEY AUTOINCREMENT, entity TEXT NOT NULL, entity_id TEXT NOT NULL,
 action TEXT NOT NULL, snapshot TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


class Library(CharacterProfiles):
    def __init__(self, data_dir, roots=None, storage_dir=None):
        self.data = Path(data_dir).resolve()
        self.data.mkdir(parents=True, exist_ok=True)
        self.blobs = self.data / "assets"
        self.roots = {str(k): Path(v).resolve() for k, v in (roots or {}).items()}
        if any(not k or not p.is_dir() for k, p in self.roots.items()):
            raise ValueError("Every named source root must exist.")
        self.db = self.data / "catalogue.sqlite3"
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1, 2):
                raise ValueError("Unsupported catalogue version.")
            db.executescript(SCHEMA)
            if version < 2:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] < 2:
                    db.execute("ALTER TABLE assets ADD COLUMN origin TEXT NOT NULL DEFAULT 'other'")
                    db.execute("ALTER TABLE assets ADD COLUMN purpose TEXT NOT NULL DEFAULT 'unspecified'")
                    db.execute("ALTER TABLE assets ADD COLUMN source_metadata TEXT NOT NULL DEFAULT '{}'")
                    db.execute("UPDATE assets SET origin=kind WHERE kind IN ('photograph','generated')")
                    db.execute("UPDATE assets SET purpose='production' WHERE kind='production'")
                    db.execute("PRAGMA user_version=2")
            db.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            saved = db.execute("SELECT value FROM settings WHERE key='managed_storage'").fetchone()
            previous = Path(saved[0]) if saved else self.data / "assets"
            configured = Path(storage_dir).expanduser().resolve() if storage_dir else previous
            if configured != previous:
                # An existing library may only switch to a pre-copied, verified store.
                for row in db.execute("SELECT relative_path,sha256 FROM assets WHERE root IS NULL"):
                    candidate = configured / row["relative_path"]
                    if not candidate.is_file() or hashlib.sha256(candidate.read_bytes()).hexdigest() != row["sha256"]:
                        raise ValueError("Managed storage change requires verified copies of existing assets.")
            configured.mkdir(parents=True, exist_ok=True)
            self.blobs = configured
            db.execute("INSERT OR REPLACE INTO settings VALUES('managed_storage',?)", (str(configured),))
        self.init_characters()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def event(db, entity, ident, action, snapshot):
        db.execute("INSERT INTO events(entity,entity_id,action,snapshot,created_at) VALUES(?,?,?,?,?)",
                   (entity, ident, action, encode(snapshot), now()))

    @staticmethod
    def unpack(row):
        if row is None:
            raise KeyError("Record not found.")
        item = dict(row)
        for key in ("tags", "provenance", "snapshot", "source_metadata"):
            if key in item:
                item[key] = json.loads(item[key])
        if "approved" in item:
            item["approved"] = bool(item["approved"])
        return item

    def source_path(self, root, relative):
        base = self.blobs if root is None else self.roots.get(root)
        if base is None:
            raise ValueError("Unknown source root.")
        rel = Path(relative)
        if rel.is_absolute() or rel.drive:
            raise ValueError("Use a path relative to the named root.")
        path = (base / rel).resolve()
        if not path.is_relative_to(base.resolve()) or not path.is_file():
            raise ValueError("Source file is outside its root or unavailable.")
        return path

    def prepare(self, fields, data=None):
        root, relative = None, ""
        sidecars = []
        filename = str(fields.get("filename") or fields.get("title") or "image")
        directory = str(fields.get("directory") or "")
        if data is None:
            root = fields.get("root")
            if not isinstance(root, str) or root not in self.roots:
                raise ValueError("Choose a configured source root.")
            path = self.source_path(root, str(fields.get("path") or ""))
            if path.stat().st_size > MAX_BYTES:
                raise ValueError("Image exceeds 24 MiB.")
            data = path.read_bytes()
            relative = path.relative_to(self.roots[root]).as_posix()
            filename, directory = path.name, str(Path(relative).parent)
            candidates = [path.with_suffix(ext) for ext in metadata.SIDECAR_EXTENSIONS]
            candidates += [Path(str(path) + ".json")]
            for candidate in candidates:
                resolved = candidate.resolve()
                if resolved.is_relative_to(self.roots[root]) and resolved.is_file():
                    if resolved.stat().st_size > metadata.MAX_SIDECAR:
                        continue
                    sidecars.append(metadata.parse_sidecar(candidate.name, resolved.read_bytes()))
        else:
            supplied = fields.get("sidecars", [])
            if not isinstance(supplied, list) or len(supplied) > 4:
                raise ValueError("Select up to four sidecars.")
            for entry in supplied:
                try:
                    raw = base64.b64decode(entry["data"], validate=True)
                    sidecars.append(metadata.parse_sidecar(entry["name"], raw))
                except (KeyError, TypeError, binascii.Error) as exc:
                    raise ValueError("Invalid sidecar.") from exc
        (mime, ext), (width, height) = inspect_image(data)
        inspection = metadata.inspect(data, filename, sidecars, directory)
        return data, root, relative, (mime, ext, width, height), inspection

    def inspect(self, fields, data=None):
        data, _, _, _, result = self.prepare(fields, data)
        result["facts"]["sha256"] = hashlib.sha256(data).hexdigest()
        with self.connect() as db:
            row = db.execute("SELECT id FROM assets WHERE sha256=?", (result["facts"]["sha256"],)).fetchone()
            result["duplicate_id"] = row["id"] if row else None
        return result

    def store_managed(self, data, digest, ext):
        """Publish verified bytes without replacing any existing managed image."""
        relative = digest + ext
        destination = self.blobs / relative
        temporary = self.blobs / (uid() + ".partial")
        try:
            with temporary.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != digest:
                raise Conflict("Managed copy failed verification.")
            try:
                if os.name == "nt":
                    os.rename(temporary, destination)
                else:
                    os.link(temporary, destination)
            except FileExistsError:
                if hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
                    raise Conflict("Managed file has changed.")
        finally:
            temporary.unlink(missing_ok=True)
        return relative

    def register(self, fields, data=None):
        legacy = fields.get("kind")
        origin = fields.get("origin", legacy if legacy in ("photograph", "generated") else "other")
        purpose = fields.get("purpose", "production" if legacy == "production" else "unspecified")
        if origin not in ORIGINS or purpose not in PURPOSES or (legacy is not None and legacy not in KINDS):
            raise ValueError("Choose a valid origin and purpose.")
        kind = origin if origin in ("photograph", "generated") else "production"
        title = str(fields.get("title") or "").strip()[:200]
        if not title:
            raise ValueError("Title is required.")
        tags = clean_tags(fields.get("tags", []))
        provenance = fields.get("provenance", {})
        if not isinstance(provenance, dict) or len(encode(provenance)) > 100000:
            raise ValueError("Provenance must be a small JSON object.")
        approved = fields.get("approved", False)
        if not isinstance(approved, bool):
            raise ValueError("Approval must be a boolean.")
        data, root, relative, dimensions, inspection = self.prepare(fields, data)
        mime, ext, width, height = dimensions
        source_metadata = inspection["facts"]
        digest = hashlib.sha256(data).hexdigest()
        if fields.get("expected_sha256") and fields["expected_sha256"] != digest:
            raise Conflict("Source changed after inspection. Inspect it again.")
        source_metadata["sha256"] = digest
        ident = uid()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT id,root,relative_path FROM assets WHERE sha256=?", (digest,)).fetchone()
            if existing:
                if (root is None and existing["root"] is not None
                        and provenance.get("irl_asset_id") and provenance.get("sha256") == digest):
                    relative = self.store_managed(data, digest, ext)
                    self.event(db, "asset", existing["id"], "linked_source_preserved",
                               {"root": existing["root"], "path": existing["relative_path"]})
                    db.execute("UPDATE assets SET root=NULL,relative_path=? WHERE id=?",
                               (relative, existing["id"]))
                    item = self.unpack(db.execute("SELECT * FROM assets WHERE id=?", (existing["id"],)).fetchone())
                    self.event(db, "asset", existing["id"], "managed_copy_added", provenance)
                    item["managed_copy_added"] = True
                    return item
                if provenance.get('irl_asset_id') and provenance.get('sha256') == digest:
                    self.event(db, "asset", existing["id"], "import_seen", provenance)
                    db.commit()
                raise Conflict("Identical image already registered.", existing["id"])
            if root is None:
                relative = self.store_managed(data, digest, ext)
            db.execute("""INSERT INTO assets(id,sha256,kind,title,description,tags,provenance,approved,root,
                       relative_path,mime,width,height,created_at,origin,purpose,source_metadata)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (ident, digest, kind, title, str(fields.get("description") or "")[:4000],
                        encode(tags), encode(provenance), int(approved), root, relative, mime, width, height, now(),
                        origin, purpose, encode(source_metadata)))
            item = self.unpack(db.execute("SELECT * FROM assets WHERE id=?", (ident,)).fetchone())
            self.event(db, "asset", ident, "registered", item)
            return item

    def asset(self, ident):
        with self.connect() as db:
            return self.unpack(db.execute("SELECT * FROM assets WHERE id=?", (ident,)).fetchone())

    def content(self, ident):
        item = self.asset(ident)
        path = self.source_path(item["root"], item["relative_path"])
        if path.stat().st_size > MAX_BYTES:
            raise Conflict("Source has changed.")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise Conflict("Source has changed since registration.")
        return item, data

    def thumbnail(self, ident):
        item = self.asset(ident)
        path = self.source_path(item["root"], item["relative_path"])
        stat = path.stat()
        key = hashlib.sha256(f'{item["sha256"]}:{stat.st_size}:{stat.st_mtime_ns}:360-v1'.encode()).hexdigest()
        cache = self.data / "thumbnails"
        cache.mkdir(exist_ok=True)
        destination = cache / (key + ".jpg")
        if destination.is_file():
            return destination.read_bytes()
        with _thumbnails.work():
            _, data = self.content(ident)
            with Image.open(io.BytesIO(data)) as im:
                im = ImageOps.exif_transpose(im)
                im.thumbnail((360, 260))
                out = io.BytesIO()
                im.convert("RGB").save(out, format="JPEG", quality=82)
                preview = out.getvalue()
            temporary = cache / (str(uuid.uuid4()) + ".tmp")
            try:
                temporary.write_bytes(preview)
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
            return preview

    def assets(self, query="", kind="", approved=None, category="", offset=0, limit=60, origin="", purpose=""):
        with self.connect() as db:
            rows = [self.unpack(r) for r in db.execute("SELECT * FROM assets ORDER BY created_at DESC")]
            links = {}
            for r in db.execute("SELECT v.asset_id,r.id,r.name,r.category FROM versions v JOIN refs r ON r.id=v.ref_id"):
                links.setdefault(r["asset_id"], []).append(dict(r))
        result = []
        for item in rows:
            item["references"] = links.get(item["id"], [])
            haystack = encode([item["title"], item["description"], item["tags"], item["origin"], item["purpose"], item["references"]]).casefold()
            if query.casefold() not in haystack or kind and item["kind"] != kind:
                continue
            if origin and item["origin"] != origin or purpose and item["purpose"] != purpose:
                continue
            if approved is not None and item["approved"] != approved:
                continue
            if category and not any(r["category"] == category for r in item["references"]):
                continue
            result.append(item)
        return {"items": result[offset:offset+limit], "total": len(result)}

    def update_asset(self, ident, fields):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            item = self.unpack(db.execute("SELECT * FROM assets WHERE id=?", (ident,)).fetchone())
            title = str(fields.get("title", item["title"])).strip()[:200]
            if not title:
                raise ValueError("Title is required.")
            tags = clean_tags(fields.get("tags", item["tags"]))
            approved = fields.get("approved", item["approved"])
            if not isinstance(approved, bool):
                raise ValueError("Approval must be a boolean.")
            if not approved and db.execute("SELECT 1 FROM refs WHERE master_id=?", (ident,)).fetchone():
                raise Conflict("Choose another master before removing approval.")
            origin, purpose = fields.get("origin", item["origin"]), fields.get("purpose", item["purpose"])
            provenance = fields.get("provenance", item["provenance"])
            if origin not in ORIGINS or purpose not in PURPOSES or not isinstance(provenance, dict) or len(encode(provenance)) > 100000:
                raise ValueError("Invalid origin, purpose or provenance.")
            kind = origin if origin in ("photograph", "generated") else "production"
            db.execute("UPDATE assets SET title=?,description=?,tags=?,approved=?,origin=?,purpose=?,kind=?,provenance=? WHERE id=?",
                       (title, str(fields.get("description", item["description"]))[:4000], encode(tags), int(approved),
                        origin, purpose, kind, encode(provenance), ident))
            item = self.unpack(db.execute("SELECT * FROM assets WHERE id=?", (ident,)).fetchone())
            self.event(db, "asset", ident, "updated", item)
            return item

    def references(self):
        with self.connect() as db:
            refs = [self.unpack(r) for r in db.execute("SELECT * FROM refs ORDER BY name")]
            for ref in refs:
                ref["versions"] = [dict(r) for r in db.execute(
                    "SELECT * FROM versions WHERE ref_id=? ORDER BY ordinal", (ref["id"],))]
            return refs

    def save_reference(self, fields, ident=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            # Image-first creation adopts an existing same-name character
            # identity. The transaction also serializes simultaneous creations.
            if ident is None and fields.get("category") == "characters":
                matches = self.character_identity_matches(db, str(fields.get("name", "")))
                if len(matches) > 1:
                    raise ValueError("Multiple character identities match. Select the existing identity explicitly.")
                if matches:
                    ident = matches[0]
            old = self.unpack(db.execute("SELECT * FROM refs WHERE id=?", (ident,)).fetchone()) if ident else {}
            name = str(fields.get("name", old.get("name", ""))).strip()[:200]
            category = fields.get("category", old.get("category"))
            if not name or category not in CATEGORIES:
                raise ValueError("Name and valid category are required.")
            tags = clean_tags(fields.get("tags", old.get("tags", [])))
            desc = str(fields.get("description", old.get("description", "")))[:4000]
            master = fields.get("master_id", old.get("master_id"))
            ident = ident or uid()
            is_character = db.execute("SELECT 1 FROM character_profiles WHERE ref_id=?", (ident,)).fetchone()
            if category == "characters" and any(i != ident for i in self.character_identity_matches(db, name)):
                raise ValueError("A character identity with this name already exists. Select it instead.")
            if is_character and category != "characters":
                raise ValueError("Character identities must remain in the characters category.")
            if is_character and db.execute("""SELECT 1 FROM character_profiles p JOIN refs r ON r.id=p.ref_id
                    WHERE lower(r.name)=lower(?) AND r.id<>?""", (name, ident)).fetchone():
                raise ValueError("A character with this name already exists.")
            if old:
                db.execute("UPDATE refs SET name=?,category=?,description=?,tags=? WHERE id=?",
                           (name, category, desc, encode(tags), ident))
            else:
                db.execute("INSERT INTO refs VALUES(?,?,?,?,?,?,?)", (ident, name, category, desc, encode(tags), None, now()))
            for aid in fields.get("asset_ids", []):
                if not db.execute("SELECT 1 FROM assets WHERE id=?", (aid,)).fetchone():
                    raise ValueError("Unknown asset.")
                if category == "characters":
                    self.preserve_linked_character_source(db, aid)
                n = db.execute("SELECT COALESCE(MAX(ordinal),0)+1 FROM versions WHERE ref_id=?", (ident,)).fetchone()[0]
                db.execute("INSERT OR IGNORE INTO versions VALUES(?,?,?,?)", (ident, aid, n, now()))
            if master:
                if not db.execute("SELECT 1 FROM versions v JOIN assets a ON a.id=v.asset_id WHERE v.ref_id=? AND a.id=? AND a.approved=1",
                                  (ident, master)).fetchone():
                    raise ValueError("Master must be an approved version of this reference.")
                if category == "characters":
                    self.preserve_linked_character_source(db, master)
            db.execute("UPDATE refs SET master_id=? WHERE id=?", (master, ident))
            profile_created = category == "characters" and self.ensure_character_profile(db, ident)
            item = self.unpack(db.execute("SELECT * FROM refs WHERE id=?", (ident,)).fetchone())
            item["versions"] = [dict(r) for r in db.execute("SELECT * FROM versions WHERE ref_id=? ORDER BY ordinal", (ident,))]
            snapshot = dict(item, character_profile_created=True) if profile_created else item
            self.event(db, "reference", ident, "updated" if old else "created", snapshot)
            return item

    def history(self, ident):
        with self.connect() as db:
            return [self.unpack(r) for r in db.execute("SELECT * FROM events WHERE entity_id=? ORDER BY seq", (ident,))]


def clean_tags(tags):
    if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
        raise ValueError("Tags must be a list of strings.")
    return list(dict.fromkeys(t.strip()[:80] for t in tags[:50] if t.strip()))
