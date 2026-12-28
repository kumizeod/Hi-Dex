"""Synthetic tests only. No simulator, GPU or network."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import qwen_probe as qp
from residual_check import audit


def sample():
    plan,rows=[],[]
    for b in range(4):
        for reg in ("normal","shift","yaw","shift_yaw"):
            p=dict(pair_id=f"{b}_{reg}",block=str(b),regime=reg)
            plan.append(p)
            for up in ("U0","U1"):
                for a in ("off","R1"):
                    ok=b==0 or (up=="U1" and a=="R1" and b==1)
                    rows.append(dict(p,upstream=up,residual=a,track="matched",camera_id="under-v1",
                        base_id="b",planner_id="p"+up,residual_id=a,reset_id=p["pair_id"],
                        noise_id="n",env_id="e",max_mm="120" if ok else "119.9999",
                        collision="0",clean=str(int(ok)),first_grip="30",first_bad="none"))
    return plan,rows


class Tests(unittest.TestCase):
    def test_effect(self):
        a=audit(*sample())["groups"]["all"]
        self.assertEqual(a["net_U1_minus_U0_pp"],25)
        self.assertEqual(len(a["U1"]["wins"]),4)

    def test_contamination(self):
        for key,v in [("camera_id","old"),("base_id","z"),("noise_id","z"),("clean","0"),
                      ("first_bad","3"),("planner_id","z"),("track","other")]:
            p,r=sample()
            r[0][key]=v
            with self.assertRaises(ValueError):
                audit(p,r)
        p,r=sample()
        with self.assertRaises(ValueError):
            audit(p,r[:-1])

    def test_request(self):
        args=SimpleNamespace(port=30011,thinking=False,model="test",limit=128)
        with tempfile.TemporaryDirectory() as d, patch.object(qp.http.client,"HTTPConnection") as http:
            root=Path(d).resolve()
            (root/"001.png").write_bytes(b"test")
            response=http.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps({"choices":[{"message":{"content":"open"},"finish_reason":"stop"}]}).encode()
            for img,count in [(None,1),("001.png",2)]:
                r=qp.ask(dict(id="secret_id",prompt="classify",image=img,expected="open"),root,args)
                self.assertTrue(r["correct"])
                sent=json.loads(http.return_value.request.call_args.args[2])
                self.assertEqual(len(sent["messages"][0]["content"]),count)
                for v in ("expected","secret_id","001.png"):
                    self.assertNotIn(v,json.dumps(sent))
        self.assertEqual(qp.clean("```json"+chr(10)+"{}"+chr(10)+"```"),"{}")

    def test_conflicting_pairs(self):
        r=[dict(id=str(i),layout="a",scene="open",kind="direct",correct=i==0,
                raw="done",error=None,finish="stop") for i in range(2)]
        self.assertEqual(qp.summary(r)["direct"]["open_both"],0)
        r[1]["correct"]=True
        self.assertEqual(qp.summary(r)["direct"]["open_both"],1)


if __name__=="__main__":
    unittest.main()
