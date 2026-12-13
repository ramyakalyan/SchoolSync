"""SchoolSync • family workspace."""
import base64
import sqlite3
import csv
from family import backpack, read_upload, weekly_text, impact, exceptions
from generate_data import COLUMNS
from datetime import date, datetime
from html import escape as h

import plotly.express as px
import pandas as pd
import streamlit as st

from collections import Counter
import calendar
import storage
from reset import (GROUPS, BILLS, ROLES, DEFAULTS, wording, owner, priority, state_of,
                   proposals, focus, expense, activities, activity_name)
from planner import conflict_type
from planner import Plan, DAY, fmt

st.set_page_config(page_title="SchoolSync", page_icon=":material/send:", layout="wide")


@st.cache_data
def theme(version,reset):
    # Show only the right-hand backpack vignette inside a clipped CSS background.
    file="Sunday_Reset_Mockup.png" if reset else "Home_Banner.png"
    artwork = (storage.ROOT/"Assets"/file).read_bytes()
    selector=".st-key-resetbanner::before,.illustration" if reset else ".st-key-hero::before"
    data = base64.b64encode(artwork).decode()
    css = (storage.ROOT / "style.css").read_text(encoding="utf8")
    return "<style>"+css+selector+"{background-image:url('data:image/png;base64,"+data+"') !important}</style>"



state = st.session_state
state.setdefault("dataset",storage.DEMO)
if "workspace" not in state:
    state.workspace=storage.new_workspace()
store = storage.Store(state.dataset,state.get("uploaded_csv"),workspace=state.workspace)
prefs, inbox = store.load()
default_date=store.csv.Date_Received.max() if state.dataset==storage.UPLOADED else "2026-12-13"
today = date.fromisoformat(prefs.get("date",default_date))
active = inbox[inbox.Date_Received <= today]
plan = Plan(active)
state.setdefault("page","Sunday Reset")
state.setdefault("kid","Both")
# Handle the form result only after a full rerun has reloaded the active store.
saved_id=state.pop("saved_notice",None)
if saved_id:
    saved=inbox.loc[inbox.Communication_ID==saved_id]
    if len(saved)!=1:
        st.error(f"Could not verify {saved_id} in {state.dataset}. Check the inbox before submitting again.")
        saved_id=None
    else:
        state.page="School Inbox"
        row=saved.iloc[0]
        if state.kid!="Both" and row.Child_Name not in (state.kid,"Both"):
            state.kid="Both"
        for key in ("query","channel","sender","inchild","received","classification"):
            state.pop(key,None)
        note=f"Saved {saved_id} in {state.dataset}. Inbox filters reset."
        if row.Date_Received>today:
            note+=f" Preview only until the reference date reaches {row.Date_Received}."
        state.flash=note
st.markdown(theme((storage.ROOT/"style.css").stat().st_mtime,state.page=="Sunday Reset"),unsafe_allow_html=True)
names={"":"Unassigned","mom":prefs.get("mom","Parent 1"),"dad":prefs.get("dad","Parent 2"),
       "either":"Either parent","child":"Child with supervision"}
pages = {"Sunday Reset":"event_available","My Kids":"family_restroom","Action Center":"check_box",
         "Family Calendar":"calendar_month","School Inbox":"inbox"}
tools = {"Home":"home","Expenses":"account_balance_wallet","Settings":"settings"}
children = ["Both","AB","PB"]


def go(page):
    state.page = page
    state.pop("week",None)


def badge(child):
    return f'<span class="tag {child}">{child}</span>'


def title(text):
    st.html(f'<div class="title">{h(text)}</div>')


def short(day):
    return day.strftime("%a, %b %d").replace(" 0"," ") if day else "No date"


def stamp(x):
    span=fmt(x.start)
    if x.end is not None and span:
        span+="–"+fmt(x.end)
    return " · ".join(filter(None,[short(x.day),span]))


def done(x):
    return prefs.get(x.key)=="1"


def toggle(key):
    store.save(key, int(prefs.get(key)!="1"))


def visible(x):
    return state.kid=="Both" or x.child in [state.kid,"Both"]


def selected(items):
    return sorted(filter(visible,items.values()),key=lambda x:(x.day or date.max,x.kind=="Optional",x.start or 0))


tasks, events, costs = map(selected,[plan.tasks, plan.events, plan.costs])
conflicts = {k:v for k,v in plan.conflicts.items() if any(map(visible,v))}
week_end = today+6*DAY
OPEN=("Upcoming","Overdue","Optional","Undated")
opened=[x for x in tasks if state_of(x,prefs,today) in OPEN]
week_tasks=[x for x in opened if x.day and today<=x.day<=week_end]
tonight=focus(opened,today)
week_conflicts = [k for k,(a,b) in conflicts.items() if today<=a.day<=week_end and prefs.get(k)!="1"]
analyzed,repeats,actions,unpaid=impact(plan,active,state.kid,tasks,costs,prefs,today)


def originals(ids):
    for i in ids:
        row = inbox.loc[inbox.Communication_ID==i].iloc[0]
        st.html(f'<b>{h(row.Subject)}</b> {badge(row.Child_Name)}')
        st.caption(f"{i} · {row.Source} · {row.Sender} · {row.Date_Received} {row.Time_Received}")
        st.text(row.Message)
        if row.Attachment_Type!="None":
            st.caption("Attachment listed • "+row.Attachment_Type)
        st.divider()


def source(x):
    with st.popover("",icon=":material/article:",help="Original notices · "+", ".join(x.ids)):
        originals(x.ids)


