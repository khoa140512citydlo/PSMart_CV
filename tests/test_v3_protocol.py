"""Guard the preregistered V3 decision order and reject changed pretest artifacts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.psmart import v3_protocol as vp
from src.psmart.build_public_v0 import write_json


class ProtocolTests(unittest.TestCase):
    @staticmethod
    def metrics(ap=0.25, narrow=0.2, fp=4):
        return dict(map50_95=ap, g1_narrow=dict(recall=narrow), g1_false_alerts=fp)

    def test_model_selection_order(self):
        values={name:self.metrics() for name in vp.MODELS}
        self.assertEqual(vp.choose_web(values),"ssdlite")
        values["yolo26n"]=self.metrics(fp=1)
        self.assertEqual(vp.choose_web(values),"yolo26n")
        values["yolo11s"]=self.metrics(narrow=0.5)
        self.assertEqual(vp.choose_web(values),"yolo11s")
        values["yolo11n"]=self.metrics(ap=0.26,narrow=0.1)
        self.assertEqual(vp.choose_web(values),"yolo11n")
        del values["ssdlite"]
        with self.assertRaises(ValueError):
            vp.choose_web(values)

    def test_cannot_overwrite_evidence(self):
        with TemporaryDirectory(dir=Path.cwd()/".cache/tmp") as temp:
            root=Path(temp)
            p=root/"measured.json"
            vp.create_or_check(p,{"threshold":0.1})
            hashes=vp.file_hashes(root,[p])
            vp.create_or_check(p,{"threshold":0.1})
            vp.verify_files(root,hashes)
            with self.assertRaises(ValueError):
                vp.create_or_check(p,{"threshold":0.2})
            p.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                vp.verify_files(root,hashes)

    def test_unsealed_or_incomplete_set_refused(self):
        with TemporaryDirectory(dir=Path.cwd()/".cache/tmp") as temp:
            root=Path(temp)
            run=root/"outputs/train/model"
            plan=root/vp.PLAN
            plan.mkdir(parents=True)
            with self.assertRaises(FileNotFoundError):
                vp.require_seal(root,run)
            for models in ({},dict(ssdlite={},yolo11n={},yolo26n={})):
                write_json(plan/"pretest_seal.json",dict(models=models,hashes={},dataset=vp.VERSION,seeds=[42]))
                with self.assertRaises(ValueError):
                    vp.require_seal(root,run)

    def test_single_attempt_per_model_including_interrupted_direct_cli(self):
        with TemporaryDirectory(dir=Path.cwd()/".cache/tmp") as temp:
            root=Path(temp)
            (root/vp.PLAN).mkdir(parents=True)
            run=root/"outputs/train/model"
            run.mkdir(parents=True)
            vp.reserve_test(root,run,"yolo11n","seal")
            with self.assertRaises(FileExistsError):
                vp.reserve_test(root,run,"yolo11n","seal")
            (run/"test_attempt_incomplete").mkdir()
            with self.assertRaisesRegex(ValueError,"interrupted"):
                vp.reserve_test(root,run,"yolo26n","seal")
            other=run.parent/"other"
            other.mkdir()
            write_json(root/vp.PLAN/"scored_ssdlite.json",{})
            with self.assertRaisesRegex(ValueError,"interrupted"):
                vp.reserve_test(root,other,"ssdlite","seal")

    def test_timing_rejects_different_model_order_or_median(self):
        with TemporaryDirectory(dir=Path.cwd()/".cache/tmp") as temp:
            r=Path(temp)
            ids=[str(i) for i in range(40)]
            record=dict(threshold=.2,checkpoint_sha256="v3")
            doc=dict(lock_sha256="abc",models=dict(ssdlite=record))
            model={**record,"model_ms":dict(median=4,p90=4),"end_to_end_ms":dict(median=6,p90=6)}
            report=dict(dataset="data/processed/"+vp.VERSION,lock_sha256="abc",image_ids=ids,
                        split="val",batch=1,precision="fp32",sampling_seed=42,class_names=list(vp.NAMES),
                        warmup="First five images repeated twice per model",models=dict(ssdlite=model))
            write_json(r/"results.json",report)
            write_json(r/"ssdlite.json",[dict(image_id=i,model_ms=4,end_to_end_ms=6) for i in ids])
            vp.verify_timings("ssdlite",r,doc,ids)
            with self.assertRaises(ValueError):
                vp.verify_timings("ssdlite",r,doc,ids[::-1])
            for change in (dict(checkpoint_sha256="v2"),dict(threshold=.25),dict(model_ms=dict(median=2,p90=4))):
                report["models"]["ssdlite"]={**model,**change}
                write_json(r/"results.json",report)
                with self.assertRaises(ValueError):
                    vp.verify_timings("ssdlite",r,doc,ids)

    def test_mismatched_model_policy_not_reusable(self):
        with TemporaryDirectory(dir=Path.cwd()/".cache/tmp") as temp:
            r=Path(temp)
            write_json(r/"configuration.json",dict(policy="A",purpose="trial",input_sizes={"yolo11n":640},epochs_requested=5,patience=0))
            write_json(r/"validation_results.json",{})
            with self.assertRaisesRegex(ValueError,"Mismatched training configuration"):
                vp.validate_run(r,r,"yolo11n",dict(common={},trial_epochs=5),"trial","B",640)
