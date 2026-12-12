from contextlib import contextmanager
import hashlib
import os
import re
import unicodedata

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from local_db import ROOT, dsn


@contextmanager
def connection():
    with psycopg.connect(dsn(), row_factory=dict_row, connect_timeout=4) as db:
        schema = os.environ.get("COMMONS_SCHEMA", "public")
        db.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))
        db.execute("SET LOCAL statement_timeout='8s'")
        if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
            # Leave headroom below the free project's 1 GB storage allowance.
            limits = db.execute("""
                SELECT current_setting('transaction_read_only')='on' AS readonly,
                       pg_database_size(current_database()) >= 900000000 AS full
            """).fetchone()
            if limits["readonly"] or limits["full"]:
                raise psycopg.OperationalError("Database unavailable or storage guard reached")
        yield db


def migrate():
    with connection() as db:
        db.execute("SELECT pg_advisory_xact_lock(801435)")
        db.execute("CREATE TABLE IF NOT EXISTS migrations(name text PRIMARY KEY, digest text)")
        for file in sorted((ROOT/"migrations").glob("*.sql")):
            source = file.read_text(encoding="utf-8")
            digest = hashlib.sha256(source.encode()).hexdigest()
            saved = db.execute("SELECT digest FROM migrations WHERE name=%s", (file.name,)).fetchone()
            if not saved:
                db.execute(source)
                db.execute("INSERT INTO migrations VALUES (%s,%s)", (file.name,digest))
            elif saved["digest"] != digest:
                raise RuntimeError(f"Changed migration {file.name}")


def grams(value):
    # Windows C locale can omit Hangul in pg_trgm. Index literal pairs as well.
    s = re.sub(r"\s+", "", unicodedata.normalize("NFC", value).lower())
    return sorted({s[i:i+2] for i in range(len(s)-1)})


def clean(row):
    return {k:v for k,v in row.items() if v is not None and k not in ("grams","created")}


def search(db, q="", order="relevance", kind="", limit=40, offset=0,review=""):
    args = {"q":q.lower().strip(), "g":grams(q), "kind":kind, "review":review,
            "limit":limit, "offset":offset, "kw":"%"+q.strip().lower().replace("!","!!").replace("%","!%").replace("_","!_")+"%"}
    sort = {"recent":"created DESC","sparse":"degree ASC, created DESC",
            "relevance":"rank DESC, created DESC"}[order]
    rows = db.execute(f"""
        SELECT ref,id,version,title,kind,link,run,review,
            (SELECT count(*) FROM visible_edges e WHERE k.ref IN (e.a,e.b,e.via)) degree,
            CASE WHEN ref=%(q)s OR id=%(q)s THEN 5
                 WHEN lower(title)=%(q)s THEN 4
                 WHEN lower(title) LIKE %(kw)s ESCAPE '!' THEN 3
                 WHEN lower(body) LIKE %(kw)s ESCAPE '!' THEN 2
                 ELSE greatest(similarity(lower(title),%(q)s),
                    (SELECT count(*) FROM unnest(%(g)s::text[]) t WHERE t=ANY(grams))::real
                    / greatest(1,cardinality(%(g)s::text[]))) END AS rank
        FROM knowledge k
        WHERE (version=current_version OR ref=%(q)s)
          AND (%(kind)s='' OR kind=%(kind)s)
          AND (%(review)s='' OR review=%(review)s)
          AND (%(q)s='' OR ref=%(q)s OR id=%(q)s OR lower(title) LIKE %(kw)s ESCAPE '!'
            OR lower(body) LIKE %(kw)s ESCAPE '!' OR lower(title) %% %(q)s
            OR grams && %(g)s::text[])
        ORDER BY {sort}, ref LIMIT %(limit)s OFFSET %(offset)s""", args)
    return [clean(r) for r in rows]


def obj(db, ref):
    row = db.execute("SELECT * FROM knowledge WHERE ref=%s",(ref,)).fetchone()
    if not row:
        raise ValueError(f"객체 버전을 찾을 수 없습니다. {ref}")
    return clean(row)


def neighbors(db, ref, direction="both", kinds=(), cap=20,include_pending=False):
    # Each relationship has a revision of its own. Expanding one edge may
    # expose both its opposite endpoint and the relationship itself.
    return db.execute("""
        SELECT a,b,via,kind,review,reusable FROM (
            SELECT e.*,row_number() OVER(PARTITION BY e.kind ORDER BY e.via,e.a,e.b) AS n
            FROM visible_edges e
            WHERE ((a=%(ref)s AND %(dir)s <> 'in') OR (b=%(ref)s AND %(dir)s <> 'out')
                OR (via=%(ref)s AND via<>a AND via<>b))
            AND (%(any)s OR kind=ANY(%(kinds)s::text[]))
            AND (%(include)s OR reusable)
        ) x ORDER BY n, CASE kind WHEN 'supports' THEN 1 WHEN 'contradicts' THEN 2
                      WHEN 'objects_to' THEN 3 ELSE 4 END,kind LIMIT %(cap)s
    """, {"ref":ref,"dir":direction,"any":not kinds,"kinds":list(kinds),"cap":cap,
          "include":include_pending}).fetchall()


def impact(db, base, cause, run, state):
    # UNION bounds cycles. Follow dependencies through published outputs,
    # never turn an evaluation into its opposite automatically.
    db.execute("""
        WITH RECURSIVE affected(ref) AS (
          SELECT %s::text
          UNION
          SELECT d.output FROM affected x JOIN (
             SELECT i.ref AS input,r.ref AS output FROM inputs i JOIN revisions r ON r.run=i.run
             UNION ALL SELECT b,via FROM visible_edges WHERE b<>via AND reusable
             UNION ALL SELECT a,via FROM visible_edges WHERE a<>via AND reusable
          ) d ON d.input=x.ref
        )
        INSERT INTO impacts(run,cause,state)
          SELECT DISTINCT i.run,%s,%s FROM (
              SELECT run,ref FROM inputs
              UNION ALL SELECT run,ref FROM revisions
          ) i JOIN affected a ON a.ref=i.ref WHERE i.run<>%s
        ON CONFLICT(run,cause) DO UPDATE SET state=CASE
          WHEN impacts.state='stale' THEN 'stale' ELSE EXCLUDED.state END
    """,(base,cause,state,run))