@st.dialog("Add notice")
def add_notice():
    with st.form("new"):
        one,two = st.columns(2)
        kid = one.selectbox("Child",children,index=children.index(state.kid))
        day = two.date_input("Received",today)
        source_name = st.selectbox("Source",sorted(set(inbox.Source)|{"Other"}))
        sender = st.text_input("Sender",max_chars=90)
        subject = st.text_input("Subject",max_chars=110)
        body = st.text_area("Paste your notice",height=140,max_chars=6000)
        if st.form_submit_button("Save notice", type="primary"):
            if not body.strip():
                st.error("Enter a message first.")
                return
            try:
                state.saved_notice=store.insert(day,source_name,sender.strip() or "Family",
                                   subject.strip() or body.strip().splitlines()[0][:65],body.strip(),kid)
            except sqlite3.Error:
                st.error(f"Could not save to {state.dataset}. Your notice is still in this form. Check database access and try again.")
                return
            st.rerun()


def change_task(x,action,day=None):
    update={"wake:"+x.key:"","dismiss:"+x.key:0,x.key:0}
    if action=="activate":
        update["restore:"+x.key]=1
    if action=="dismiss":
        update["dismiss:"+x.key]=1
    elif action=="snooze":
        update["wake:"+x.key]=day.isoformat()
    store.save_many(update)


def assign(key,widget):
    store.save("owner:"+key,state[widget])


def task_row(x,context="",detail=False):
    st.divider()
    status=state_of(x,prefs,today)
    left,right,assignee,link=st.columns([5,1.1,2.35,1],vertical_alignment="center",gap="small")
    with left:
        if status in ("Dismissed","Snoozed","Archived"):
            st.write(wording(x))
        else:
            st.checkbox(wording(x),value=done(x),key=context+x.key,on_change=toggle,args=(x.key,),width="stretch")
        info=[stamp(x),x.status]
        if len(x.ids)>1:
            info.append(f"{len(x.ids)} notices combined")
        if status=="Snoozed":
            info.append("Returns "+prefs["wake:"+x.key])
        if status=="Overdue":
            info.append("Overdue")
        if detail:
            info.extend([x.kind,priority(x,today) if status in OPEN else status])
        elif x.kind=="Optional":
            info.append("Optional")
        st.caption(" · ".join(filter(None,info)))
    right.html(badge(x.child))
    widget="assign:"+context+x.key
    roles=list(names)
    current=owner(x,prefs)
    if state.get(widget)!=current:
        state[widget]=current
    assignee.selectbox("Assign "+wording(x),roles,
                       format_func=names.get,key=widget,label_visibility="collapsed",
                       on_change=assign,args=(x.key,widget))
    with link:
        with st.popover("",icon=":material/more_horiz:",help="Task options and original notices",key="tools:"+context+x.key):
            st.write(wording(x))
            prefix=context+x.key
            if status in ("Archived","Needs confirmation"):
                st.button("Restore archived task" if status=="Archived" else "Still needed",
                          key="activate:"+prefix,on_click=change_task,args=(x,"activate"))
            if status in ("Dismissed","Snoozed","Completed"):
                st.button({"Dismissed":"Restore task","Snoozed":"Show now","Completed":"Reopen"}[status],
                          key="restore:"+prefix,on_click=change_task,args=(x,"restore"))
            elif status!="Archived":
                wake=st.date_input("Remind me later",today+DAY,min_value=today+DAY,key="date:"+prefix)
                if x.day and wake>x.day:
                    st.caption("This reminder is after the deadline. The due date stays unchanged.")
                st.button("Set reminder",key="wake:"+prefix,on_click=change_task,args=(x,"snooze",wake))
                st.button("Not relevant",key="dismiss:"+prefix,on_click=change_task,args=(x,"dismiss"))
            with st.expander("Original communication"):
                originals(list(dict.fromkeys(x.ids+x.history_ids)))


def cost_state(x):
    return expense(x,prefs,today)


def money(n):
    return f"${n:,.2f}" if n is not None else "Price unknown"


def bill(x,context):
    st.divider()
    st.html(f'<div class="row"><b>{h(x.title)}</b><b>{money(x.amount)}</b></div>')
    st.html(f'<div class="small">{badge(x.child)} &nbsp; {h(x.basis)} · {stamp(x)} · {cost_state(x)}</div>')
    a,b=st.columns([5,1])
    a.checkbox("Paid",value=done(x),key=context+x.key,on_change=toggle,args=(x.key,))
    with b:
        source(x)


def conflict(key,context):
    a,b=conflicts[key]
    st.caption(conflict_type(a,b)+" · "+short(a.day)+" · "+("Confirm the exact time" if None in (a.start,b.start) else "Overlapping times"))
    for x in (a,b):
        st.html(f'<div class="row"><span>{badge(x.child)} &nbsp; {h(x.title)}</span><b>{fmt(x.start) or "Evening"}</b></div>')
    if None in (a.start,b.start):
        vague=a if a.start is None else b
        st.write(f"The start time for {vague.title} is missing. Confirm before changing plans.")
    with st.expander("Review notices"):
        originals(list(dict.fromkeys(a.ids+b.ids)))
    if st.button("Reopen conflict" if prefs.get(key)=="1" else "Mark resolved →",key=context+key,
                 type="tertiary"):
        toggle(key)
        st.rerun()


def line(x):
    status = (money(x.amount)+" · "+cost_state(x)) if x.kind=="Expense" else "Completed" if done(x) else x.status
    st.html(f'<div class="row"><span>{badge(x.child)} &nbsp; {h(wording(x))}</span><b>{stamp(x)}</b></div>'
            f'<div class="small">{h(status)}</div>')


def assigned_week():
    return [x for x in plan.tasks.values() if x.day and x.day<=week_end and state_of(x,prefs,today) in OPEN]


