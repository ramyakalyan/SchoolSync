"""Add Notice regression tests. All writes go to temporary SQLite files."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import storage
from planner import Plan


class NoticeTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,storage,"DB",storage.DB)
        storage.DB=Path(tmp.name)/"test.sqlite3"
        self.addCleanup(setattr,storage,"OWNER_KEY",storage.OWNER_KEY)
        storage.OWNER_KEY=storage.new_workspace()
        self.demo=storage.Store(storage.DEMO)
        self.ext=storage.Store(storage.EXTENDED)

    def start(self,dataset=storage.DEMO):
        self.app=AppTest.from_file(str(storage.ROOT/"app.py"),default_timeout=45)
        self.app.session_state["dataset"]=dataset
        self.app.session_state["workspace"]=storage.OWNER_KEY
        self.run_app()

    def run_app(self):
        self.app.run()
        self.assertFalse(self.app.exception)

    def click(self,label):
        next(b for b in self.app.button if b.label==label).click()
        self.run_app()

    def enter(self,title,day,body="Bring a notebook tomorrow."):
        self.click("Add notice")
        self.app.text_input[-1].input(title)
        self.app.text_area[-1].input(body)
        self.app.date_input[-1].set_value(day)
        next(x for x in self.app.selectbox if x.label=="Child").select("PB")
        self.click("Save notice")

    def test_filters_restart_and_dataset(self):
        self.demo.save("owner:existing","dad")
        self.start()
        self.click("AB")
        self.click("School Inbox")
        app=self.app
        app.text_input(key="query").input("no match")
        app.selectbox(key="channel").select("WhatsApp")
        app.selectbox(key="sender").select("Larkfern Office")
        app.selectbox(key="inchild").select("AB")
        app.selectbox(key="classification").select("Review")
        app.date_input(key="received").set_value((date(2026,12,8),date(2026,12,9)))
        self.run_app()
        self.assertFalse(app.expander)
        self.enter("New reminder",date(2026,12,10))
        self.assertIn("New reminder",app.expander[0].label)
        self.assertEqual(len(app.expander),36)
        self.assertEqual(app.session_state.kid,"Both")
        self.assertIn("Family Demo",app.success[0].value)
        self.enter("Another reminder",date(2026,12,13))
        self.assertIn("Another reminder",app.expander[0].label)
        prefs,df=self.demo.load()
        self.assertEqual(prefs["owner:existing"],"dad")
        self.assertEqual(len(df),37)
        self.assertTrue(df.Communication_ID.is_unique)
        self.assertEqual(df.Communication_ID.str.startswith("LOCAL-").sum(),2)
        self.assertEqual(len(self.ext.load()[1]),75)
        self.start()
        self.click("School Inbox")
        self.assertEqual(len(self.app.expander),37)
        self.assertTrue(any("New reminder" in e.label for e in self.app.expander))

    def test_future_preview_and_extraction(self):
        self.start(storage.EXTENDED)
        self.enter("Garden meeting",date(2026,12,14),
                   "Meeting tomorrow at 4 pm. Bring a notebook tomorrow. Pay $12 per family tomorrow.")
        self.assertEqual(self.app.session_state.page,"School Inbox")
        self.assertIn("Preview",self.app.expander[0].label)
        self.assertIn("2026-12-14",self.app.success[0].value)
        self.assertEqual(len(self.app.expander),55)
        self.assertEqual(len(self.demo.load()[1]),35)
        _,df=self.ext.load()
        uid=df.loc[df.Subject=="Garden meeting","Communication_ID"].item()
        for d,expected in [(13,False),(14,True)]:
            p=Plan(df[df.Date_Received<=date(2026,12,d)])
            for group in (p.events,p.tasks,p.costs):
                self.assertEqual(any(uid in x.ids for x in group.values()),expected)
        self.assertEqual(next(x.amount for x in p.costs.values() if uid in x.ids),12)
        self.start(storage.EXTENDED)
        self.click("School Inbox")
        self.assertTrue(any("Garden meeting" in x.label for x in self.app.expander))
        self.click("Settings")
        self.app.date_input[0].set_value(date(2026,12,14))
        self.click("Save settings")
        self.click("Action Center")
        self.assertTrue(any("notebook" in x.label for x in self.app.checkbox))

    def test_failed_write(self):
        self.start()
        with patch.object(storage.Store,"insert",side_effect=sqlite3.OperationalError("locked")):
            self.enter("Try again",date(2026,12,13))
        self.assertFalse(self.app.success)
        self.assertIn("Could not save",self.app.error[0].value)
        self.assertEqual(len(self.demo.load()[1]),35)


if __name__=="__main__":
    unittest.main(verbosity=2)
