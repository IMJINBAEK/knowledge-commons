import os
import psycopg
import re
import secrets
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from contributions import accept, detail, publish, stage
from contracts import ConnectionProposal, Decision, Kind, Link, More, Reason, Ref, Result, Start
from security import COOKIE, Credentials, allowed, authenticate, current, digest, logout, quota
from community import moderate, propose_link, queue, report
from local_db import ROOT
from research import add_packet, begin, describe, study
from storage import connection, migrate, obj, search
from typing import get_args


@asynccontextmanager
async def lifespan(app):
    migrate()
    yield


host=os.getenv("RENDER_EXTERNAL_HOSTNAME")
app=FastAPI(title="공동 연구소",version="1.0",lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=[host] if host else ["localhost","127.0.0.1","testserver"])


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(psycopg.errors.ReadOnlySqlTransaction)
async def unavailable(request,exc):
    return JSONResponse({"detail":"저장소 사용 한도 또는 연결 문제로 일시 중지됐습니다."},503)


@app.middleware("http")
async def local_request(request,call_next):
    if request.url.path.startswith("/api/") and not allowed(request):
        return JSONResponse({"detail":"요청이 많아요. 1분 뒤 다시 시도하세요."},429,headers={"Retry-After":"60"})
    if request.method=="POST":
        if host and request.headers.get("origin") not in (None,"https://"+host):
            return JSONResponse({"detail":"허용되지 않은 출처입니다."},403)
        if request.headers.get("x-commons")!="1" or request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"허용되지 않은 요청입니다."},403)
        size=request.headers.get("content-length","")
        if not size.isdigit() or len(size)>8 or int(size)>384000 or "transfer-encoding" in request.headers:
            return JSONResponse({"detail":"JSON 크기를 확인하세요. 최대 384 KB입니다."},413)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    return response


@app.exception_handler(ValueError)
async def bad(request,exc):
    return JSONResponse({"detail":str(exc)[:500]},422)


@app.exception_handler(RequestValidationError)
async def validation(request,exc):
    e=exc.errors()[0]
    return JSONResponse({"detail":" · ".join(map(str,e["loc"][1:]))+" "+e["msg"]},422)


def database():
    with connection() as db:
        yield db


def actor(request:Request,response:Response,db=Depends(database)):
    auth=request.headers.get("authorization")
    if auth:
        if not auth.startswith("Bearer "):
            raise HTTPException(401)
        row=db.execute("SELECT owner FROM api_clients JOIN members ON id=owner WHERE token_hash=%s",(digest(auth[7:]),)).fetchone()
        if not row:
            raise HTTPException(401)
        return row["owner"]
    account=current(db,request)
    if account:
        return account["id"]
    if request.cookies.get(COOKIE) and request.method=="POST":
        raise HTTPException(401,"세션이 만료됐어요. 다시 로그인하세요.")
    key=request.cookies.get("commons","")
    if not re.fullmatch("[a-f0-9]{64}",key):
        key=secrets.token_hex(32)
        response.set_cookie("commons",key,httponly=True,secure=bool(host),samesite="strict",max_age=60*60*24*180)
    return digest(key)


def person(request:Request,owner=Depends(actor)):
    if request.headers.get("authorization"):
        raise HTTPException(403,"브라우저에서 직접 확인하세요.")
    return owner


def member(request:Request,owner=Depends(person),db=Depends(database)):
    if not owner.startswith("member:"):
        raise HTTPException(401,"공동 기여는 로그인 후 가능합니다.")
    quota(db,request,owner)
    return owner


def moderator(request:Request,owner=Depends(person),db=Depends(database)):
    if not db.execute("SELECT 1 FROM members WHERE id=%s AND moderator",(owner,)).fetchone():
        raise HTTPException(403,"검토자 권한이 필요합니다.")
    return owner


def writer(request:Request,owner=Depends(actor),db=Depends(database)):
    quota(db,request,owner)
    return owner


DB=Depends(database)
USER=Depends(actor)
HUMAN=Depends(person)
MEMBER=Depends(member)
WRITE=Depends(writer)


@app.post("/api/register")
def register(data:Credentials,request:Request,response:Response,db=DB):
    return authenticate(db,request,response,data,True)


@app.post("/api/login")
def login(data:Credentials,request:Request,response:Response,db=DB):
    return authenticate(db,request,response,data,False)


@app.post("/api/logout")
def signout(request:Request,response:Response,db=DB):
    logout(db,request,response)
    return {"signed_out":True}


