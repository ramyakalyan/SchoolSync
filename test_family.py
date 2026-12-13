"""Family-facing flows. All writes are directed to temporary databases."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from streamlit.testing.v1 import AppTest

import storage
from family import backpack, read_upload, weekly_text, impact, exceptions
from planner import Plan, Item

REF=date(2026,12,13)
CSV=storage.Store(storage.DEMO).csv.read_bytes()


class FamilyTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,storage,"DB",storage.DB)
        storage.DB=Path(tmp.name)/"app.sqlite3"
        self.demo=storage.Store(storage.DEMO)
        self.plan=Plan(self.demo.load()[1])

    def start(self):
        self.app=AppTest.from_file(str(storage.ROOT/"app.py"),default_timeout=45).run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.session_state.page,"Sunday Reset")

    def click(self,label):
        next(b for b in self.app.button if b.label==label).click().run()
        self.assertFalse(self.app.exception)

    def test_shared_backpack(self):
        tasks=list(self.plan.tasks.values())
        bag=backpack(tasks,{},REF)
        books=[x for x in bag if x.kind=="Library"]
        self.assertEqual(len(books),1)
        self.assertEqual(len(books[0].ids),2)
        self.assertEqual({x.child for x in bag},{"AB","PB","Both"})
        self.assertNotIn(books[0],backpack(tasks,{"dismiss:"+books[0].key:"1"},REF))
        self.assertNotIn(books[0],backpack(tasks,{},date(2026,12,14)))
        self.start()
        self.app.checkbox(key="pack"+books[0].key).check().run()
        self.click("Action Center")
        self.app.selectbox(key="task_filter").select("Completed").run()
        self.assertTrue(self.app.checkbox(key="center"+books[0].key).value)
        self.click("My Kids")
        self.click("AB + shared")
        self.assertEqual(self.app.session_state.kid,"AB")
        self.assertFalse(any("page 7" in b.label for b in self.app.checkbox))
        self.click("Together")
        self.assertEqual(self.app.session_state.kid,"Both")
        self.click("Family Calendar")
        self.assertTrue(any(b.label=="Mark resolved →" for b in self.app.button))

    def test_weekly_count(self):
        self.start()
        label=next(b.label for b in self.app.button if b.label.endswith(" open this week"))
        self.click(label)
        self.assertEqual(self.app.selectbox(key="task_filter").value,"This week")
        self.assertEqual(int(label.split()[0]),sum(c.key.startswith("center") for c in self.app.checkbox))

    def test_summary(self):
        self.start()
        self.click("Share weekly summary")
        text=self.app.code[0].value
        self.assertIn("Confirmed conflict",text)
        self.assertIn("Cancelled",text)
        self.assertIn("Rescheduled",text)
        self.assertEqual(text.count("Return both library books"),1)
        self.assertIn("$64.00",text)
        self.assertNotIn("DEMO-",text)
        self.assertTrue(self.app.get("download_button"))
        self.assertIn("No scheduled activities",weekly_text(REF,"Both",[],[],[],{},{"class:"+str(i):"" for i in range(7)},{}))

    def test_invalid_csv(self):
        lines=CSV.splitlines()
        for raw in [b"",b"bad header",b"\xff",lines[0],
                    b"\n".join([lines[0],lines[1],lines[1]]),
                    CSV.replace(b"2026-12-07",b"2026-12-32"),CSV.replace(b",Both,",b",unknown,")]:
            with self.assertRaises(ValueError):
                read_upload(raw)
        self.start()
        self.click("School Inbox")
        self.click("Upload CSV")
        self.app.file_uploader[0].upload("invalid.csv",b"bad header","text/csv").run()
        self.assertTrue(self.app.error)
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.session_state.dataset,storage.DEMO)

    def test_uploaded_inbox(self):
        raw=CSV.replace(b"DEMO-",b"FAMILY-")
        self.start()
        self.click("School Inbox")
        self.click("Upload CSV")
        self.app.file_uploader[0].upload("test.csv",raw,"text/csv").run()
        self.assertFalse(self.app.exception)
        self.click("Open this inbox")
        self.assertEqual(self.app.session_state.dataset,storage.UPLOADED)
        self.assertEqual(self.app.session_state.page,"Sunday Reset")
        self.app.checkbox[0].check().run()
        code=self.app.session_state.workspace
        self.assertTrue(storage.Store(storage.UPLOADED,raw,workspace=code).load()[0])
        self.assertFalse(self.demo.load()[0])
        self.assertFalse(storage.Store(storage.UPLOADED,CSV,workspace=code).load()[0])
        self.click("Settings")
        self.app.selectbox(key="dataset_picker").select(storage.DEMO).run()
        self.assertEqual(self.app.session_state.dataset,storage.DEMO)
        self.app.selectbox(key="dataset_picker").select(storage.UPLOADED).run()
        self.assertEqual(self.app.session_state.dataset,storage.UPLOADED)


    def test_metrics_and_alerts(self):
        df=self.demo.load()[1]
        count,ids,actions,bills=impact(self.plan,df,"Both",list(self.plan.tasks.values()),list(self.plan.costs.values()),{},REF)
        self.assertEqual((count,len(ids),sum(x.amount for x in bills)),(35,2,87.5))
        self.assertEqual(set(df[df.Communication_ID.isin(ids)].Subject),{"Library reminder","December math tuition"})
        checks=list(exceptions(actions,bills,{},REF))
        self.assertEqual([x.amount for label,x in checks if label=="Overdue payment"],[64])
        self.assertEqual({x.child for label,x in checks if label=="Permission slip"},{"AB","PB"})
        self.start()
        for metric in ("Duplicate reminders consolidated","Messages analyzed","Actionable tasks identified","Outstanding payments"):
            self.click(next(b.label for b in self.app.button if metric in b.label))
            if metric=="Messages analyzed":
                self.assertEqual(len(self.app.expander),count)
            self.click("Sunday Reset")
        self.click("PB")
        self.assertTrue(any(f"**{len(df[df.Child_Name!='AB'])}**" in b.label and "Messages analyzed" in b.label for b in self.app.button))

    def test_no_false_alerts(self):
        tasks=[Item(k,k,"AB",REF,"Forms") for k in ("assigned","urgent","done","later","dismissed")]
        tasks.extend([Item("nodate","Return form","AB",None,"Forms"),
                      Item("optional","Party","Both",REF,"Optional")])
        prefs={"owner:assigned":"dad","done":"1","wake:later":"2026-12-14","dismiss:dismissed":"1"}
        bills=[Item("paid","Fee","PB",date(2026,12,12),"Expense",amount=15)]
        prefs["paid"]="1"
        _,_,actions,unpaid=impact(self.plan,self.demo.load()[1],"Both",tasks,bills,prefs,REF)
        self.assertEqual([(k,x.key) for k,x in exceptions(actions,unpaid,prefs,REF)],
                         [("Unassigned · due today","urgent"),("Missing deadline","nodate")])

    def test_workspace_isolation_and_reset(self):
        self.start()
        code=self.app.session_state.workspace
        self.app.checkbox[0].check().run()
        demo=storage.Store(storage.DEMO,workspace=code)
        demo.insert(REF,"Email","Family","Private note","Bring boots tomorrow.","AB")
        self.start()
        other=self.app.session_state.workspace
        self.assertNotEqual(code,other)
        self.assertFalse(self.app.checkbox[0].value)
        self.click("School Inbox")
        self.assertEqual(len(self.app.expander),35)
        for dataset in (storage.UPLOADED,storage.EXTENDED):
            one,two=[storage.Store(dataset,CSV,workspace=k) for k in (code,other)]
            one.save("owner:test","mom")
            one.insert(REF,"Email","Family","Private","Send boots.","Both")
            two.save("owner:test","dad")
            self.assertEqual(one.load()[0]["owner:test"],"mom")
            self.assertEqual(len(one.load()[1]),len(two.load()[1])+1)
        self.click("Settings")
        next(t for t in self.app.text_input if t.label=="Private code").input(code)
        self.click("Restore workspace")
        self.assertTrue(self.app.checkbox[0].value)
        self.click("Settings")
        self.click("Reset demo")
        self.click("Start fresh demo")
        self.assertFalse(self.app.checkbox[0].value)
        self.assertEqual(len(storage.Store(storage.DEMO,workspace=code).load()[1]),35)
        self.assertEqual(len(demo.load()[1]),36)
        self.assertEqual(storage.Store(storage.UPLOADED,CSV,workspace=code).load()[0]["owner:test"],"mom")


if __name__=="__main__":
    unittest.main(verbosity=2)
