"""Negative controls for the V3.1 decision; no training or holdout data required."""
from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from src.psmart.v31.evidence import start, atomic, key, NAMES, ARMS
from src.psmart.v31 import study, final


def metric(ap, narrow):
    return dict(metrics=dict(map50_95=ap, g1_narrow=dict(recall=narrow), g1_false_alerts=180),
                g1_budget=dict(g1_narrow=dict(recall=narrow)))


class SelectorTests(TestCase):
    def test_narrow_drop_and_raw_ap_tie(self):
        old = metric(.15, .6)
        self.assertFalse(study.qualifies(metric(.16,.59), old))
        self.assertTrue(study.qualifies(metric(.16,.6), old))
        self.assertFalse(study.qualifies(metric(.15,.7), old))

    def test_adoption_requires_consistent_pair_improvements(self):
        self.assertFalse(study.adopt([-.01,-.01,.06],[0,0,0]))
        self.assertFalse(study.adopt([.01,.01,-.06],[0,0,0]))
        self.assertFalse(study.adopt([.01,.01,.06],[-.03,0,.01]))
        self.assertFalse(study.adopt([.01,.01],[0,0]))
        self.assertTrue(study.adopt([.01,.01,-.01],[0,-.01,.01]))

    def test_inconsistent_inputs(self):
        a=dict(training=dict(policy_history=[{'epoch':1}],input_history=[{'input_sha256':'a'}]))
        b=dict(training=dict(policy_history=[{'epoch':1}],input_history=[{'input_sha256':'b'}]))
        with self.assertRaises(ValueError):
            study.same_input(a,b)

    def test_reject_unearned_candidate(self):
        root=start()
        reg=Path(self.enterContext(TemporaryDirectory(dir=root/'.cache/tmp')))
        records={key(arm):metric(.14,.4) for arm in ARMS}
        records[key('E0')]=metric(.16,.5)
        records[key('E5')]=metric(.17,.5)
        atomic(reg/'combination.json',dict(components=['E5'],run=False))
        atomic(reg/'screen.json',dict(qualified=['E5'],candidate='E1'))
        with self.assertRaisesRegex(ValueError,'screening'):
            final.verify_choice(reg,records)

    def test_seal_missing_registered_run(self):
        from src.psmart.v31.gate import validate_seal
        ids=list(range(112))
        doc=dict(arm='E2a',models={},default_model=NAMES[0],lock_sha256=final.LOCK,test_ids=ids)
        for name in NAMES:
            doc['models'][name]=dict(label=key('E2a',name,42),checkpoint_sha256='test',threshold=.6)
        validate_seal(doc,ids)
        doc['models']['yolo11n']['label']=key('E2a','yolo11n',43)
        with self.assertRaises(ValueError):
            validate_seal(doc,ids)
