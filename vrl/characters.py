"""Structured character profiles layered on existing VRL identities and assets."""
import json
import re
from datetime import datetime, timezone
from uuid import uuid4


def _now():
    return datetime.now(timezone.utc).isoformat()


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def _slots():
    groups = (
        ('face', 'Facial portraits', 1024, 1280, (
            ('front','Front'), ('left45','45° left'), ('right45','45° right'),
            ('left','Left profile'), ('right','Right profile'))),
        ('half', 'Half-body', 1152, 1536, (('front','Front'), ('left45','45° left'), ('right45','45° right'))),
        ('full', 'Full-body', 864, 1536, (('front','Front'), ('side','Side'), ('rear','Rear'))),
        ('expression', 'Expressions', 1024, 1280, (
            ('smile','Smiling'), ('serious','Serious'), ('surprised','Surprised'), ('singing','Singing'))),
    )
    return [dict(key=prefix+'-'+key, group=group, label=label, width=w, height=h)
            for prefix, group, w, h, entries in groups for key, label in entries]


DEFAULT_TEMPLATE = 'production-character'
SCHEMA = """
CREATE TABLE IF NOT EXISTS character_templates(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, slots TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS character_profiles(
 ref_id TEXT PRIMARY KEY REFERENCES refs(id),
 template_id TEXT NOT NULL REFERENCES character_templates(id), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS character_slots(
 ref_id TEXT NOT NULL REFERENCES character_profiles(ref_id), slot_key TEXT NOT NULL,
 asset_id TEXT NOT NULL, PRIMARY KEY(ref_id,slot_key),
 FOREIGN KEY(ref_id,asset_id) REFERENCES versions(ref_id,asset_id));
"""


def _text(value, limit=4000):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError('Invalid text value.')
    return value.strip()


def _strings(value):
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError('Expected a list of text values.')
    return list(dict.fromkeys(_text(v, 200) for v in value if v))