@st.dialog("Share the load",width="large")
def share():
    pool=assigned_week()
    unassigned=[x for x in pool if visible(x) and not owner(x,prefs)]
    if not unassigned:
        st.info("All visible tasks this week are assigned. Use the dropdown beside a task to reassign it.")
        return
    first=[x for x in tonight if x in unassigned] or unassigned[:4]
    selected=first
    if len(unassigned)>len(first):
        if st.checkbox(f"Include all {len(unassigned)} unassigned tasks this week"):
            selected=unassigned
    choices=proposals([x for x in pool if owner(x,prefs) or x in selected],prefs,plan.conflicts)
    st.caption("Homework, practice, shopping and pickup count twice. Other tasks count once. We favor the lighter load, avoid identical times when possible and spread tasks on conflict days. Existing assignments stay in place.")
    changes={}
    with st.form("preview"):
        for x in selected:
            a,b=st.columns([3,2],vertical_alignment="center")
            a.write(f"{short(x.day)} · {x.child} · {wording(x)}")
            role=b.selectbox("Suggested caregiver",list(names),index=list(names).index(choices[x.key]),
                             format_func=names.get,key="suggest:"+x.key,label_visibility="collapsed")
            if role:
                changes["owner:"+x.key]=role
        if st.form_submit_button("Apply assignments",type="primary"):
            store.save_many(changes)
            state.flash=f"Saved {len(changes)} assignments."
            st.rerun()


def workload():
    pool=[x for x in assigned_week() if visible(x)]
    if not pool:
        return
    counts=Counter(owner(x,prefs) for x in pool)
    colors=["#dddbea","#9478e6","#ffaf84","#879ede","#63b5ab"]
    bars=[]
    labels=[]
    for (role,label),color in zip(names.items(),colors):
        if counts[role]:
            bars.append(f'<span style="background:{color};width:{100*counts[role]/len(pool)}%"></span>')
            labels.append(f'<span><i style="background:{color}"></i>{h(label)} {counts[role]}</span>')
    st.html('<div class="loadbar">'+''.join(bars)+'</div><div class="legend">This week &nbsp; '+''.join(labels)+'</div>')


def urgent_summary():
    late=sum(state_of(x,prefs,today)=="Overdue" for x in tasks)
    due=sum(x.day==today and state_of(x,prefs,today)=="Upcoming" for x in tasks)
    if late or due:
        st.html(f'<div class="urgent">{late} overdue · {due} due today</div>')


def view_all(status="All"):
    go("Action Center")
    state["task_filter"]=status
    state["type_filter"]="All"


def exceptions_panel():
    uncertain=[x for x in events if x.day and today<=x.day<=week_end and x.start is None and
               x.status not in ("Cancelled","Absent") and not any(x in pair for pair in conflicts.values())]
    with st.container(key="conflicts"):
        title("What did I almost miss?")
        checks=list(exceptions(actions,unpaid,prefs,today))
        def insight(reason,x):
            amount=f" · {money(x.amount)}" if x.amount is not None else ""
            when=short(x.day) if x.day else wording(x)
            with st.expander(f"{reason} · {x.child} · {when}{amount}",icon=":material/article:"):
                st.text(wording(x))
                originals(x.ids)
        if not checks and not week_conflicts:
            st.write("No outstanding alerts for this view.")
        for reason,x in checks[:3]:
            insight(reason,x)
        for key in week_conflicts:
            conflict(key,"reset")
        if len(checks)>3:
            with st.expander(f"Review {len(checks)-3} more alerts"):
                for reason,x in checks[3:]:
                    insight(reason,x)
        if uncertain:
            with st.expander(f"Confirm missing times ({len(uncertain)})"):
                for x in uncertain:
                    line(x)
                    source(x)
        st.button("Open family calendar →",on_click=open_week,type="tertiary")


def activity_strip():
    cards=[]
    scheduled=activities(today,prefs,events)
    for x in scheduled:
        name=activity_name(x.title)
        if name in DEFAULTS[:6]:
            index=DEFAULTS.index(name)
            # A small illustration window, independent of all dates and labels.
            pos=(302+index*201)*100/(1536-190)
            art=f'<div class="illustration" style="background-position:{pos}% 89.45%"></div>'
        else:
            art=f'<div class="initial">{h(name[0].upper())}</div>'
        note=" · ".join(filter(None,[fmt(x.start),x.status if x.status!="Weekly" else "",x.child if x.child!="Both" else ""]))
        cards.append(f'<div class="activity"><b>{short(x.day)}</b>{art}<strong>{h(name)}</strong><small>{h(note)}</small></div>')
    with st.container(key="activities"):
        title("This week’s activities")
        if cards:
            st.html('<div class="strip">'+''.join(cards)+'</div>')
        else:
            st.caption("No weekly classes scheduled.")
        if any(x.start is None and x.status not in ("Cancelled","Absent") for x in scheduled):
            st.caption("Cards without a time follow the weekly routine or need confirmation. Check the calendar for notices.")


