"""Run these smoke tests with the project Python. No family data is changed."""
from datetime import date
import tempfile
from pathlib import Path
from streamlit.testing.v1 import AppTest

import storage
from planner import Plan, when, fmt, clock, time_range


def extended_app():
    test=AppTest.from_file(str(storage.ROOT/"app.py"),default_timeout=35)
    test.session_state["dataset"]=storage.EXTENDED
    test.session_state["workspace"]=storage.OWNER_KEY
    return test


def check():
    _,df=storage.load()
    ref=date(2026,12,13)
    assert fmt(clock("5 pm"))=="5:00 PM"
    assert fmt(clock("noon"))=="12:00 PM"
    assert fmt(clock("9:30 am"))=="9:30 AM"
    assert time_range("5 to 5:45 pm")==[1020,1065]
    assert when("tomorrow",ref)==date(2026,12,14)
    assert when("next Friday",ref)==date(2026,12,18)
    p=Plan(df[df.Date_Received<=ref])
    assert len(p.costs)==5, p.costs
    assert sum(x.amount or 0 for x in p.costs.values() if x.status!="Estimate")==123
    assert any(x.day==date(2026,12,7) and x.amount==16 and len(x.ids)==4 for x in p.costs.values())
    assert any(x.status=="Cancelled" for x in p.events.values())
    assert any(a.day==date(2026,12,8) for a,b in p.conflicts.values())
    assert any(a.day==date(2026,12,16) for a,b in p.conflicts.values()),p.events
    assert next(x.day for x in p.tasks.values() if x.kind=="Art").day==15
    full=Plan(df)
    assert next(x.day for x in full.tasks.values() if x.kind=="Art").day==17
    assert any(a.day.day==16 and a.start==b.start==1020 for a,b in full.conflicts.values())
    assert not Plan(df.iloc[:0]).tasks
    sample=df.iloc[:1].copy()
    sample["Subject"]="Garden day"
    sample["Message"]="Please bring seeds tomorrow and pay $7.50 per child by Friday."
    sample["Date_Received"]=ref
    demo=Plan(sample)
    assert next(iter(demo.tasks.values())).day.day==14
    assert next(iter(demo.costs.values())).amount==15
    assert next(iter(demo.costs.values())).day.day==18
    print("Planning, date, revision, cost and conflict checks passed.")
    app=extended_app()

    def run():
        app.run()
        assert not app.exception,[e.message for e in app.exception]

    def click(name):
        next(b for b in app.button if b.label==name).click()
        run()

    run()
    click("Home")
    assert app.checkbox
    key=app.checkbox[0].key
    app.checkbox[0].check()
    run()
    assert storage.load()[0][key[4:]]=="1"
    click("Mark resolved →")
    assert any(k.startswith("conflict:") for k in storage.load()[0])
    click("Action Center")
    app.selectbox[0].select("Completed")
    run()
    app.checkbox[0].uncheck()
    run()
    click("Family Calendar")
    click("Next →")
    click("← Previous")
    click("Expenses")
    app.checkbox[0].check()
    run()
    assert any(k.startswith("Expense:") for k in storage.load()[0])
    click("School Inbox")
    assert len(app.expander)==len(df[df.Date_Received<=ref])
    app.selectbox(key="sender").select("Mr. Theo Finch")
    run()
    assert 0<len(app.expander)<len(df)
    app.selectbox(key="sender").select("All")
    app.date_input(key="received").set_value((date(2026,12,1),date(2026,12,1)))
    run()
    assert len(app.expander)==5
    app.selectbox(key="channel").select("Email")
    run()
    assert len(app.expander)>0
    app.text_input(key="query").input("no_match_zzxxx")
    run()
    assert not app.expander
    click("Settings")
    app.date_input[0].set_value(date(2026,11,1))
    app.checkbox[0].check()
    click("Save settings")
    click("Home")
    assert not app.checkbox
    click("School Inbox")
    assert len(app.expander)==len(df)
    click("AB")
    assert len(app.expander)==len(df[df.Child_Name!="PB"])
    click("Both")
    click("Add notice")
    app.text_input[-1].input("Book fair")
    app.text_area[0].input("Bring books tomorrow and pack lunch tomorrow.")
    click("Save notice")
    assert len(storage.load()[1])==len(df)+1
    click("Home")
    assert len(app.checkbox)==2
    click("Plan my week  →")
    fresh=extended_app().run()
    assert not fresh.exception and len(fresh.checkbox)==2
    print("Navigation, filters, empty state, settings, checkboxes, conflicts, notice form and weekly plan passed.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        storage.DB=Path(tmp)/"test.sqlite"
        storage.OWNER_KEY=storage.new_workspace()
        check()
