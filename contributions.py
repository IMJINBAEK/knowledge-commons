from secrets import token_hex
from psycopg.types.json import Jsonb

from contracts import Result
from research import sent, study
from storage import grams, impact, obj, neighbors


def lineage(db,run):
    # Include actual cited inputs and their origin studies. A shared run or URL
    # may explain agreement. Neither is a count of independent evidence.
    origins=db.execute("""
        WITH RECURSIVE studies_used(id) AS (
            SELECT %s::text
            UNION
            SELECT r.run FROM studies_used u JOIN inputs i ON i.run=u.id AND i.cited
            JOIN knowledge r ON r.ref=i.ref
        )
        SELECT id FROM studies_used ORDER BY id LIMIT 101
    """,(run,)).fetchall()
    runs=[r["id"] for r in origins if r["id"]!=run][:99]
    source_rows=db.execute("""
        SELECT DISTINCT ON (k.ref) k.ref,k.title,k.url,k.locator FROM knowledge k
        WHERE k.kind='source' AND k.run=ANY(%s)
        ORDER BY k.ref LIMIT 101
    """,([run,*runs],)).fetchall()
    groups={}
    for row in source_rows[:100]:
        key=row["url"] or row["ref"]
        groups.setdefault(key,[]).append(row)
    return dict(runs=runs,sources=list(groups.values()),
                limited=len(origins)>100 or len(source_rows)>100)


def validate(db,job,result):
    if job["published"] or job["id"]!=result.run:
        raise ValueError("이미 반영했거나 연구 ID가 일치하지 않습니다.")
    allowed=sent(job)
    kinds={a.key:a.kind for a in result.additions}
    refs=set(result.references)
    if result.more:
        if result.more.ref not in allowed or job["mode"]=="independent":
            raise ValueError("전달된 문맥에서만 추가 자료를 요청할 수 있습니다.")
    for item in result.additions:
        for ref in (item.target,item.subject,item.source):
            if not ref:
                continue
            if ref==item.key:
                raise ValueError("자기 자신을 직접 참조할 수 없습니다.")
            if ref.startswith("+"):
                if ref not in kinds:
                    raise ValueError(f"정의되지 않은 새 객체입니다. {ref}")
            else:
                refs.add(ref)
    if not refs.issubset(allowed):
        raise ValueError("프롬프트에 없던 객체 버전입니다. 추가 자료를 먼저 요청하세요.")
    for item in result.additions:
        if item.source:
            kind=kinds.get(item.source) or obj(db,item.source)["kind"]
            if kind!="source":
                raise ValueError("source는 원자료 객체여야 합니다.")
        if item.kind=="proposal":
            base=obj(db,item.target)
            if base["version"]!=base["current_version"]:
                raise ValueError("최신 버전에서 다시 제안하세요.")
    return refs


def stage(db,owner,result):
    job=study(db,owner,result.run,True)
    validate(db,job,result)
    db.execute("UPDATE studies SET draft=%s WHERE id=%s",(Jsonb(result.model_dump(exclude_none=True)),result.run))