@app.get("/api/home")
def home(db=DB,owner=HUMAN):
    runs=db.execute("""SELECT s.id,mode,action,question,s.root,created,published,draft IS NOT NULL AS pending,
        (SELECT title FROM knowledge WHERE ref=s.root) AS title,
        (SELECT count(*) FROM visible_impacts WHERE run=s.id) AS impacted
        FROM studies s WHERE owner=%s ORDER BY created DESC LIMIT 80""",(owner,)).fetchall()
    counts=db.execute("""SELECT count(*) AS total,count(*) FILTER(WHERE kind='source') AS sources,
        count(*) FILTER(WHERE kind='need' OR kind='question') AS questions FROM knowledge
        WHERE version=current_version""").fetchone()
    account=db.execute("SELECT id,username,moderator FROM members WHERE id=%s",(owner,)).fetchone()
    return dict(runs=runs,stats=counts,kinds=get_args(Kind),links=get_args(Link),account=account)


@app.post("/api/mcp-key")
def key(db=DB,owner=MEMBER):
    token=secrets.token_urlsafe(32)
    db.execute("""INSERT INTO api_clients VALUES(%s,%s)
        ON CONFLICT (owner) DO UPDATE SET token_hash=EXCLUDED.token_hash""",(owner,digest(token)))
    return {"token":token}


@app.post("/api/revoke")
def revoke(db=DB,owner=HUMAN):
    db.execute("DELETE FROM api_clients WHERE owner=%s",(owner,))
    return {"revoked":True}


@app.get("/api/search")
def find(q:str=Query("",max_length=180),order:Literal["recent","relevance","sparse"]="relevance",
         review:Literal["","pending","reviewed"]="",
         kind:str=Query("",max_length=40),offset:int=Query(0,ge=0),db=DB):
    return search(db,q,order,kind,offset=offset,review=review)


@app.post("/api/links")
def connect(data:ConnectionProposal,db=DB,owner=MEMBER):
    return {"ref":propose_link(db,owner,data)}


@app.post("/api/objects/{ref}/report")
def flag(ref:Ref,data:Reason,db=DB,owner=MEMBER):
    report(db,owner,ref,data.reason)
    return {"received":True}


@app.get("/api/moderation")
def moderation_queue(db=DB,owner=Depends(moderator)):
    return queue(db)


@app.post("/api/objects/{ref}/review")
def review(ref:Ref,data:Decision,db=DB,owner=Depends(moderator)):
    moderate(db,owner,ref,data)
    return {"ok":True}


@app.get("/api/objects/{ref}")
def read(ref:Ref,request:Request,db=DB,owner=USER):
    if request.headers.get("authorization"):
        return obj(db,ref)
    return detail(db,owner,ref)


@app.post("/api/objects/{ref}/accept")
def apply_change(ref:Ref,db=DB,owner=MEMBER):
    return {"ref":accept(db,owner,ref)}


@app.post("/api/research")
def start(settings:Start,request:Request,db=DB,owner=WRITE):
    if request.headers.get("authorization") and settings.include_pending:
        raise HTTPException(403,"미검토 연결은 브라우저에서 직접 선택하세요.")
    run=begin(db,owner,settings)
    result=describe(db,owner,run)
    if request.headers.get("authorization"):
        return {"run":run,"prompt":result["prompt"]}
    return result


@app.get("/api/research/{run}")
def read_run(run:str,db=DB,owner=HUMAN):
    return describe(db,owner,run)


@app.post("/api/research/{run}/expand")
def expand(run:str,data:More,request:Request,db=DB,owner=HUMAN):
    quota(db,request,owner)
    job=study(db,owner,run,True)
    if job["published"] or (job["draft"] and job["draft"].get("more")!=data.model_dump()):
        raise ValueError("연구 상태가 바뀌었습니다. 초안을 다시 확인하세요.")
    add_packet(db,job,data)
    return describe(db,owner,run)


@app.post("/api/draft")
def draft(data:Result,db=DB,owner=WRITE):
    stage(db,owner,data)
    return data.model_dump(exclude_none=True)


@app.post("/api/publish")
def commit(data:Result,db=DB,owner=MEMBER):
    return {"refs":publish(db,owner,data)}


@app.get("/api/result-schema")
def schema():
    return Result.model_json_schema()


if (ROOT/"dist").is_dir():
    app.mount("/",StaticFiles(directory=ROOT/"dist",html=True),name="web")