def _key(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', value):
        raise ValueError('Invalid template or slot key.')
    return value


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 100000:
        raise ValueError('Measurements must be positive numbers.')
    return value


def _profile_data(fields, previous=None):
    # Keep unknown extension fields on edits so future schemas can evolve safely.
    data = dict(previous or {})
    for key in ('character_type', 'body_proportions', 'distinguishing_features', 'continuity'):
        if key in fields:
            data[key] = _text(fields[key], 8000 if key=='continuity' else 4000)
    data.setdefault('character_type', 'fictional')
    _key(data['character_type'])
    if 'aliases' in fields: data['aliases'] = _strings(fields['aliases'])
    if 'height_cm' in fields:
        data['height_cm'] = None if fields['height_cm'] is None else _number(fields['height_cm'])
    if 'variants' in fields:
        variants = fields['variants']
        if not isinstance(variants, list) or len(variants)>100: raise ValueError('Invalid appearance variants.')
        if any(not isinstance(v, dict) for v in variants): raise ValueError('Invalid appearance variant.')
        data['variants'] = [dict(name=_text(v.get('name',''),200), hairstyle=_text(v.get('hairstyle',''),500),
                                 costume=_text(v.get('costume',''),500), accessories=_strings(v.get('accessories',[])),
                                 notes=_text(v.get('notes',''),2000)) for v in variants if isinstance(v,dict)]
    if 'measurements' in fields:
        values = fields['measurements']
        if not isinstance(values, dict) or len(values)>100: raise ValueError('Invalid measurements.')
        data['measurements'] = {_key(k):_number(v) for k,v in values.items()}
    if 'scale_overlay' in fields:
        overlay = fields['scale_overlay']
        if not isinstance(overlay, dict) or not isinstance(overlay.get('enabled',False), bool):
            raise ValueError('Invalid scale overlay settings.')
        data['scale_overlay'] = {'enabled':overlay.get('enabled',False),
                                 'label':_text(overlay.get('label',''),200)}
        if overlay.get('pixels_per_cm') is not None:
            data['scale_overlay']['pixels_per_cm'] = _number(overlay['pixels_per_cm'])
    if len(_json(data))>100000: raise ValueError('Character profile is too large.')
    return data


class CharacterProfiles:
    @staticmethod
    def character_identity_matches(db, name):
        # Python casefold also handles names beyond SQLite's ASCII lower().
        return [r['id'] for r in db.execute("SELECT id,name FROM refs WHERE category='characters'")
                if r['name'].strip().casefold() == name.strip().casefold()]

    def ensure_character_profile(self, db, ident):
        # Both image review and the character editor use the reference ID as
        # the profile ID. Adoption leaves versions, master and provenance intact.
        if db.execute('SELECT 1 FROM character_profiles WHERE ref_id=?',(ident,)).fetchone():
            return False
        ref = db.execute('SELECT name,category FROM refs WHERE id=?',(ident,)).fetchone()
        if not ref or ref['category'] != 'characters':
            raise ValueError('Choose a character reference identity.')
        data = _profile_data({})
        db.execute('INSERT INTO character_profiles VALUES(?,?,?)',(ident,DEFAULT_TEMPLATE,_json(data)))
        # The reference save records this creation in its own audit event.
        return True

    def preserve_linked_character_source(self, db, aid):
        # Keep the original file and its location in history while making a
        # verified independent copy for character use.
        item, data = self.content(aid)
        if item['root'] is not None:
            ext = {'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp'}[item['mime']]
            relative = self.store_managed(data,item['sha256'],ext)
            self.event(db,'asset',aid,'linked_source_preserved',dict(root=item['root'],path=item['relative_path']))
            db.execute('UPDATE assets SET root=NULL,relative_path=? WHERE id=?',(relative,aid))
        return item

    def init_characters(self):
        with self.connect() as db:
            db.executescript(SCHEMA)
            db.execute('INSERT OR IGNORE INTO character_templates VALUES(?,?,?)',
                       (DEFAULT_TEMPLATE, 'Production character · 15 references', _json(_slots())))

    def character_templates(self):
        with self.connect() as db:
            return [dict(r, slots=json.loads(r['slots'])) for r in db.execute('SELECT * FROM character_templates ORDER BY name')]

    def save_character_template(self, fields, ident=None):
        ident = _key(ident or fields.get('id'))
        name = _text(fields.get('name',''),200)
        slots = fields.get('slots')
        if not name or not isinstance(slots,list) or not 1 <= len(slots) <= 100:
            raise ValueError('A template name and slots are required.')
        cleaned, keys = [], set()
        for slot in slots:
            if not isinstance(slot, dict): raise ValueError('Invalid slot.')
            key = _key(slot.get('key'))
            if key in keys: raise ValueError('Duplicate slot key.')
            keys.add(key)
            w,h = slot.get('width'),slot.get('height')
            if any(isinstance(n,bool) or not isinstance(n,int) or not 1<=n<=16000 for n in (w,h)):
                raise ValueError('Invalid required dimensions.')
            cleaned.append(dict(key=key, group=_text(slot.get('group','References'),100),
                                label=_text(slot.get('label',''),200), width=w,height=h))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for row in db.execute('''SELECT s.slot_key FROM character_slots s JOIN character_profiles p
                                      ON p.ref_id=s.ref_id WHERE p.template_id=?''',(ident,)):
                if row[0] not in keys: raise ValueError('Template has assigned slots that would be removed.')
            db.execute('''INSERT INTO character_templates VALUES(?,?,?) ON CONFLICT(id)
                          DO UPDATE SET name=excluded.name,slots=excluded.slots''',(ident,name,_json(cleaned)))
        return dict(id=ident,name=name,slots=cleaned)

    def characters(self):
        with self.connect() as db:
            ids = [r[0] for r in db.execute('SELECT ref_id FROM character_profiles ORDER BY ref_id')]
        return [self.character(i) for i in ids]

    def character(self, ident):
        with self.connect() as db:
            row = db.execute('''SELECT p.*,r.name,r.master_id FROM character_profiles p
                                JOIN refs r ON r.id=p.ref_id WHERE p.ref_id=?''',(ident,)).fetchone()
            if not row: raise KeyError('Character not found.')
            template = db.execute('SELECT * FROM character_templates WHERE id=?',(row['template_id'],)).fetchone()
            assigned = dict(db.execute('SELECT slot_key,asset_id FROM character_slots WHERE ref_id=?',(ident,)))
            assets = [self.unpack(r) for r in db.execute('''SELECT a.* FROM versions v JOIN assets a ON a.id=v.asset_id
                                                           WHERE v.ref_id=? ORDER BY v.ordinal''',(ident,))]
        sources = []
        for a in assets:
            provenance = a.get('provenance') or {}
            sources.append({k:a[k] for k in ('id','title','width','height','origin','approved','sha256') } |
                           {'irl_asset_id':provenance.get('irl_asset_id'), 'managed':a['root'] is None})
        by_id = {a['id']:a for a in sources}
        slots = []
        for slot in json.loads(template['slots']):
            aid = assigned.get(slot['key'])
            asset = by_id.get(aid)
            fits = bool(asset and (asset['width'],asset['height'])==(slot['width'],slot['height']))
            slots.append(dict(slot, asset_id=aid, dimensions_match=fits,
                              approved=bool(asset and asset['approved'])))
        return dict(id=ident,name=row['name'],master_id=row['master_id'],template_id=row['template_id'],
                    **json.loads(row['data']), sources=sources, slots=slots,
                    complete=sum(s['dimensions_match'] for s in slots),
                    approved_count=sum(s['dimensions_match'] and s['approved'] for s in slots), total=len(slots))

    def create_character(self, fields):
        from .library import uid
        name = _text(fields.get('name',''),200)
        if not name: raise ValueError('Character name is required.')
        template = _key(fields.get('template_id',DEFAULT_TEMPLATE))
        data = _profile_data(fields)
        existing = fields.get('reference_id')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM character_templates WHERE id=?',(template,)).fetchone():
                raise ValueError('Unknown character template.')
            matches = self.character_identity_matches(db, name)
            if len(matches) > 1 or (existing and any(i != existing for i in matches)):
                raise ValueError('Multiple character identities match this name. Review the existing identities first.')
            existing = existing or (matches[0] if matches else None)
            ident = existing or uid()
            profile = None
            if existing:
                ref = db.execute('SELECT * FROM refs WHERE id=?',(existing,)).fetchone()
                if not ref or ref['category'] != 'characters':
                    raise ValueError('Choose an existing character reference.')
                profile = db.execute('SELECT * FROM character_profiles WHERE ref_id=?',(existing,)).fetchone()
                if profile:
                    # Retrying creation must not reset an existing profile. An
                    # explicit adoption with a new name retains the old alias.
                    if fields.get('reference_id') and ref['name'] != name:
                        updated = _profile_data(fields, json.loads(profile['data']))
                        updated['aliases'] = list(dict.fromkeys([*(updated.get('aliases') or []), ref['name']]))
                        db.execute('UPDATE refs SET name=? WHERE id=?',(name,ident))
                        db.execute('UPDATE character_profiles SET data=? WHERE ref_id=?',(_json(updated),ident))
                        self.event(db,'character',ident,'updated',dict(name=name,data=updated))
                elif ref['master_id']:
                    if not db.execute('SELECT 1 FROM assets WHERE id=? AND approved=1', (ref['master_id'],)).fetchone():
                        raise ValueError('Existing master must be approved.')
                    self.preserve_linked_character_source(db, ref['master_id'])
                if not profile:
                    if ref['name'] != name:
                        data['aliases'] = list(dict.fromkeys([*(data.get('aliases') or []), ref['name']]))
                    db.execute('UPDATE refs SET name=? WHERE id=?',(name,ident))
            else:
                db.execute('INSERT INTO refs VALUES(?,?,?,?,?,?,?)',(ident,name,'characters','','[]',None,_now()))
            if not profile:
                db.execute('INSERT INTO character_profiles VALUES(?,?,?)',(ident,template,_json(data)))
                self.event(db,'character',ident,'created',dict(name=name,template_id=template,data=data))
        return self.character(ident)

    def update_character(self, ident, fields):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('''SELECT p.*,r.name,r.master_id FROM character_profiles p
                                JOIN refs r ON r.id=p.ref_id WHERE p.ref_id=?''',(ident,)).fetchone()
            if not row: raise KeyError('Character not found.')
            name = _text(fields.get('name',row['name']),200)
            if not name: raise ValueError('Character name is required.')
            if any(i != ident for i in self.character_identity_matches(db, name)):
                raise ValueError('A character with this name already exists.')
            template = _key(fields.get('template_id',row['template_id']))
            t = db.execute('SELECT slots FROM character_templates WHERE id=?',(template,)).fetchone()
            if not t: raise ValueError('Unknown character template.')
            keys = {s['key'] for s in json.loads(t[0])}
            assignments = fields.get('slots')
            if assignments is not None:
                if not isinstance(assignments,dict) or any(
                        key not in keys and value is not None for key,value in assignments.items()):
                    raise ValueError('Unknown character slot.')
                for key, aid in assignments.items():
                    if aid is None:
                        db.execute('DELETE FROM character_slots WHERE ref_id=? AND slot_key=?',(ident,key))
                    else:
                        if not db.execute('''SELECT 1 FROM versions v JOIN assets a ON a.id=v.asset_id
                                WHERE v.ref_id=? AND v.asset_id=? AND a.root IS NULL''',(ident,aid)).fetchone():
                            raise ValueError('Assign an independently managed source reference.')
                        db.execute('INSERT OR REPLACE INTO character_slots VALUES(?,?,?)',(ident,key,aid))
            if any(r[0] not in keys for r in db.execute('SELECT slot_key FROM character_slots WHERE ref_id=?',(ident,))):
                raise ValueError('Clear incompatible slots before changing templates.')
            master = fields.get('master_id',row['master_id'])
            if master and not db.execute('''SELECT 1 FROM versions v JOIN assets a ON a.id=v.asset_id
                    WHERE v.ref_id=? AND a.id=? AND a.approved=1 AND a.root IS NULL''',(ident,master)).fetchone():
                raise ValueError('Master must be an approved, managed source reference.')
            data = _profile_data(fields,json.loads(row['data']))
            db.execute('UPDATE character_profiles SET template_id=?,data=? WHERE ref_id=?',(template,_json(data),ident))
            db.execute('UPDATE refs SET name=?,master_id=? WHERE id=?',(name,master,ident))
            self.event(db,'character',ident,'updated',dict(name=name,template_id=template,master_id=master,data=data,slots=assignments))
        return self.character(ident)

    def add_character_source(self, ident, aid):
        # Copy linked originals before association. Never modify or remove the source.
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM character_profiles WHERE ref_id=?',(ident,)).fetchone():
                raise KeyError('Character not found.')
            item = self.preserve_linked_character_source(db, aid)
            n = db.execute('SELECT coalesce(max(ordinal),0)+1 FROM versions WHERE ref_id=?',(ident,)).fetchone()[0]
            db.execute('INSERT OR IGNORE INTO versions VALUES(?,?,?,?)',(ident,aid,n,_now()))
            self.event(db,'character',ident,'source_added',dict(asset_id=aid,sha256=item['sha256']))
        return self.character(ident)