def insert(db,owner,run,item,ref,accepted=None):
    oid,num=ref.split("@")
    if not accepted:
        db.execute("INSERT INTO objects(id,author,kind) VALUES(%s,%s,%s)",(oid,owner,item["kind"]))
    fields=("title","body","source","locator","url","subject","target","link")
    db.execute("""INSERT INTO revisions(ref,id,version,run,accepted_from,grams,
        title,body,source,locator,url,subject,target,link)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (ref,oid,int(num),run,accepted,grams(item["title"]),*(item.get(k) for k in fields)))
    def edge(a,b,kind):
        db.execute("INSERT INTO edges(a,b,via,kind) VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   (a,b,ref,kind))
    if item.get("target"):
        edge(item.get("subject") or ref,item["target"],item["link"])
    if item.get("source"):
        edge(ref,item["source"],"derived_from")
    if accepted:
        edge(ref,accepted,"derived_from")
        edge(ref,f"{oid}@{int(num)-1}","supersedes")


def publish(db,owner,result):
    db.execute("SELECT pg_advisory_xact_lock(801436)")
    job=study(db,owner,result.run,True)
    refs=validate(db,job,result)
    if result.more or result.model_dump(exclude_none=True)!=job["draft"]:
        raise ValueError("미리 본 초안이 변경되었습니다. 다시 확인하세요.")
    ids={i.key:token_hex(8)+"@1" for i in result.additions}
    db.execute("UPDATE inputs SET cited=true WHERE run=%s AND ref=ANY(%s)",(result.run,list(refs)))
    db.execute("""UPDATE studies SET published=now(),method=%s,ai=%s,draft=NULL WHERE id=%s""",
               (result.method,result.ai,result.run))
    for item in result.additions:
        row=item.model_dump()
        for key in ("subject","target","source"):
            row[key]=ids.get(row[key],row[key])
        ref=ids[item.key]
        insert(db,owner,result.run,row,ref)
        if row["kind"] in ("relation","proposal"):
            continue
        # Similarity is only a review hint. Never silently merge two assertions.
        matches=db.execute("""
            SELECT ref FROM knowledge WHERE version=current_version AND kind=%(kind)s
            AND ref<>%(ref)s AND (lower(title)=lower(%(title)s) OR url=%(url)s::text
            OR (grams && %(g)s::text[] AND
                2*(SELECT count(*) FROM unnest(%(g)s::text[]) v WHERE v=ANY(grams))
                >= .82*(cardinality(grams)+cardinality(%(g)s::text[]))))
            ORDER BY ref LIMIT 3""",dict(kind=row["kind"],ref=ref,title=row["title"],
                                         url=row["url"],g=grams(row["title"]))).fetchall()
        for match in matches:
            insert(db,owner,result.run,dict(kind="relation",subject=ref,target=match["ref"],
                title="동일성 검토 후보",body="표제 또는 URL 유사. 원천과 적용 조건을 확인하세요.",
                link="duplicate_candidate"),token_hex(8)+"@1")
    return list(ids.values())


def accept(db,owner,ref):
    db.execute("SELECT pg_advisory_xact_lock(801436)")
    proposal=obj(db,ref)
    if proposal["kind"]!="proposal" or proposal["current_version"]!=proposal["version"]:
        raise ValueError("최신 수정 제안만 반영할 수 있습니다.")
    base=obj(db,proposal["target"])
    if base["kind"]=="proposal":
        raise ValueError("기존 제안의 대상을 직접 수정 제안하세요.")
    updated=db.execute("""UPDATE objects SET current_version=current_version+1
        WHERE id=%s AND author=%s AND current_version=%s RETURNING current_version""",
        (base["id"],owner,base["version"])).fetchone()
    if not updated:
        raise ValueError("최초 작성자만 현재 버전에 대한 변경을 채택할 수 있습니다.")
    new=base["id"]+"@"+str(updated["current_version"])
    base.update(title=proposal["title"],body=proposal["body"])
    insert(db,owner,proposal["run"],base,new,ref)
    impact(db,base["ref"],new,proposal["run"],"stale")
    return new


def detail(db,owner,ref):
    data=obj(db,ref)
    links=neighbors(db,ref,cap=81,include_pending=True)
    others={r for edge in links[:80] for r in (edge["a"],edge["b"],edge["via"])}-{ref}
    nodes=db.execute("SELECT ref,kind,title,review FROM knowledge WHERE ref=ANY(%s)",(list(others),)).fetchall()
    versions=db.execute("SELECT ref FROM knowledge WHERE id=%s ORDER BY version DESC",(data["id"],)).fetchall()
    can_accept=False
    if data["kind"]=="proposal":
        can_accept=bool(db.execute("""SELECT 1 FROM objects o JOIN revisions r ON o.id=r.id
          WHERE r.ref=%s AND o.author=%s AND o.current_version=r.version""",(data["target"],owner)).fetchone())
    origin=db.execute("SELECT id,mode,action,method,ai,published FROM studies WHERE id=%s",
                      (data["run"],)).fetchone()
    origin["inputs"]=db.execute("""SELECT ref,cited FROM inputs JOIN knowledge USING(ref)
        WHERE inputs.run=%s ORDER BY ref""",(data["run"],)).fetchall()
    origin["lineage"]=lineage(db,data["run"])
    origin["impacts"]=db.execute("SELECT cause,state FROM visible_impacts WHERE run=%s",(data["run"],)).fetchall()
    origin["review_reason"]=db.execute("""SELECT reason FROM review_log WHERE ref=%s
        AND action='reviewed' ORDER BY id DESC LIMIT 1""",(ref,)).fetchone() if data["review"]=="reviewed" else None
    # Study roots are private. Only the owner sees comparisons across their blind studies.
    comparisons=db.execute("""SELECT s.id,s.mode,k.ref,k.title,k.kind,k.review FROM studies s
        JOIN knowledge k ON k.run=s.id WHERE s.owner=%s AND s.published IS NOT NULL
        AND s.root=%s ORDER BY s.published DESC LIMIT 60""",(owner,ref)).fetchall()
    return dict(item=data,versions=versions,edges=links[:80],neighbors=nodes,has_more=len(links)>80,
                origin=origin,comparisons=comparisons,can_accept=can_accept)
