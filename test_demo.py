"""Regression checks for the isolated Family Demo and historical task policies."""
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from streamlit.testing.v1 import AppTest
import storage
from planner import Plan, conflict_type
from reset import BILLS, expense, state_of, owner, proposals
from generate_demo_data import rows

REF=date(2026,12,13)


class DemoTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,storage,"DB",storage.DB)
        storage.DB=Path(tmp.name)/"test.sqlite3"
        self.demo=storage.Store(storage.DEMO)
        self.ext=storage.Store(storage.EXTENDED)
        _,self.df=self.demo.load()
        self.plan=Plan(self.df)

    def test_csv_and_actions(self):
        self.assertEqual(len(self.df),35)
        self.assertEqual(self.df.columns.tolist(),rows()[0])
        self.assertTrue(self.df.Communication_ID.is_unique)
        self.assertTrue(self.df.Date_Received.between(date(2026,12,7),REF).all())
        self.assertTrue(self.df.Date_Received.is_monotonic_increasing)
        tasks=list(self.plan.tasks.values())
        self.assertEqual({x.child for x in tasks if x.kind=="Homework"},{"AB","PB"})
        self.assertEqual({x.child for x in tasks if "15 minutes" in x.title},{"AB","PB"})
        self.assertEqual({x.child for x in tasks if "permission slip" in x.title},{"AB","PB"})
        self.assertTrue(any("white shirts" in x.title for x in tasks))
        self.assertTrue(any("20 paper napkins" in x.title and x.child=="AB" for x in tasks))
        self.assertTrue(any("20 small paper plates" in x.title and x.child=="PB" for x in tasks))
        supplies=[x for x in tasks if "water bottles" in x.title or "snack bags" in x.title]
        self.assertEqual(len(supplies),2)
        self.assertEqual(supplies[0].ids,supplies[1].ids)
        self.assertEqual(sum("goggles" in x.title for x in tasks),1)
        self.assertTrue(all(x.day and x.day<=date(2026,12,19) for x in tasks))
        for r in self.df.itertuples():
            if "Just sharing" in r.Message:
                self.assertNotIn(r.Communication_ID,self.plan.actions)

    def test_revisions_and_duplicates(self):
        books=[x for x in self.plan.tasks.values() if x.kind=="Library"]
        self.assertEqual(len(books),1)
        self.assertEqual(len(books[0].ids),2)
        self.assertEqual(state_of(books[0],{},date(2026,12,15)),"Overdue")
        before=Plan(self.df[self.df.Date_Received<date(2026,12,12)])
        for p,day in [(before,15),(self.plan,17)]:
            forms=[x for x in p.tasks.values() if "science fair registration" in x.title.lower()]
            self.assertEqual(len(forms),1)
            self.assertEqual((forms[0].day.day,forms[0].start),(day,960))
        self.assertEqual(len(forms[0].ids),2)
        self.assertEqual(state_of(forms[0],{},date(2026,12,16)),"Upcoming")

    def test_payments(self):
        costs=list(self.plan.costs.values())
        self.assertEqual(len(costs),4)
        self.assertEqual(sorted(x.amount for x in costs),[5,9.5,14,64])
        self.assertEqual(sum(x.amount for x in costs if expense(x,{},REF) in BILLS[:2]),87.5)
        self.assertEqual([(x.amount,len(x.ids)) for x in costs if expense(x,{},REF)==BILLS[0]],[(64,2)])
        bill=next(x for x in costs if x.amount==64)
        self.demo.save(bill.key,1)
        self.assertEqual(expense(bill,storage.Store(storage.DEMO).load()[0],REF),"Paid")
        self.assertEqual(expense(bill,self.ext.load()[0],REF),"Overdue unpaid")

    def test_schedule(self):
        self.assertTrue(any(x.title=="Music" and x.status=="Cancelled" and x.day.day==17 for x in self.plan.events.values()))
        self.assertFalse(Plan(self.df[self.df.Date_Received<REF]).conflicts)
        self.assertEqual(len(self.plan.conflicts),1)
        a,b=next(iter(self.plan.conflicts.values()))
        self.assertEqual({a.title,b.title},{"Swimming","Birthday party"})
        self.assertEqual(conflict_type(a,b),"Confirmed conflict")
        self.assertEqual(sorted((a.start,b.start)),[600,630])
        self.assertTrue(any(x.title=="Swimming" and x.status=="Rescheduled" and len(x.ids)==2 for x in (a,b)))
        self.assertTrue(any(x.kind=="Pickup" and x.start==740 for x in self.plan.tasks.values()))

    def test_extended_history(self):
        _,df=self.ext.load()
        self.assertEqual(len(df),75)
        plan=Plan(df[df.Date_Received<=REF])
        past=[x for x in plan.tasks.values() if x.day and x.day<REF]
        summary=Counter(state_of(x,{},REF) for x in past)
        self.assertEqual(summary,{"Archived":18,"Needs confirmation":6},
                         [(x.title,state_of(x,{},REF)) for x in past])
        archived=next(x for x in past if state_of(x,{},REF)=="Archived")
        self.ext.save("restore:"+archived.key,1)
        self.assertEqual(state_of(archived,self.ext.load()[0],REF),"Overdue")
        self.assertEqual(state_of(archived,{archived.key:"1"},REF),"Completed")
        self.assertEqual(state_of(archived,{"dismiss:"+archived.key:"1"},REF),"Dismissed")
        early=date(2026,12,8)
        pending=Plan(df[df.Date_Received<=early])
        self.assertTrue(any("trip slip" in x.title and state_of(x,{},early)=="Overdue" for x in pending.tasks.values()))

    def test_storage_and_balance(self):
        tasks=list(self.plan.tasks.values())
        first=tasks[0]
        self.demo.save_many({"owner:"+first.key:"mom",first.key:1,"mom":"Pat","date":"2026-12-12"})
        self.demo.insert(REF,"Email","Parent","A note","Bring fruit tomorrow","Both")
        self.assertEqual(self.ext.load()[0],{})
        self.assertEqual(len(self.ext.load()[1]),75)
        p,df=storage.Store(storage.DEMO).load()
        self.assertEqual(len(df),36)
        self.assertEqual(owner(first,p),"mom")
        self.assertNotIn(first.key,proposals(tasks,p,self.plan.conflicts))
        self.assertEqual(state_of(first,p,REF),"Completed")

    def test_switch_and_restore(self):
        self.addCleanup(setattr,storage,"OWNER_KEY",storage.OWNER_KEY)
        storage.OWNER_KEY=storage.new_workspace()
        app=AppTest.from_file(str(storage.ROOT/"app.py"),default_timeout=45)
        app.session_state["workspace"]=storage.OWNER_KEY
        app.run()
        def click(label):
            next(b for b in app.button if b.label==label).click().run()
            self.assertFalse(app.exception)
        self.assertEqual(app.session_state.dataset,storage.DEMO)
        click("Sunday Reset")
        self.assertTrue(any("A few things to confirm" in e.label for e in app.expander))
        click("Still needed")
        self.assertTrue(any(k.startswith("restore:") for k in self.demo.load()[0]))
        saved=self.demo.load()[0]
        click("Settings")
        app.selectbox(key="dataset_picker").select(storage.EXTENDED).run()
        self.assertEqual(app.session_state.dataset,storage.EXTENDED)
        self.assertFalse(self.ext.load()[0])
        click("Action Center")
        app.selectbox(key="task_filter").select("Archived").run()
        click("Restore archived task")
        self.assertTrue(any(k.startswith("restore:") for k in self.ext.load()[0]))
        click("Settings")
        app.selectbox(key="dataset_picker").select(storage.DEMO).run()
        self.assertEqual(app.session_state.dataset,storage.DEMO)
        self.assertEqual(self.demo.load()[0],saved)
        click("Home")
        self.assertTrue(app.checkbox)


if __name__=="__main__":
    unittest.main(verbosity=2)
