"""Regenerate static exports and SQLite from data/countries.json (Python 3 stdlib)."""
from pathlib import Path
import json, csv, sqlite3, os, tempfile
root=Path(__file__).resolve().parent.parent
folder=root/'data'
db=json.loads((folder/'countries.json').read_text(encoding='utf-8'))
ids=set(); source_ids=set(); tip_ids=set()
for c in db['countries']:
    assert c['id'] not in ids, 'Duplicate country ID'; ids.add(c['id'])
    assert -180<=c['coordinates']['longitude']<=180 and -90<=c['coordinates']['latitude']<=90
    sources={s['id'] for s in c['sources']}
    assert len(sources)==len(c['sources']) and not source_ids.intersection(sources), 'Duplicate source ID'
    source_ids.update(sources)
    for tip in c['tips']:
        assert tip['id'] not in tip_ids; tip_ids.add(tip['id'])
        assert tip['sourceIds'] and set(tip['sourceIds'])<=sources
        for field in ('heading','text'): assert tip[field]['zh'] and tip[field]['en']
fd,tmp=tempfile.mkstemp(prefix='echo-',suffix='.sqlite',dir=folder);os.close(fd)
try:
    con=sqlite3.connect(tmp)
    con.executescript('''PRAGMA foreign_keys=ON;
CREATE TABLE countries (id TEXT PRIMARY KEY, iso TEXT UNIQUE NOT NULL, name_zh TEXT NOT NULL, name_en TEXT NOT NULL, region_id TEXT NOT NULL, longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180), latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90), reviewed_at TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE sources (id TEXT PRIMARY KEY, country_id TEXT NOT NULL REFERENCES countries(id), title TEXT NOT NULL, publisher TEXT NOT NULL, url TEXT NOT NULL, published TEXT, accessed TEXT NOT NULL);
CREATE TABLE tips (id TEXT PRIMARY KEY, country_id TEXT NOT NULL REFERENCES countries(id), sort_order INTEGER NOT NULL, heading_zh TEXT NOT NULL, heading_en TEXT NOT NULL, text_zh TEXT NOT NULL, text_en TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE tip_sources (tip_id TEXT REFERENCES tips(id), source_id TEXT REFERENCES sources(id), PRIMARY KEY(tip_id,source_id));
CREATE INDEX tips_country ON tips(country_id);''')
    for c in db['countries']:
        con.execute('INSERT INTO countries VALUES (?,?,?,?,?,?,?,?,?)',(c['id'],c['iso'],c['name']['zh'],c['name']['en'],c['regionId'],c['coordinates']['longitude'],c['coordinates']['latitude'],c['reviewedAt'],c['status']))
        for s in c['sources']: con.execute('INSERT INTO sources VALUES (?,?,?,?,?,?,?)',(s['id'],c['id'],s['title'],s['publisher'],s['url'],s.get('published'),s['accessed']))
        for i,t in enumerate(c['tips']):
            con.execute('INSERT INTO tips VALUES (?,?,?,?,?,?,?,?)',(t['id'],c['id'],i,t['heading']['zh'],t['heading']['en'],t['text']['zh'],t['text']['en'],t['kind']))
            for sid in t['sourceIds']: con.execute('INSERT INTO tip_sources VALUES (?,?)',(t['id'],sid))
    con.commit()
    assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert not con.execute('PRAGMA foreign_key_check').fetchall()
    dump='\n'.join(con.iterdump());con.close()
    os.replace(tmp,folder/'echo-global.sqlite')
except BaseException:
    Path(tmp).unlink(missing_ok=True);raise
(folder/'echo-global.sql').write_text(dump,encoding='utf-8')
(folder/'countries.js').write_text('window.ECHO_DATABASE = '+json.dumps(db,ensure_ascii=False)+';\n',encoding='utf-8')
with (folder/'country-tips.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['country_id','country_zh','country_en','heading_zh','heading_en','text_zh','text_en','source_url','checked_at'])
    for c in db['countries']:
        sm={s['id']:s for s in c['sources']}
        for t in c['tips']:w.writerow([c['id'],c['name']['zh'],c['name']['en'],t['heading']['zh'],t['heading']['en'],t['text']['zh'],t['text']['en'],' | '.join(sm[sid]['url'] for sid in t['sourceIds']),c['reviewedAt']])
print(f'Exported {len(ids)} countries, {len(tip_ids)} bilingual tips, {len(source_ids)} sources.')
