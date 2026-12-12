"""One end-to-end database scenario. No provider or outbound search calls."""
import os
import secrets
import unittest
from unittest.mock import patch
import psycopg
from psycopg import sql
from fastapi.testclient import TestClient

from local_db import dsn
from app import app


class Flow(unittest.TestCase):
    def test_research(self):
        schema="test_"+secrets.token_hex(8)
        with psycopg.connect(dsn(),autocommit=True) as db:
            db.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
            db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
            os.environ["COMMONS_SCHEMA"]=schema
            try:
                with TestClient(app,headers={"X-Commons":"1"}) as a, TestClient(app,headers={"X-Commons":"1"}) as b:
                    with patch("socket.socket.connect",side_effect=AssertionError("unexpected outbound socket")):
                        self.flow(a,b)
            finally:
                del os.environ["COMMONS_SCHEMA"]
                db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

    def flow(self,a,b):
        def post(c,url,**data):
            response=c.post("/api/"+url,json=data)
            assert response.status_code==200,response.text
            return response.json()

        def send(c,run,items):
            result=post(c,"draft",schema_version=1,run=run,method="수동 대조",additions=items)
            refs=post(c,"publish",**result)["refs"]
            assert c.post("/api/publish",json=result).status_code==422
            return refs

        self.assertEqual(a.get("/api/home").json()["stats"]["total"],0)
        first=post(a,"research",question="가상 연구")
        credentials=dict(username="testerA",password=secrets.token_urlsafe(20))
        self.assertEqual(a.post("/api/publish",json=dict(schema_version=1,run=first["run"],
           method="manual",additions=[dict(key="+1",kind="claim",title="x")])).status_code,401)
        post(a,"register",**credentials,import_guest=True)
        post(b,"register",username="testerB",password=secrets.token_urlsafe(20))
        post(a,"logout")
        post(a,"login",**credentials)
        q,s,e,claim,relation=send(a,first["run"],[
            dict(key="+q",kind="question",title="최저임금 인상의 영향"),
            dict(key="+s",kind="source",title="출처",url="https://example.org/paper"),
            dict(key="+e",kind="evidence",title="근거",body="발췌",source="+s",locator="p.3"),
            dict(key="+c",kind="claim",title="기존결론",target="+q",link="addresses"),
            dict(key="+r",kind="relation",title="관련성",subject="+e",target="+c",link="supports")])
        self.assertEqual(b.get("/api/search",params={"q":"최저임근"}).json()[0]["ref"],q)
        self.assertEqual(b.get("/api/research/"+first["run"]).status_code,422)
        self.assertNotIn(relation,post(b,"research",root=claim)["prompt"])
        self.assertIn(relation,post(b,"research",root=claim,include_pending=True)["prompt"])
        review=dict(action="reviewed",reason="원문과 대조하고 범위 검토")
        self.assertEqual(b.post("/api/objects/"+claim+"/review",json=review).status_code,403)
        from storage import connection
        with connection() as db:
            db.execute("UPDATE members SET moderator=true")
        self.assertEqual(a.post("/api/objects/"+claim+"/review",json=review).status_code,403)
        for ref in [q,s,e,claim]:
            post(b,"objects/"+ref+"/review",**review)
        self.assertNotIn(relation,post(b,"research",root=claim)["prompt"])
        post(b,"objects/"+relation+"/review",**review)
        blind=post(b,"research",root=claim,mode="independent",question="고용 변화?")
        self.assertNotIn("기존결론",blind["prompt"])
        self.assertNotIn(claim,blind["prompt"])
        send(b,blind["run"],[dict(key="+i",kind="claim",title="다른 결론")])
        linked=post(b,"research",root=claim,mode="challenge",depth=1)
        self.assertIn(relation,linked["prompt"])
        self.assertNotIn(s,linked["prompt"])
        ask=post(b,"draft",schema_version=1,run=linked["run"],method="추가 검토",more={"ref":e})
        packet=post(b,"research/"+linked["run"]+"/expand",**ask["more"])
        self.assertIn(s,packet["prompt"])
        all_refs=[x["ref"] for p in [linked,packet] for x in p["request"]["objects"]]
        self.assertEqual(len(set(all_refs)),len(all_refs))
        self.assertLessEqual(packet["used"],12000)
        before=post(a,"research",root=claim,depth=2)
        other,proposal,duplicate=send(b,linked["run"],[
            dict(key="+o",kind="objection",title="누락",target=relation),
            dict(key="+p",kind="proposal",title="새 결론",body="수정된 적용 조건",target=claim),
            dict(key="+d",kind="source",title="재인용",url="https://example.org/paper")])
        self.assertTrue(any(r["kind"]=="duplicate_candidate" for r in
            b.get("/api/objects/"+duplicate).json()["edges"]))
        lineage=b.get("/api/objects/"+other).json()["origin"]["lineage"]
        self.assertEqual(lineage["runs"],[first["run"]])
        self.assertEqual(len(lineage["sources"][0]),2)
        self.assertTrue(b.get("/api/objects/"+claim).json()["comparisons"])
        self.assertEqual(b.post("/api/objects/"+proposal+"/accept").status_code,422)
        self.assertNotIn("review_suggested",[x["state"] for x in a.get("/api/research/"+before["run"]).json()["impacts"]])
        post(a,"objects/"+other+"/review",**review)
        self.assertIn("review_suggested",[x["state"] for x in a.get("/api/research/"+before["run"]).json()["impacts"]])
        new=post(a,"objects/"+proposal+"/accept")["ref"]
        self.assertIn("stale",[x["state"] for x in a.get("/api/research/"+before["run"]).json()["impacts"]])
        self.assertEqual(a.get("/api/objects/"+new).json()["item"]["title"],"새 결론")
        self.assertEqual(a.get("/api/objects/"+claim).json()["item"]["title"],"기존결론")
        self.assertTrue(a.get("/api/research/"+linked["run"]).is_error)
        small=post(a,"research",root=relation,mode="alternative",max_objects=1)
        self.assertTrue(small["request"]["omitted"])
        token=post(a,"mcp-key")["token"]
        headers={"Authorization":"Bearer "+token}
        self.assertEqual(a.post("/api/mcp-key",headers=headers).status_code,403)
        self.assertEqual(a.post("/api/research",headers=headers,json={"question":"분석"}).status_code,200)
        link=post(a,"links",subject=s,target=q,link="addresses",reason="서로 관련된 문서")["ref"]
        self.assertEqual(b.get("/api/objects/"+link).json()["item"]["review"],"pending")
        post(b,"objects/"+link+"/report",reason="내용을 확인해주세요")
        self.assertEqual(a.get("/api/moderation").json()[0]["ref"],link)
        post(a,"objects/"+link+"/review",action="hidden",reason="신고 검토 후 숨김")
        self.assertTrue(b.get("/api/objects/"+link).is_error)
        self.assertNotIn(link,str(b.get("/api/objects/"+q).json()["edges"]))
        self.assertEqual(b.get("/api/search",params={"q":link}).json(),[])
        post(a,"objects/"+link+"/review",action="pending",reason="자료 복구 후 재검토")
        self.assertEqual(b.get("/api/objects/"+link).json()["item"]["review"],"pending")
        with connection() as db:
            db.execute("UPDATE daily_usage SET calls=2500 WHERE scope='total'")
        self.assertEqual(a.post("/api/research",json={"question":"quota"}).status_code,429)


if __name__=="__main__":
    unittest.main()