def briefing():
    lines=[]
    if tonight:
        x=tonight[0]
        label=wording(x)
        timing="past due" if x.day<today else short(x.day)
        lines.append(f"Start here for {x.child if x.child!='Both' else 'both girls'} ({timing}) — {label.rstrip('.')}.")
    else:
        lines.append("There’s nothing on tonight’s checklist.")
    changes=[f"{x.day:%A}’s {x.title.lower()} "+("is cancelled" if x.status=="Cancelled" else
             "now starts at "+fmt(x.start) if x.start is not None else "has moved") for x in events
             if x.day and today<=x.day<=week_end and x.status in ("Cancelled","Rescheduled")]
    if changes:
        lines.append(". ".join(changes[:2])+".")
    revisions=[x for x in week_tasks if x.status.startswith("Revised")]
    if revisions:
        x=revisions[0]
        lines.append(f"The deadline changed. {wording(x)} by {stamp(x)}.")
    if week_conflicts:
        a,b=conflicts[week_conflicts[0]]
        verb="overlap" if conflict_type(a,b)=="Confirmed conflict" else "may overlap"
        lines.append(f"{a.title} and {b.title.lower()} {verb} on {a.day:%A}.")
    bills=[x for x in costs if cost_state(x) in BILLS[:2] and x.amount is not None]
    if bills:
        overdue=sum(x.amount for x in bills if cost_state(x)==BILLS[0])
        lines.append(f"Please verify {money(sum(x.amount for x in bills))} in listed charges"+
                     (f", including {money(overdue)} past due." if overdue else "."))
    st.html('<div class="briefing">'+h(" ".join(lines))+'</div>')


def confirmation_panel():
    pending=[x for x in tasks if state_of(x,prefs,today)=="Needs confirmation"]
    if pending:
        with st.expander(f"A few things to confirm ({len(pending)})"):
            st.caption("Check off anything already done. Use the menu to keep an item active or dismiss it.")
            for x in pending:
                task_row(x,"confirm")


def use_dataset(selection):
    uploaded=state.get("uploaded_csv")
    workspace=state.workspace
    state.clear()
    state.workspace=workspace
    if uploaded:
        state.uploaded_csv=uploaded
    state.dataset=selection
    state.page="Sunday Reset"
    state.flash=f"Now using {selection}."


@st.dialog("Open a family CSV",width="large")
def upload_dialog():
    st.write("Use a separate inbox for your notices. Neither built-in dataset will change.")
    st.caption("UTF-8 CSV · up to 500 rows and 2 MB · one unique ID per message · AB, PB or Both")
    st.download_button("Download CSV template",",".join(COLUMNS)+"\r\n",file_name="SchoolSync_template.csv",
                       mime="text/csv",icon=":material/download:",on_click="ignore")
    file=st.file_uploader("Choose a CSV",type=["csv"],key="family_upload")
    if not file:
        return
    data=file.getvalue()
    try:
        sample=read_upload(data)
        # Validate planning too, before changing the current session.
        preview=sample.copy()
        preview.Date_Received=pd.to_datetime(preview.Date_Received).dt.date
        Plan(preview.sort_values(["Date_Received","Time_Received"]))
    except (csv.Error,ValueError,OverflowError,IndexError) as error:
        st.error(f"Could not open this file. {error}")
        return
    st.success(f"{len(sample)} notices · {sample.Date_Received.min()} through {sample.Date_Received.max()}")
    st.dataframe(sample[["Child_Name","Date_Received","Subject"]].head(3),hide_index=True,width="stretch")
    st.caption("Starts at the latest receipt date. Save your private code in Settings. To resume, restore your workspace and upload the same file.")
    if st.button("Open this inbox",type="primary"):
        state.uploaded_csv=data
        use_dataset(storage.UPLOADED)
        st.rerun()


@st.dialog("Weekly family summary",width="large")
def summary_dialog():
    note=weekly_text(today,state.kid,tasks,events,costs,conflicts,prefs,names)
    if state.dataset!=storage.UPLOADED:
        note="Demo week · "+note
    st.caption("Review names, activities and payment details before sharing. Only the selected family view is included.")
    st.download_button("Download summary",note,file_name=f"SchoolSync-{today}.txt",
                       mime="text/plain",type="primary",icon=":material/download:",on_click="ignore")
    st.code(note,language=None,wrap_lines=True)
    st.html("""<button id="copy-week" type="button">Copy weekly summary</button>
    <span role="status" id="copy-result"></span>
    <script>(() => {
      const btn=document.getElementById('copy-week');
      btn.onclick=async () => {
        const result=document.getElementById('copy-result');
        try {
          const bytes=Uint8Array.from(atob('PAYLOAD'),c=>c.charCodeAt(0));
          await navigator.clipboard.writeText(new TextDecoder().decode(bytes));
          result.textContent=' Copied!';
        } catch { result.textContent=' Select the summary above and copy it manually.'; }
      };
    })()</script>""".replace("PAYLOAD",base64.b64encode(note.encode()).decode()),unsafe_allow_javascript=True)


def pick_child(child):
    state.kid=child
    state.pop("inchild",None)


def progress(items):
    eligible=[x for x in items if x.day and today<=x.day<=week_end and
              state_of(x,prefs,today) in ("Completed","Upcoming","Optional")]
    complete=sum(done(x) for x in eligible)
    st.progress(complete/len(eligible) if eligible else 0.0,
                text=f"{complete} of {len(eligible)} tasks complete" if eligible else "No dated tasks this week")


def child_page():
    st.caption("Select a child to include shared plans. The family view counts shared tasks once.")
    options=st.columns(3)
    for col,kid in zip(options,children):
        col.button("Together" if kid=="Both" else f"{kid} + shared",key="view"+kid,
                   type="primary" if kid==state.kid else "secondary",on_click=pick_child,args=(kid,),width="stretch")
    groups=["AB","PB","Both"] if state.kid=="Both" else [state.kid,"Both"]
    for col,kid in zip(st.columns(len(groups)),groups):
        with col, st.container(key="profile"+kid):
            group=[x for x in tasks if x.child==kid]
            todo=[x for x in opened if x.child==kid and x.day and x.day<=week_end]
            st.html(f'<div class="row"><span class="portrait {kid}">{kid if kid!="Both" else "AB + PB"}</span><b>{len(todo)} open</b></div>')
            progress(group)
            if todo:
                st.caption("Next to do · "+stamp(todo[0]))
                st.text(wording(todo[0]))
            else:
                st.caption("No outstanding deadlines through this week.")
    left,right=st.columns([1.55,1])
    with left, st.container(key="kidtasks"):
        title("This week’s responsibilities")
        choices=[x for x in opened if x.day and x.day<=week_end]
        for x in choices[:4]:
            task_row(x,"kids")
        if not choices:
            st.caption("Nothing due through this week.")
        if len(choices)>4:
            with st.expander(f"Show {len(choices)-4} more"):
                for x in choices[4:]:
                    task_row(x,"kids")
        st.button("View all tasks ↗",on_click=view_all,type="tertiary")
    with right:
        with st.container(border=True):
            title("Dates to remember")
            upcoming=[x for x in events if x.day and today<=x.day<=week_end]
            for x in upcoming[:4]:
                st.divider()
                line(x)
            if not upcoming:
                st.caption("No dated events in this view.")
            st.button("Open calendar →",on_click=go,args=("Family Calendar",),type="tertiary")
        deadlines()


