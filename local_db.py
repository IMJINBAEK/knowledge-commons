"""Windows development cluster. No service install, PATH edits or remote listeners."""
import hashlib
import os
from pathlib import Path
import secrets
import subprocess
import sys
import urllib.request
import zipfile

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parent
HOME = ROOT / ".local"
BIN = HOME / "pgsql/bin"
DATA = HOME / "pgdata"
PORT = 55438
URL = "https://get.enterprisedb.com/postgresql/postgresql-18.7-4-windows-x64-binaries.zip"
SHA256 = "c9bf7cec5fc3943bd89a3212db22d23394b1b14fa021432395bd1cbd05e77347"


def install():
    archive = HOME / "postgresql.zip"
    if not archive.exists():
        urllib.request.urlretrieve(URL, archive)
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise RuntimeError("EDB checksum mismatch")
    with zipfile.ZipFile(archive) as package:
        for name in package.namelist():
            if name.startswith(("pgsql/bin/", "pgsql/share/", "pgsql/lib/")):
                package.extract(name, HOME)


def pg(*args, check=True):
    return subprocess.run([BIN / (args[0]+".exe"), *args[1:]], check=check,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode


def start():
    HOME.mkdir(exist_ok=True)
    if not (BIN / "pg_ctl.exe").exists():
        install()
    password = HOME / "cluster.secret"
    if not (DATA / "PG_VERSION").exists():
        if not password.exists():
            password.write_text(secrets.token_hex(32), encoding="ascii")
        pg("initdb", "-D", DATA, "-U", "localadmin", "--pwfile", password,
           "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C",
           "--locale-provider=builtin", "--builtin-locale=C.UTF-8")
        with (DATA / "postgresql.conf").open("a", encoding="ascii") as f:
            f.write(f"\nlisten_addresses='127.0.0.1'\nport={PORT}\n")
    if pg("pg_ctl", "status", "-s", "-D", DATA, check=False):
        pg("pg_ctl", "start", "-w", "-D", DATA, "-l", HOME / "postgres.log")
    secret = HOME / "app.secret"
    if not secret.exists():
        secret.write_text(secrets.token_hex(32), encoding="ascii")
    with psycopg.connect(host="127.0.0.1", port=PORT, dbname="postgres", user="localadmin",
                         password=password.read_text().strip(), autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='commons'").fetchone():
            db.execute(sql.SQL("CREATE ROLE commons LOGIN PASSWORD {}").format(
                sql.Literal(secret.read_text().strip())))
        if not db.execute("SELECT 1 FROM pg_database WHERE datname='commons'").fetchone():
            db.execute("CREATE DATABASE commons OWNER commons")
    with psycopg.connect(dsn()) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        print(db.execute("SELECT version(), current_database()").fetchone())


def dsn():
    if os.environ.get("COMMONS_DATABASE_URL"):
        return os.environ["COMMONS_DATABASE_URL"]
    return f"postgresql://commons:{(HOME/'app.secret').read_text().strip()}@127.0.0.1:{PORT}/commons"


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        pg("pg_ctl", "stop", "-D", DATA, "-m", "fast", "-w")
    else:
        start()
