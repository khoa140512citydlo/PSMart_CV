import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.psmart.bootstrap import configure
from src.psmart.v31 import evidence as ev, gate
from src.psmart.v31.development import check_order


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(dir=configure()/'.cache/tmp')
        self.addCleanup(self.tmp.cleanup)
        self.reg = Path(self.tmp.name)
        self.ids = [str(i) for i in range(112)]
        self.doc = dict(arm='E0', models={name:dict(label=ev.key('E0',name), checkpoint_sha256='ab',
                        threshold=.3) for name in ev.NAMES}, default_model='yolo11n',
                        lock_sha256=ev.LOCK, test_ids=self.ids)
        self.seal = self.reg/'pretest_seal.json'

    def test_missing_and_partial(self):
        with self.assertRaises(FileNotFoundError):
            gate.reserve(self.reg,'ssdlite',self.doc,self.ids)
        self.doc['models'].pop('yolo26n')
        ev.atomic(self.seal,self.doc)
        with self.assertRaises(ValueError):
            gate.reserve(self.reg,'ssdlite',self.doc,self.ids)

    def test_no_second_attempt_even_after_interrupt(self):
        ev.atomic(self.seal,self.doc)
        gate.reserve(self.reg,'ssdlite',self.doc,self.ids)
        gate.verify_attempt(self.reg,'ssdlite',self.doc)
        with self.assertRaises(FileExistsError):
            gate.reserve(self.reg,'ssdlite',self.doc,self.ids)
        with self.assertRaises(ValueError):
            gate.reserve(self.reg,'yolo11n',self.doc,self.ids[::-1])
        self.seal.write_bytes(b'{}')
        with self.assertRaises(ValueError):
            gate.verify_attempt(self.reg,'ssdlite',self.doc)

    def test_failed_atomic_write_not_published(self):
        with self.assertRaises(ValueError):
            ev.atomic(self.seal, {'bad':float('nan')})
        self.assertFalse(self.seal.exists())
        ev.atomic(self.seal, self.doc)
        with self.assertRaises(FileExistsError):
            ev.atomic(self.seal,{})
        self.assertEqual(ev.read(self.seal),self.doc)

    def test_digest_mismatch(self):
        ev.atomic(self.seal, self.doc)
        table = ev.hashes(self.reg,[self.seal])
        ev.verify(self.reg, table)
        self.seal.write_bytes(b'bad')
        with self.assertRaises(ValueError):
            ev.verify(self.reg, table)

    def test_validation_id_mismatch(self):
        rows = [dict(image_id=s) for s in 'ABC']
        check_order(rows,rows)
        for sequence in [rows[:2],rows[::-1],rows[1:]+rows[1:2]]:
            with self.assertRaises(ValueError):
                check_order(rows,sequence)