def deadlines():
    missing=[x for x in opened if not x.day]
    bills=[x for x in costs if not x.day and cost_state(x) in (BILLS[1],BILLS[4])]
    # One source may describe both the supply and its missing price.
    seen={uid for x in missing for uid in x.ids}
    pending=missing+[x for x in bills if not seen.intersection(x.ids)]
    if pending:
        with st.container(key="missing"):
            title("Missing deadlines")
            st.caption("These requests have no clear due date. Check the original before making plans.")
            with st.expander(f"Review {len(pending)} undated items"):
                for x in pending:
                    st.text(wording(x))
                    source(x)


def backpack_panel():
    with st.container(key="pack"):
        bag=backpack(tasks,prefs,today)
        ready=sum(done(x) for x in bag)
        st.html(f'<div class="row"><div class="title">Tomorrow’s Backpack</div><span class="tag">{ready} / {len(bag)}</span></div>')
        if bag:
            st.progress(ready/len(bag))
            for x in bag[:4]:
                task_row(x,"pack")
            if len(bag)>4:
                with st.expander(f"More for tomorrow ({len(bag)-4})"):
                    for x in bag[4:]:
                        task_row(x,"pack")
        else:
            st.caption("No packing or school preparation requests for tomorrow.")
        st.caption("Checking an item completes the same task in Action Center.")
    return bag


@st.dialog("Consolidated reminders")
def show_repeats():
    st.caption("Repeated requests count once per message. Changes to dates or prices are excluded.")
    if not repeats:
        st.write("No repeat reminders in this view.")
    for uid in repeats:
        matches=[x for x in tasks+costs if x.key in plan.reminders[uid]]
        st.text(" · ".join(dict.fromkeys(wording(x) for x in matches)))
        originals(list(dict.fromkeys(i for x in matches for i in x.ids[:x.ids.index(uid)+1])))


def analyzed_inbox():
    go("School Inbox")
    for key in ("query","channel","sender","inchild","received","classification"):
        state.pop(key,None)
    state["received"]=(min(active.Date_Received.min(),today),today) if len(active) else (today,today)


def impact_strip():
    with st.container(key="impact"):
        a,b,c,d=st.columns(4,gap="small")
        a.button(f"**{analyzed}**  \nMessages analyzed",on_click=analyzed_inbox,width="stretch")
        if b.button(f"**{len(repeats)}**  \nDuplicate reminders consolidated",width="stretch"):
            show_repeats()
        c.button(f"**{len(actions)}**  \nActionable tasks identified",on_click=view_all,args=("Actionable",),
                 help="Open required tasks, including those without dates.",width="stretch")
        d.button(f"**{money(sum(x.amount for x in unpaid))}**  \nOutstanding payments",
                 help="Unpaid required amounts across all dates. Optional and unknown prices excluded.",
                 on_click=go,args=("Expenses",),width="stretch")


def weekly():
    tomorrow=today+DAY
    bag=backpack(tasks,prefs,today)
    ready=sum(done(x) for x in bag)
    subtitle=f"{ready} of {len(bag)} ready for tomorrow" if bag else "No packing requests for tomorrow"
    with st.container(key="resetbanner"):
        st.html(f'<div class="eyebrow">WEEKLY PLANNER &nbsp; / &nbsp; {state.kid if state.kid!="Both" else "FAMILY"}</div>'
                f'<div class="resettitle">Ready for {tomorrow:%A}?</div>'
                f'<div class="resetcopy">{subtitle}</div>')
        if st.button("Share weekly summary",icon=":material/ios_share:",type="primary"):
            summary_dialog()
    impact_strip()
    left,right=st.columns([1.55,1],gap="medium")
    with left:
        urgent_summary()
        backpack_panel()
        with st.container(key="tonight"):
            a,b=st.columns([1.55,1],vertical_alignment="center")
            with a:
                title("Next on the list")
            if b.button("Share the load",icon=":material/group:",type="tertiary"):
                share()
            rest=[x for x in opened if x not in bag and x.day and x.day<=week_end and x.kind!="Shopping"]
            front=rest[:max(0,5-min(4,len(bag)))]
            for x in front:
                task_row(x,"reset")
            if not rest:
                st.caption("Nothing else due this week.")
            workload()
            if rest[len(front):]:
                with st.expander(f"Review remaining tasks ({len(rest)-len(front)})"):
                    for label in GROUPS:
                        group=[x for x in rest[len(front):] if priority(x,today)==label]
                        if group:
                            title(label)
                            for x in group:
                                task_row(x,"rest")
            confirmation_panel()
            st.button(f"{len(week_tasks)} open this week",icon=":material/task_alt:",on_click=view_all,args=("This week",),type="tertiary")
            st.button("View all tasks ↗",type="tertiary",on_click=view_all)
    with right:
        exceptions_panel()
        with st.container(key="bills"):
            title("Payments to verify")
            pending=[x for x in costs if cost_state(x) in BILLS[:2]]
            if not pending:
                st.caption("No outstanding required payments.")
            for x in pending[:2]:
                bill(x,"reset")
            if len(pending)>2:
                with st.expander(f"Other payments ({len(pending)-2})"):
                    for x in pending[2:]:
                        bill(x,"reset")
            st.button("View expenses →",type="tertiary",on_click=go,args=("Expenses",))
    activity_strip()
    with st.expander("Family briefing and deadlines"):
        briefing()
        for x in sorted(week_tasks+events,key=lambda x:x.day or date.max):
            if x.day and today<=x.day<=week_end:
                line(x)
    with st.container(border=True):
        title("Shopping & supplies")
        shop=[x for x in opened if x.kind=="Shopping" and (not x.day or x.day<=week_end)]
        for x in shop:
            task_row(x,"shop")
        extras=[x for x in costs if cost_state(x) in (BILLS[2],BILLS[4])]
        if extras:
            with st.expander("Optional purchases and unknown prices"):
                for x in extras:
                    bill(x,"supplies")
        if not shop and not extras:
            st.caption("No shopping requests.")


