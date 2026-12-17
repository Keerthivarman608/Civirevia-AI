import json
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from civirevia.model import Model
from civirevia.config import MODEL
from civirevia.store import Store, Conflict, IntegrityError
from civirevia.text import urgency
from scripts.evaluate import evaluate, load

M = Model()
Q = dict(text="School gate pakkathula pipe leak aagudhu.", ward="W07",
         asset_id="PIPE-W07-014", landmark="Lotus School Gate A")


class DeskTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(folder.name,M)
        self.folder = folder.name

    def inspect(self, **changes):
        return self.store.insight(self.store.snapshot()[0],dict(report=dict(Q,**changes)))

    def submit(self):
        payload = dict(request=secrets.token_hex(16), report=Q, note="For staff only")
        saved = self.store.write("Officer","submit",payload)
        self.assertEqual(saved,self.store.write("Officer","submit",payload))
        return saved

    def approval(self, uid):
        body=dict(request=secrets.token_hex(16),id=uid,rev=1,answer="STOPPED_THEN_RETURNED",
                  choice="Link",department="Water Supply",note="")
        a=self.store.insight(self.store.snapshot()[0],body)
        self.assertEqual(a["relation"],"POSSIBLE_RECURRENCE")
        return dict(body,fingerprint=a["fingerprint"])

    def test_same_school_different_wards(self):
        a=self.inspect()
        self.assertEqual(a["best"]["case_id"],"W-041")
        self.assertFalse(a["fragile"])
        self.assertFalse(self.inspect(ward="W12")["best"])
        self.assertTrue(self.inspect(ward="",landmark="")["fragile"])
        self.assertEqual(self.inspect(ward="",asset_id="")["clarify"]["cases"],2)

    def test_new_hazard(self):
        a=self.inspect(text="The pipe is leaking. A live wire is exposed.")
        self.assertEqual(a["urgency"],"CRITICAL")
        self.assertIn("live wire",a["summary"])
        self.assertEqual(urgency("No exposed wire today.")[0],"NORMAL")

    def test_different_issue(self):
        self.assertTrue(self.inspect(text="The road is cracked.",asset_id="")["best"]["cross"])
        self.assertFalse(self.inspect(text="The bin is full.",asset_id="")["best"])

    def test_roles(self):
        with self.assertRaises(PermissionError):
            self.store.write("Supervisor","submit",{})
        with self.assertRaises(PermissionError):
            self.store.write("Officer","decide",{})

    def test_stale_decision(self):
        a=self.approval(self.submit()["id"])
        with self.assertRaises(Conflict):
            self.store.write("Supervisor","decide",dict(a,fingerprint="old"))
        self.store.write("Supervisor","decide",a)
        with self.assertRaises(Conflict):
            self.store.write("Supervisor","decide",dict(a,request=secrets.token_hex(16)))

    def test_receipt_and_progress(self):
        result=self.submit()
        uid=result["id"]
        self.store.write("Supervisor","decide",self.approval(uid))
        self.assertEqual(self.store.snapshot()[0][uid]["link"],"W-041")
        for n,status in enumerate(["In progress","Resolved","Reopened"],2):
            self.store.write("Supervisor","progress",dict(request=secrets.token_hex(16), id=uid,
                     status=status,rev=n,message="Work update",note="Private"))
        saved=Store(self.folder,M).track(result["receipt"])
        self.assertEqual(saved["status"],"Reopened")
        for term in ["Private","For staff only",Q["text"]]:
            self.assertNotIn(term,str(saved))
        with self.assertRaises(ValueError):
            self.store.track(result["receipt"]+"0")

    def test_bad_transition(self):
        with self.assertRaises(ValueError):
            self.store.write("Supervisor","progress",dict(request=secrets.token_hex(16),
                id="W-058",rev=1,status="Resolved",message="Done"))

    def test_journal(self):
        with closing(self.store.connect()) as db, db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM journal WHERE seq=1")
            db.execute("INSERT INTO journal VALUES (11,'bad','{}','invalid')")
        with self.assertRaises(IntegrityError):
            self.store.snapshot()

    def test_data_separation(self):
        data=load("petitions.csv")
        groups={r["case_id"] for r in data}
        self.assertEqual((len(data),len(groups)),(360,180))
        for group in groups:
            self.assertEqual(len({r["split"] for r in data if r["case_id"]==group}),1)

    def test_saved_measurements(self):
        metrics=json.loads(MODEL.with_name("metrics.json").read_text(encoding="utf8"))
        self.assertEqual(metrics,evaluate())

    def test_input_checks(self):
        for q in [dict(text=""),dict(text="Call 9876543210"),dict(ward="W00"),dict(asset_id="$$")]:
            with self.assertRaises(ValueError):
                self.inspect(**q)

if __name__ == "__main__":
    unittest.main()
