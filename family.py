"""Validation and family-facing views. All dates use the selected planning day."""
import csv
from datetime import datetime
from io import StringIO
import re

import pandas as pd

from generate_data import COLUMNS
from planner import DAY, fmt, conflict_type
from reset import BILLS, activities, expense, owner, state_of, wording

LIMIT = 500


def read_upload(raw):
    """Accept only complete inbox rows. Keep the source bytes in this session."""
    if not raw or len(raw)>2*1024*1024:
        raise ValueError("Choose a nonempty CSV up to 2 MB.")
    try:
        text=raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Save your spreadsheet as CSV UTF-8, then upload it again.") from exc
    if "\0" in text:
        raise ValueError("The file must be plain UTF-8 CSV text.")
    reader=csv.reader(StringIO(text,newline=""),strict=True)
    header=[s.strip() for s in next(reader,[])]
    if len(header)!=len(COLUMNS) or set(header)!=set(COLUMNS):
        raise ValueError("Use the nine column names in the template. Each column must appear once.")
    rows=[]
    ids=set()
    for index,values in enumerate(reader,2):
        if not values:
            continue
        if len(rows)>=LIMIT:
            raise ValueError(f"Use up to {LIMIT} notices in one file.")
        if len(values)!=len(header):
            raise ValueError(f"Row {index} has the wrong number of fields. Quote text containing commas.")
        row=dict(zip(header,(v.strip() for v in values)))
        uid=row["Communication_ID"]
        if not uid or uid in ids or uid.startswith("LOCAL-"):
            raise ValueError(f"Row {index} needs a unique ID without the reserved LOCAL- prefix.")
        ids.add(uid)
        if row["Child_Name"] not in ("AB","PB","Both"):
            raise ValueError(f"Row {index} needs AB, PB or Both in Child_Name.")
        row["Attachment_Type"]=row["Attachment_Type"] or "None"
        if not all(row.values()):
            raise ValueError(f"Row {index} has a blank required field.")
        if any(len(v)>(6000 if k=="Message" else 220) for k,v in row.items()):
            raise ValueError(f"Row {index} is too long. Use up to 6,000 characters per message and 220 per other field.")
        try:
            day=datetime.strptime(row["Date_Received"],"%Y-%m-%d").date()
            if not 1900<=day.year<=2200:
                raise ValueError
            clock=row["Time_Received"]
            pattern="%H:%M:%S" if clock.count(":")==2 else "%H:%M"
            time=datetime.strptime(clock,pattern)
        except ValueError as exc:
            raise ValueError(f"Row {index} needs a date like 2026-12-13 and a 24-hour time like 17:30.") from exc
        row["Date_Received"]=day.isoformat()
        row["Time_Received"]=time.strftime(pattern)
        rows.append(row)
    if not rows:
        raise ValueError("The file has column names but no notices.")
    return pd.DataFrame(rows,columns=COLUMNS)


def backpack(tasks,prefs,ref):
    """Only school preparation for the next day, including completed rows."""
    return [x for x in tasks if x.day==ref+DAY and
            state_of(x,prefs,ref) in ("Upcoming","Completed","Optional") and
            (x.kind in ("Homework","Library","Prepare","Forms") or
             re.search(r"\b(bring|pack|return|wear|outfit|pajamas|school colors|sweater|hair day|supplies|worksheet|books?)\b",
                       wording(x),re.I))]


def impact(plan, active, kid, tasks, costs, prefs, ref):
    """Use receipt cutoff and child scope throughout. Count each repeat notice once."""
    visible=active if kid=="Both" else active[active.Child_Name.isin([kid,"Both"])]
    keys={x.key for x in tasks+costs}
    repeats=[uid for uid in visible.Communication_ID if plan.reminders.get(uid,set()) & keys]
    actions=[x for x in tasks if state_of(x,prefs,ref) in ("Upcoming","Overdue","Undated")
             and x.kind not in ("Review","Optional")]
    unpaid=[x for x in costs if expense(x,prefs,ref) in BILLS[:2]]
    return len(visible),repeats,actions,unpaid


def exceptions(actions,unpaid,prefs,ref):
    """One reason per responsibility. An unknown date never implies urgency."""
    for x in unpaid:
        if x.day and x.day<ref:
            yield "Overdue payment",x
    for x in actions:
        if x.day and x.day<=ref and not owner(x,prefs):
            yield "Unassigned · "+("overdue" if x.day<ref else "due today"),x
        elif x.day and ref<=x.day<=ref+6*DAY and re.search(r"\b(permission|trip) slips?\b",x.title,re.I):
            yield "Permission slip",x
    for x in actions+unpaid:
        if not x.day:
            yield "Missing deadline",x


def weekly_text(ref,kid,tasks,events,costs,conflicts,prefs,names):
    """Produce a standalone plain-text note. Never transmit or include whole notices."""
    end=ref+6*DAY
    lines=[f"SchoolSync  |  {ref:%b %d, %Y} – {end:%b %d, %Y}",
           "Family plan" if kid=="Both" else f"{kid} and shared activities"]
    def stamp(x):
        date=x.day.strftime("%a %b %d") if x.day else "Date needed"
        return " ".join(filter(None,[date,fmt(x.start)]))
    def section(label,items,empty):
        lines.extend(["",label.upper(),*["- "+i for i in items or [empty]]])
    def task(x):
        return f"{stamp(x)} · {x.child} · {wording(x)} ({names[owner(x,prefs)]})"
    open_items=[x for x in tasks if state_of(x,prefs,ref) in ("Upcoming","Overdue","Optional","Undated")]
    bag=backpack(open_items,prefs,ref)
    section("Tomorrow’s backpack",[task(x)+(" · optional" if x.kind=="Optional" else "") for x in bag],"Nothing left to pack.")
    section("Other open tasks",[task(x)+(" · overdue" if x.day<ref else " · optional" if x.kind=="Optional" else "")
            for x in open_items if x.day and x.day<=end and x not in bag],"No other dated tasks.")
    routine=[x for x in activities(ref,prefs,events) if x.kind=="Activity"]
    dated=sorted([x for x in events+routine if x.day and ref<=x.day<=end],
                 key=lambda x:(x.day,x.start if x.start is not None else 1440))
    section("Calendar",[f"{stamp(x)} · {x.child} · {x.title}"+(f" · {x.status}" if x.status else "") for x in dated],"No scheduled activities.")
    section("Timing to check",[f"{conflict_type(a,b)} · {stamp(a)} {a.title} / {stamp(b)} {b.title}"
            for k,(a,b) in conflicts.items() if prefs.get(k)!="1" and ref<=a.day<=end],"No unresolved overlaps.")
    payments=[x for x in costs if expense(x,prefs,ref) in BILLS[:2] and x.day and x.day<=end]
    section("Payments to verify",[f"{stamp(x)} · {x.child} · {x.title} · ${x.amount:,.2f} · {x.basis}" for x in payments],"No known payments due through this week.")
    section("Missing dates",[task(x) for x in open_items if not x.day]+
            [x.title+" · "+("price unknown" if x.amount is None else f"$"+f"{x.amount:,.2f}") for x in costs
             if not x.day and expense(x,prefs,ref) in (BILLS[1],BILLS[4])],"No dates to confirm.")
    return "\n".join(lines)+"\n"