def open_week():
    go("Family Calendar")
    state.week=today


def home():
    with st.container(key="hero"):
        n=len(week_tasks)
        m=len(week_conflicts)
        heading="Sunday Reset" if today.weekday()==6 else "Weekly Reset"
        st.html(f'<div class="eyebrow">✧ &nbsp; WEEKLY PLANNER</div><div class="hero-title">{heading}</div>'
                f'<div class="hero-copy">{n} open {"task" if n==1 else "tasks"} · {m} {"conflict" if m==1 else "conflicts"} to review</div>')
        st.button("Plan my week  →",type="primary",on_click=go,args=("Sunday Reset",))
    left,right=st.columns([1.43,1],gap="medium")
    with left:
        with st.container(key="prep"):
            a,b=st.columns([3,1],vertical_alignment="center")
            with a:
                title("Prepare for the week")
            b.button("View all ↗",type="tertiary",on_click=go,args=("Action Center",))
            urgent_summary()
            group=tonight
            for x in group[:5]:
                task_row(x,"home")
            if not group:
                st.caption("Your next seven days are clear.")
        with st.container(key="shortcut"):
            count=sum(state.kid in ("Both",r.Child_Name) or r.Child_Name=="Both" for r in active.itertuples() if r.Communication_ID in plan.review)
            st.button(f"Review {count} unclear notices   →",icon=":material/manage_search:",type="tertiary",
                      on_click=go_review,width="stretch")
    with right:
        with st.container(key="conflicts"):
            title("⚠  Schedule conflicts")
            if week_conflicts:
                for k in week_conflicts:
                    conflict(k,"home")
            else:
                st.caption("No unresolved overlaps in the next seven days.")
                st.button("Review calendar →",type="tertiary",on_click=go,args=("Family Calendar",))
        with st.container(key="bills"):
            title("Payments to verify")
            unpaid=[x for x in costs if not done(x)]
            for x in sorted(unpaid,key=lambda x:BILLS.index(cost_state(x)))[:4]:
                bill(x,"home")
            if not unpaid:
                st.caption("No open payments.")
            st.button("All expenses →",type="tertiary",on_click=go,args=("Expenses",))


def go_review():
    go("School Inbox")
    state["classification"]="Review"
    for k in ["query","sender","channel","received","inchild"]:
        state.pop(k,None)

def smart_inbox():
    # A manually entered notice is visible immediately. Only the planning
    # snapshot and the synthetic timeline are limited by the reference date.
    manual=inbox.Communication_ID.str.startswith("LOCAL-")
    df = inbox.copy() if prefs.get("full")=="1" else inbox.loc[manual | (inbox.Date_Received<=today)].copy()
    tags = Plan(df) if len(df)>len(active) else plan
    if state.kid!="Both":
        df=df[df.Child_Name.isin([state.kid,"Both"])]
    if st.button("Upload CSV",icon=":material/upload_file:"):
        upload_dialog()
    query=st.text_input("Search messages",placeholder="Search by subject, sender, ID or message",key="query")
    a,b,c=st.columns(3)
    channel=a.selectbox("Source",["All",*sorted(df.Source.unique())],key="channel")
    sender=b.selectbox("Sender",["All",*sorted(df.Sender.unique())],key="sender")
    child=c.selectbox("Child label",["All",*children],key="inchild")
    a,b=st.columns(2)
    dates=a.date_input("Received range",value=(),key="received")
    label=b.selectbox("Show",["All","Actionable","Information","Review"],key="classification")
    if dates:
        df=df[df.Date_Received.between(dates[0],dates[-1])]
    for col,val in [("Child_Name",child),("Source",channel),("Sender",sender)]:
        if val!="All":
            df=df[df[col]==val]
    if query:
        df=df[df.astype(str).agg(" ".join,axis=1).str.contains(query,case=False,regex=False)] if len(df) else df
    def classify(uid):
        return "Actionable" if uid in tags.actions else "Review" if uid in tags.review else "Information"
    records=[r for r in df.iloc[::-1].itertuples() if label=="All" or label==classify(r.Communication_ID)
             or label=="Review" and r.Communication_ID in tags.review]
    if saved_id:
        records.sort(key=lambda r:r.Communication_ID!=saved_id)
    scope="Full inbox" if prefs.get("full")=="1" else "All manual notices and sample data through "+short(today)
    st.caption(f"{len(records)} notices · {scope} · Future notices are preview only")
    if not records:
        st.info("No matching messages. Try clearing a filter.")
    for r in records:
        uid=r.Communication_ID
        tag=classify(uid)
        icon=":material/attach_file:" if r.Attachment_Type!="None" else ":material/mail:"
        if r.Date_Received>today:
            tag+=" · Preview"
        with st.expander(f"{short(r.Date_Received)}  ·  {r.Child_Name}  ·  {r.Subject}  ·  {tag}",icon=icon,expanded=uid==saved_id):
            if uid in tags.review:
                st.warning(tags.review[uid])
            if r.Date_Received>today:
                st.caption("Future notice • preview only")
            originals([uid])


