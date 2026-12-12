"""Contributions are discoverable immediately. Reuse is granted per revision."""
from secrets import token_hex

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from contributions import insert
from storage import obj,impact


def propose_link(db,owner,data):
    db.execute("SELECT pg_advisory_xact_lock(801436)")
    a,b=data.subject,data.target
    if a==b:
        raise ValueError("서로 다른 기록을 선택하세요.")
    left,right=obj(db,a),obj(db,b)
    if db.execute("""SELECT 1 FROM visible_edges WHERE a=%s AND b=%s AND kind=%s LIMIT 1""",
                  (a,b,data.link)).fetchone():
        raise ValueError("두 버전 사이에 같은 연결이 있어요. 그 연결에서 검토나 반론을 추가하세요.")
    run=token_hex(8)
    title=f"{left['title'][:90]} → {right['title'][:90]}"
    # Both public endpoints were explicitly selected by a person, not sent to AI.
    db.execute("""INSERT INTO studies(id,owner,root,mode,action,question,settings,published,method)
        VALUES(%s,%s,%s,'reuse','organize',%s,%s,now(),'직접 연결 제안')""",
        (run,owner,a,title,Jsonb({"root":a,"manual":True})))
    db.execute("INSERT INTO inputs VALUES (%s,%s,true),(%s,%s,true)",(run,a,run,b))
    ref=token_hex(8)+"@1"
    insert(db,owner,run,dict(kind="relation",title=title,body=data.reason,subject=a,target=b,link=data.link),ref)
    return ref


def report(db,owner,ref,reason):
    obj(db,ref)
    if not db.execute("""INSERT INTO reports(ref,reporter,reason) VALUES(%s,%s,%s)
       ON CONFLICT DO NOTHING RETURNING ref""",(ref,owner,reason)).fetchone():
        raise ValueError("이미 신고한 기록입니다.")


def queue(db):
    return db.execute("""SELECT r.ref,r.title,r.review,r.body,o.kind,
        (SELECT json_agg(reason) FROM (SELECT reason FROM reports WHERE ref=r.ref
          AND resolved IS NULL ORDER BY created LIMIT 10) q) AS reports
        FROM revisions r JOIN objects o USING(id)
        WHERE r.review='hidden' OR EXISTS(SELECT 1 FROM reports p
             WHERE p.ref=r.ref AND p.resolved IS NULL)
        ORDER BY (r.review='hidden'),r.created DESC LIMIT 100""").fetchall()


def moderate(db,owner,ref,data):
    db.execute("SELECT pg_advisory_xact_lock(801436)")
    row=db.execute("""SELECT r.review,r.run,o.author,s.owner,s.method
        FROM revisions r JOIN objects o USING(id) JOIN studies s ON s.id=r.run
        WHERE r.ref=%s FOR UPDATE OF r""",(ref,)).fetchone()
    if not row:
        raise ValueError("자료가 없습니다.")
    action=data.action
    previous=row["review"]
    if previous==action or (previous=="hidden" and action!="pending"):
        raise ValueError("검토 상태를 새로 확인하세요. 숨긴 자료는 미검토로만 복구할 수 있습니다.")
    if action=="reviewed" and owner in (row["owner"],row["author"]):
        raise HTTPException(403,"직접 기여하거나 채택한 자료는 다른 검토자가 확인해야 합니다.")
    if action=="dismiss" and not db.execute(
            "SELECT 1 FROM reports WHERE ref=%s AND resolved IS NULL",(ref,)).fetchone():
        raise ValueError("대기 중인 신고가 없습니다.")
    db.execute("INSERT INTO review_log(ref,reviewer,action,reason) VALUES (%s,%s,%s,%s)",
               (ref,owner,action,data.reason))
    db.execute("UPDATE reports SET resolved=now() WHERE ref=%s AND resolved IS NULL",(ref,))
    if action=="dismiss":
        return
    db.execute("UPDATE revisions SET review=%s WHERE ref=%s",(action,ref))
    if action=="reviewed":
        # Emit notifications only when the final member of a link has passed review.
        links=db.execute("""SELECT e.b,e.via,k.run FROM visible_edges e
           JOIN knowledge k ON k.ref=e.via WHERE e.reusable AND %s IN (e.a,e.b,e.via)""",(ref,)).fetchall()
        for link in links:
            impact(db,link["b"],link["via"],link["run"],"review_suggested")
