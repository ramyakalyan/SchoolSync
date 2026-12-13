"""Policy tests and UI persistence checks without touching the family's database."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from streamlit.testing.v1 import AppTest
import storage
from planner import DAY, Item, Plan, conflict_type
from reset import (BILLS, GROUPS, activities, expense, focus, owner, priority,
                   proposals, state_of, wording)

REF=date(2026,12,13)


def item(key,days=0,kind="Prepare",**kw):
    return Item(key,key,"Both",REF+days*DAY if days is not None else None,kind,**kw)


def extended_app():
    test=AppTest.from_file(str(storage.ROOT/"app.py"),default_timeout=35)
    test.session_state["dataset"]=storage.EXTENDED
    test.session_state["workspace"]=storage.OWNER_KEY
    return test


class ResetTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        original=storage.DB
        self.addCleanup(setattr,storage,"DB",original)
        storage.DB=Path(self.tmp.name)/"demo.sqlite"
        self.addCleanup(setattr,storage,"OWNER_KEY",storage.OWNER_KEY)
        storage.OWNER_KEY=storage.new_workspace()
        _,self.df=storage.load()

    def test_order(self):
        cases=[item("today"),item("tomorrow",1),item("later",4),item("Pajamas",1,"Optional"),item("unknown",None)]
        self.assertEqual([priority(x,REF) for x in cases],list(GROUPS))
        self.assertEqual(wording(cases[3]),"Prepare pajamas for school")
        self.assertEqual(focus(cases[::-1],REF),[cases[0],cases[1],cases[3]])
        self.assertEqual(len(focus([item(str(i)) for i in range(10)],REF)),5)
        self.assertEqual(priority(item("late",-1),REF),GROUPS[0])

    def test_assignment(self):
        a,b,c=[item(k,1,start=900) for k in "abc"]
        storage.save_many({"owner:a":"mom","mom":"Lee"})
        p,_=storage.load()
        self.assertEqual(owner(a,p),"mom")
        self.assertEqual(proposals([a,b,c],p,{"meet":(a,b)}),{"b":"dad","c":"mom"})
        self.assertFalse(proposals([a],p,{}))

    def test_snooze_and_dismiss(self):
        x=item("form",1)
        storage.save("wake:form",REF+2*DAY)
        p,_=storage.load()
        self.assertEqual(state_of(x,p,REF),"Snoozed")
        self.assertEqual(state_of(x,p,REF+2*DAY),"Overdue")
        self.assertEqual(x.day,REF+DAY)
        storage.save_many({"dismiss:form":1,"wake:form":""})
        self.assertEqual(state_of(x,storage.load()[0],REF),"Dismissed")
        storage.save("dismiss:form",0)
        self.assertEqual(state_of(x,storage.load()[0],REF),"Upcoming")

    def test_activities(self):
        events=list(Plan(self.df).events.values())
        week=activities(REF-7*DAY,{},events)
        self.assertEqual([x.status for x in week if x.title=="Music"],["Cancelled"])
        self.assertEqual([x.start for x in week if x.title=="Art"],[1065])
        new=activities(REF,{"class:0":"Chess","class:1":""},events)
        self.assertTrue(any(x.title=="Chess" for x in new))
        self.assertFalse(any(x.title=="Art" for x in new))
        self.assertEqual([x.start for x in new if x.title=="Swimming"],[540])
        sample=self.df.iloc[:1].copy()
        sample["Date_Received"]=REF
        sample["Subject"]="Math"
        sample["Message"]="Math class moved from Monday to Tuesday at 4 pm."
        edits=activities(REF,{},list(Plan(sample).events.values()))
        self.assertEqual([(x.day,x.status,x.start) for x in edits if x.title=="Math"],
                         [(REF+DAY,"Cancelled",None),(REF+2*DAY,"Rescheduled",960)])

    def test_payments(self):
        cases=[item("late",-1,amount=5),item("soon",1,amount=2),item("extra",status="Estimate",amount=3),item("paid",amount=6),item("unknown")]
        self.assertEqual([expense(x,{"paid":"1"},REF) for x in cases],list(BILLS))
        p=Plan(self.df)
        self.assertEqual(sum(x.amount or 0 for x in p.costs.values() if expense(x,{},REF)==BILLS[0]),108)

    def test_conflicts(self):
        p=Plan(self.df[self.df.Date_Received<=REF])
        upcoming=[pair for pair in p.conflicts.values() if pair[0].day>=REF]
        self.assertEqual([conflict_type(*pair) for pair in upcoming],["Potential conflict"])
        q=Plan(self.df)
        self.assertTrue(any(conflict_type(a,b)=="Confirmed conflict" and a.day>=REF for a,b in q.conflicts.values()))
        a=item("violin",start=1020,end=1065)
        self.assertIsNone(conflict_type(a,item("other")))
        self.assertIsNone(conflict_type(a,item("after",start=1065)))
        self.assertIsNone(conflict_type(a,item("skip",start=1020,status="Cancelled")))

    def test_workflows(self):
        app=extended_app().run()
        def click(label):
            next(b for b in app.button if b.label==label).click().run()
            self.assertFalse(app.exception)
        click("Home")
        click("Plan my week  →")
        self.assertEqual(app.session_state.page,"Sunday Reset")
        key=app.checkbox[0].key.removeprefix("pack")
        click("Share the load")
        self.assertFalse(storage.load()[0])
        click("Apply assignments")
        self.assertIn(storage.load()[0]["owner:"+key],("mom","dad"))
        self.assertIn(app.selectbox(key="assign:pack"+key).value,("mom","dad"))
        app.selectbox(key="assign:pack"+key).select("either").run()
        self.assertEqual(storage.load()[0]["owner:"+key],"either")
        again=extended_app().run()
        self.assertEqual(again.selectbox(key="assign:pack"+key).value,"either")
        app.button(key="wake:pack"+key).click().run()
        self.assertEqual(storage.load()[0]["wake:"+key],(REF+DAY).isoformat())
        click("View all tasks ↗")
        app.selectbox(key="task_filter").select("Snoozed").run()
        click("Show now")
        app.selectbox(key="task_filter").select("Upcoming").run()
        app.button(key="dismiss:center"+key).click().run()
        app.selectbox(key="task_filter").select("Dismissed").run()
        click("Restore task")
        self.assertEqual(storage.load()[0]["dismiss:"+key],"0")
        click("Settings")
        app.text_input[0].input("Taylor")
        app.text_input[2].input("Chess")
        click("Save settings")
        p,_=storage.load()
        self.assertEqual((p["mom"],p["class:0"]),("Taylor","Chess"))


if __name__=="__main__":
    unittest.main(verbosity=2)