def action_center():
    urgent_summary()
    progress(tasks)
    deadlines()
    a,b=st.columns(2)
    status=a.selectbox("Status",["Upcoming","This week","Actionable","Overdue","Needs confirmation","Undated","Optional","Archived","Completed","Snoozed","Dismissed","All"],key="task_filter")
    cat=b.selectbox("Type",["All",*sorted({x.kind for x in tasks})],key="type_filter")
    scope={"This week":week_tasks,"Actionable":actions}.get(status,tasks)
    matches=[x for x in scope if status in ("All","This week","Actionable",state_of(x,prefs,today)) and cat in ("All",x.kind)]
    st.caption(f"{len(matches)} tasks · Use the three dots for reminders, dismissals and original notices.")
    with st.container(border=True):
        if not matches:
            st.info("No tasks in this view.")
        budget=4
        for label in (*GROUPS,"Beyond this week","Needs confirmation","Archived","Snoozed","Dismissed","Completed"):
            def section(x):
                current=state_of(x,prefs,today)
                if current not in OPEN:
                    return current
                return "Beyond this week" if x.day and x.day>week_end else priority(x,today)
            group=[x for x in matches if section(x)==label]
            if not group:
                continue
            if budget:
                title(label)
            for x in group[:budget]:
                task_row(x,"center",True)
            if len(group)>budget:
                with st.expander(f"{label} · {len(group)-budget} more"):
                    for x in group[budget:]:
                        task_row(x,"center",True)
            budget=max(0,budget-len(group))


def calendar_view():
    state.setdefault("week",today if today.weekday()==6 else today-today.weekday()*DAY)
    def shift(n):
        state.week=state.week+7*n*DAY if n else today if today.weekday()==6 else today-today.weekday()*DAY
    a,b,c=st.columns(3)
    for col,label,n in [(a,"← Previous", -1),(b,"Reference week",0),(c,"Next →",1)]:
        col.button(label,on_click=shift,args=(n,),width="stretch")
    start=state.week
    title(f"{short(start)} – {short(start+6*DAY)}, {(start+6*DAY).year}")
    keys=[k for k,(a,b) in conflicts.items() if start<=a.day<start+7*DAY]
    tiles=[]
    for i in range(7):
        d=start+DAY*i
        items=sum(x.day==d and x.status not in ("Cancelled","Absent") for x in events)
        due=sum(x.day==d for x in opened)
        attention=any(conflicts[k][0].day==d and prefs.get(k)!="1" for k in keys)
        skin="clash" if attention else "selectedday" if d==today else ""
        tiles.append(f'<div class="daytile {skin}"><small>{d:%a}</small><b>{d.day}</b><span>{items} events</span><span>{due} tasks</span></div>')
    st.html('<div class="weekstrip">'+''.join(tiles)+'</div>')
    for k in keys:
        with st.container(border=True):
            title("Resolved" if prefs.get(k)=="1" else conflict_type(*conflicts[k]))
            conflict(k,"cal")
    routine=[x for x in activities(start,prefs,events) if x.kind=="Activity"]
    for i in range(7):
        day=start+DAY*i
        with st.container(border=True):
            title(day.strftime("%A  ·  %b %d")+("   •   Reference day" if day==today else ""))
            group=sorted([x for x in events+routine+tasks+costs if x.day==day and state_of(x,prefs,today) not in ("Dismissed","Snoozed")],key=lambda x:x.start if x.start is not None else 1440)
            if not group:
                st.caption("No notices for this day.")
            for x in group:
                left,right=st.columns([9,1])
                with left:
                    label=cost_state(x) if x in costs else x.kind if x in events+routine else "Deadline"
                    st.caption(state_of(x,prefs,today) if x in tasks and state_of(x,prefs,today) in ("Archived","Needs confirmation") else label)
                    line(x)
                if x.ids:
                    with right:
                        source(x)


def expenses():
    if not costs:
        st.info("No expenses found for this selection.")
        return
    totals=pd.DataFrame([{"Status":cost_state(x),"Amount":x.amount} for x in costs if x.amount is not None],columns=["Status","Amount"])
    totals=totals.groupby("Status",as_index=False).Amount.sum()
    st.caption("Family totals for matching notices. Shared charges include both children. Unknown prices are excluded.")
    if not totals.empty:
        chart=px.bar(totals,x="Amount",y="Status",color="Status",orientation="h",text="Amount",
                     color_discrete_map={"Paid":"#448b7c","Overdue unpaid":"#bf521d","Upcoming payments":"#6453bd","Optional purchases":"#f9aa76"})
        chart.update_traces(texttemplate="$%{text:,.2f}",textposition="outside",cliponaxis=False)
        chart.update_layout(height=210,showlegend=False,margin=dict(l=0,r=75,t=8,b=0),plot_bgcolor="white",
                            xaxis=dict(title=None,tickprefix="$"),yaxis_title=None)
        st.plotly_chart(chart,width="stretch",config={"displayModeBar":False})
    for label in BILLS:
        group=[x for x in costs if cost_state(x)==label]
        with st.expander(f"{label} · {len(group)}",expanded=bool(group) and label!=BILLS[3]):
            for x in group:
                bill(x,"expenses")
            if not group:
                st.caption("Nothing in this group.")


