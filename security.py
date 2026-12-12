"""Membership and bounded writes. Only PostgreSQL operators can grant moderation."""
from collections import Counter
import hashlib
import ipaddress
import os
import secrets
import threading
import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr

HOST=os.environ.get("RENDER_EXTERNAL_HOSTNAME")
COOKIE="__Host-ieum" if HOST else "ieum"
_kdf=threading.BoundedSemaphore(2)
_counter=Counter()
_window=0
_lock=threading.Lock()


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def client_ip(request):
    addr=request.client.host if request.client else "unknown"
    if HOST:
        addr=request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for",addr).split(",")[-1].strip()
    try:
        ip=ipaddress.ip_address(addr)
        return str(ip if ip.version==4 else ipaddress.ip_network(f"{ip}/64",strict=False))
    except ValueError:
        return "unknown"


def burst(key,limit):
    # One free web instance. Successful submissions also have persistent DB quotas.
    global _window
    with _lock:
        now=int(time.monotonic()/60)
        if now!=_window:
            _counter.clear()
            _window=now
        _counter[key]+=1
        return _counter[key]<=limit


def allowed(request):
    ip=client_ip(request)
    if not burst("all",900) or not burst(("read",ip),150):
        return False
    if request.method!="POST":
        return True
    if request.url.path in ("/api/register","/api/login"):
        return burst("auth",40) and burst(("auth",ip),8)
    return burst("write",200) and burst(("write",ip),45)


def quota(db,request,owner):
    size=int(request.headers["content-length"])
    ip=client_ip(request)
    # Ordered locking, same transaction as the write. UTC daily limits.
    scopes=[("total",2500,16_000_000),("ip:"+digest(ip),300,3_000_000),
            ("user:"+owner,120,1_500_000)]
    if request.url.path=="/api/register":
        scopes.append(("signup:"+digest(ip),5,10000))
    for scope,calls,volume in scopes:
        row=db.execute("""INSERT INTO daily_usage AS u VALUES
           ((now() AT TIME ZONE 'UTC')::date,%s,1,%s)
           ON CONFLICT(day,scope) DO UPDATE SET calls=u.calls+1,bytes=u.bytes+excluded.bytes
           RETURNING calls,bytes""",(scope,size)).fetchone()
        if row["calls"]>calls or row["bytes"]>volume:
            raise HTTPException(429,"오늘의 저장 한도에 도달했어요. 한국 시간 오전 9시에 초기화됩니다.")
    db.execute("DELETE FROM daily_usage WHERE day < (now() AT TIME ZONE 'UTC')::date - 1")


class Credentials(BaseModel):
    model_config=ConfigDict(extra="forbid")
    username: str=Field(pattern=r"^[A-Za-z0-9가-힣_-]{3,32}$")
    password: SecretStr=Field(min_length=15,max_length=128)
    import_guest: bool=False


def current(db,request):
    key=request.cookies.get(COOKIE)
    if not key:
        return None
    return db.execute("""SELECT m.id,m.username,m.moderator FROM member_sessions s
        JOIN members m ON s.member=m.id WHERE digest=%s AND expires>now()""",
        (digest(key),)).fetchone()


def logout(db,request,response):
    db.execute("DELETE FROM member_sessions WHERE digest=%s OR expires<=now()",
               (digest(request.cookies.get(COOKIE,"")),))
    response.delete_cookie(COOKIE,secure=bool(HOST),httponly=True,samesite="strict")


def authenticate(db,request,response,credentials,register):
    name=credentials.username.lower()
    if not burst(("name",name),8):
        raise HTTPException(429,"잠시 후 다시 시도하세요.")
    if current(db,request):
        raise HTTPException(409,"먼저 로그아웃하세요.")
    user=db.execute("SELECT * FROM members WHERE username=%s",(name,)).fetchone()
    salt=bytes(user["salt"]) if user else secrets.token_bytes(16)
    with _kdf:
        hashed=hashlib.scrypt(credentials.password.get_secret_value().encode(),salt=salt,
                              n=2**15,r=8,p=3,dklen=32,maxmem=64*1024**2)
    if register:
        uid="member:"+secrets.token_hex(16)
        quota(db,request,uid)
        if not db.execute("""INSERT INTO members(id,username,salt,password_hash)
             VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
             (uid,name,salt,hashed)).fetchone():
            raise HTTPException(409,"사용할 수 없는 아이디입니다.")
    else:
        if not user or not secrets.compare_digest(hashed,bytes(user["password_hash"])):
            raise HTTPException(401,"아이디와 비밀번호를 확인하세요.")
        uid=user["id"]
    guest=request.cookies.get("commons")
    if guest and credentials.import_guest:
        old=digest(guest)
        db.execute("UPDATE studies SET owner=%s WHERE owner=%s",(uid,old))
        db.execute("UPDATE objects SET author=%s WHERE author=%s",(uid,old))
        db.execute("DELETE FROM api_clients WHERE owner=%s",(old,))
        response.delete_cookie("commons")
    key=secrets.token_hex(32)
    db.execute("DELETE FROM member_sessions WHERE expires<=now()")
    db.execute("INSERT INTO member_sessions VALUES (%s,%s,now()+interval '14 days')",(digest(key),uid))
    response.set_cookie(COOKIE,key,httponly=True,samesite="strict",secure=bool(HOST),max_age=14*86400)
    return {"username":name}
