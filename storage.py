"""Local family state. The input CSV is only ever opened for reading."""
from pathlib import Path
from contextlib import closing
import os
import secrets
from hashlib import sha256
import sqlite3
import uuid
from datetime import datetime

import pandas as pd

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "Data" / "SchoolSync_AB_PB.csv"
DB = Path(os.environ.get("SCHOOLSYNC_DB", ROOT / "family.sqlite3"))


DEMO = "Family Demo"
EXTENDED = "Extended Test Dataset"
UPLOADED = "My CSV"
OWNER_KEY = os.environ.get("SCHOOLSYNC_OWNER_KEY", "")


def new_workspace():
    return secrets.token_urlsafe(32)


def workspace_file(code):
    """The optional owner key explicitly unlocks the pre-workspace local files."""
    if len(OWNER_KEY)>=32 and secrets.compare_digest(code.encode(),OWNER_KEY.encode()):
        return DB
    digest=sha256(code.encode()).hexdigest()
    return DB.with_name(f"{DB.stem}_{digest}.sqlite3")


def can_resume(code):
    if not 32<=len(code)<=128:
        return False
    path=workspace_file(code)
    return path==DB or path.with_name(path.stem+"_demo.sqlite3").is_file() or path.is_file()


class Store:
    """Bind every read and callback to one session's selected file pair."""
    def __init__(self, dataset, upload=None, *, workspace=None):
        base=workspace_file(workspace) if workspace else DB
        if dataset==UPLOADED and upload:
            from family import read_upload
            self.csv=read_upload(upload)
            token=sha256(upload).hexdigest()
            self.db=base.with_name(f"{base.stem}_upload_{token}.sqlite3")
            return
        if dataset not in (DEMO,EXTENDED):
            raise ValueError("Unknown dataset")
        self.csv = CSV if dataset==EXTENDED else CSV.with_name("SchoolSync_Demo.csv")
        self.db = base if dataset==EXTENDED else base.with_name(base.stem+"_demo.sqlite3")
        if dataset==DEMO:
            self.demo_root=self.db
            if self.db.exists():
                with closing(connect(self.db)) as c:
                    version=c.execute("SELECT value FROM prefs WHERE key='demo_version'").fetchone()
                if version:
                    self.db=self.db.with_name(f"{self.db.stem}_{uuid.UUID(version[0]).hex}.sqlite3")

    def reset_demo(self):
        # Switch just this workspace to a fresh demo. Retain the old records.
        save_many({"demo_version":uuid.uuid4().hex},self.demo_root)

    def load(self):
        return load(self.csv,self.db)

    def save(self,key,value):
        save_many({key:value},self.db)

    def save_many(self,values):
        save_many(values,self.db)

    def insert(self,*args):
        return insert(*args,db=self.db)


def connect(db=None):
    con = sqlite3.connect(db or DB)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS prefs (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS notices (
          Communication_ID TEXT PRIMARY KEY, Date_Received TEXT, Time_Received TEXT,
          Source TEXT, Sender TEXT, Subject TEXT, Message TEXT, Child_Name TEXT, Attachment_Type TEXT);
    """)
    return con


def save(key, value):
    save_many({key:value})


def save_many(values,db=None):
    """Apply a reviewed set of changes together or roll it all back."""
    with closing(connect(db)) as c, c:
        c.executemany("INSERT OR REPLACE INTO prefs VALUES (?, ?)",
                      [(k,str(v)) for k,v in values.items()])


def load(csv=CSV,db=None):
    original = csv.copy() if isinstance(csv,pd.DataFrame) else pd.read_csv(csv, keep_default_na=False, dtype=str)
    with closing(connect(db)) as c:
        prefs = dict(c.execute("SELECT key,value FROM prefs"))
        extra = pd.read_sql_query("SELECT * FROM notices ORDER BY rowid", c)
    df = pd.concat([original, extra], ignore_index=True)
    df.Date_Received = pd.to_datetime(df.Date_Received).dt.date
    return prefs, df.sort_values(["Date_Received", "Time_Received"], kind="stable")


def insert(day, source, sender, subject, message, child,db=None):
    uid = "LOCAL-" + uuid.uuid4().hex[:12]
    with closing(connect(db)) as c, c:
        c.execute("INSERT INTO notices VALUES (?,?,?,?,?,?,?,?,?)",
                  (uid, day.isoformat(), datetime.now().strftime("%H:%M:%S"),
                   source, sender, subject, message, child, "None"))
    return uid