def switch_dataset():
    selection=state.dataset_picker
    use_dataset(selection)
    state.page="Settings"
    state.flash=f"Now using {selection}."


@st.dialog("Reset Family Demo?")
def reset_dialog():
    st.write("Start again on December 13, 2026 with the original sample messages. Your current demo decisions and added notices will be set aside. Other datasets stay unchanged.")
    if st.button("Start fresh demo",type="primary"):
        store.reset_demo()
        use_dataset(storage.DEMO)
        st.rerun()


def workspace_controls():
    with st.expander("Private workspace · save or restore"):
        st.write("New sessions start separately. Keep this private code to return after closing or refreshing. Anyone with the code can open your saved work.")
        if st.button("Show my private code"):
            st.code(state.workspace,language=None)
        with st.form("resume",clear_on_submit=True):
            code=st.text_input("Private code",type="password",max_chars=128).strip()
            if st.form_submit_button("Restore workspace"):
                if storage.can_resume(code):
                    state.clear()
                    state.workspace=code
                    state.flash="Workspace restored. For My CSV, upload the same file again."
                    st.rerun()
                else:
                    st.error("No matching workspace on this server. Check the code.")


def settings():
    options=[storage.DEMO,storage.EXTENDED]+([storage.UPLOADED] if state.get("uploaded_csv") else [])
    st.selectbox("Dataset",options,index=options.index(state.dataset),
                 key="dataset_picker",on_change=switch_dataset,
                 help="Switch immediately. Each dataset has separate settings, notices and saved decisions.")
    if st.button("Upload CSV",icon=":material/upload_file:"):
        upload_dialog()
    if state.dataset==storage.DEMO and st.button("Reset demo",icon=":material/restart_alt:"):
        reset_dialog()
    with st.container(border=True):
        title("Planning date")
        st.write("Planning uses only messages received by the end of the reference date.")
        day=st.date_input("Reference date",today)
        full=st.checkbox("Show the entire dataset in School Inbox",prefs.get("full")=="1")
        title("Caregivers")
        a,b=st.columns(2)
        mom=a.text_input("First caregiver",names["mom"],max_chars=32).strip()
        dad=b.text_input("Second caregiver",names["dad"],max_chars=32).strip()
        title("Weekly activities")
        st.caption("Enter one class per day. Leave a day blank for no regular class. Dated notices override the routine.")
        edits={}
        for i,label in enumerate(DEFAULTS):
            k=f"class:{i}"
            edits[k]=st.text_input(calendar.day_name[i],prefs.get(k,label),max_chars=40).strip()
        if st.button("Save settings",type="primary"):
            if not mom or not dad or len({v.casefold() for v in [mom,dad,names[""],names["either"],names["child"]]})!=5:
                st.error("Use two different caregiver names, distinct from the shared choices.")
                return
            store.save_many({**edits,"mom":mom,"dad":dad})
            store.save("date",day.isoformat())
            store.save("full",int(full))
            state.pop("week",None)
            state.flash="Settings saved."
            st.rerun()
    st.caption("Both shows the whole family. AB and PB include shared notices. Status changes persist when you change dates.")
    workspace_controls()
    st.caption("English keyword and date rules run locally. Check ambiguous notices against the originals. No AI or external messaging services.")


with st.sidebar:
    st.html('<div class="brand"><span class="plane"></span>SchoolSync</div>')
    st.html('<div class="kicker">Family</div>')
    st.caption(state.dataset+" · Private session")
    for page,icon in pages.items():
        st.button(page,icon=f":material/{icon}:",type="primary" if page==state.page else "secondary",
                  width="stretch",on_click=go,args=(page,))
    st.divider()
    st.html('<div class="kicker">Children</div>')
    for kid in ["AB","PB","Both"]:
        a,b=st.columns([1,3],vertical_alignment="center")
        a.html(badge(kid))
        if b.button(kid,type="primary" if state.kid==kid else "secondary",width="stretch"):
            pick_child(kid)
            st.rerun()
    st.divider()
    st.html('<div class="kicker">Tools</div>')
    for page,icon in tools.items():
        st.button(page,icon=f":material/{icon}:",width="stretch",on_click=go,args=(page,),
                  type="primary" if state.page==page else "secondary")

hour=datetime.now().hour
greeting="morning" if hour<12 else "afternoon" if hour<17 else "evening"
welcome=f"Good {greeting}, {h(names['mom'])}" if prefs.get("mom") else f"Good {greeting}"
heading=welcome if state.page=="Home" else state.page
date_label="Planning date" if state.dataset==storage.UPLOADED else "Demo date"
date_info=f"{date_label} · {today:%b %d, %Y}"
a,b=st.columns([3,1],vertical_alignment="center")
if state.page=="Sunday Reset":
    a.html(f'<div class="heading">{heading}</div><div class="date">{welcome} &nbsp; · &nbsp; {date_label} &nbsp; {today:%b %d, %Y} &nbsp; · &nbsp; Through {week_end:%b %d}</div>')
    if b.button("Add notice",icon=":material/add:",width="stretch"):
        add_notice()
else:
    a.html(f'<div class="date">{date_info} · {today:%A}</div><div class="heading">{heading}</div>')
    if b.button("Add notice",icon=":material/add:",type="primary",width="stretch"):
        add_notice()
if "flash" in state:
    st.success(state.pop("flash"))
{"Home":home,"Sunday Reset":weekly,"My Kids":child_page,"School Inbox":smart_inbox,"Action Center":action_center,"Family Calendar":calendar_view,
 "Expenses":expenses,"Settings":settings}[state.page]()
