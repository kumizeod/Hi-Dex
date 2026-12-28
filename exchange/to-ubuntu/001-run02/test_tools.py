"""Synthetic CPU tests. Does not load Isaac, Qwen, or any real observations."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

import frame_head as head
import semantic
import paired


def samples():
    rng = np.random.default_rng(2027)
    pose = np.tile(np.eye(4), (12, 41, 1, 1))
    pose[:, :, :3, :3] = Rotation.from_rotvec(rng.normal(0, .14, (12 * 41, 3))).as_matrix().reshape(12, 41, 3, 3)
    pose[:, :, :3, 3] = rng.normal(.3, .03, (12, 41, 3))
    fix = np.tile(np.eye(4), (6, 1, 1))
    fix[:, :3, :3] = Rotation.from_euler("z", np.arange(6) * .4).as_matrix()
    fix[:, :3, 3] = rng.normal(.25, .05, (6, 3))
    return dict(episode=np.repeat(np.arange(6), 2), group=np.repeat(np.arange(6), 2),
                split=np.array(["train"] * 8 + ["dev"] * 4), tick=np.tile([0, 10], 6),
                pose=pose, fixture=np.repeat(fix, 2, axis=0), valid=np.array([1] * 10 + [0] * 2),
                source="rgbd", state=rng.normal(size=(12, 6)), local=rng.normal(size=(12, 8)))


class Tests(unittest.TestCase):
    def test_rollouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.csv"
            lines = ["pair_id,regime,method,reset_id,noise_id,ticks,last_tick,valid,max_mm,collision,clean,first_link"]
            for name, col in (("L",1),("G",1),("F",0),("Ref",0)):
                lines.append(f"x,y,{name},scene1,n1,0 10 12,13,1,120.0,{col},{1-col},")
            path.write_text(chr(10).join(lines), encoding="utf-8")
            self.assertEqual(paired.run(path)["ALL"]["F_vs_G"]["wins"], ["x"])
            for k,v in (("F,scene1","F,wrong"),("F,scene1,n1,0 10","F,scene1,n1,0 9"),
                        ("120.0","119.99999")):
                path.write_text(chr(10).join(lines).replace(k,v), encoding="utf-8")
                with self.assertRaises(ValueError):
                    paired.run(path)

    def test_geometry(self):
        f = head.make_fixture([1, 2, 3], [0, 0, 0], [0, 1, .01], .02)
        np.testing.assert_allclose(f[:3, 0], [0, 1, 0])
        np.testing.assert_allclose(f[:3, 1], [-1, 0, 0])
        with self.assertRaises(ValueError):
            head.make_fixture([1, 2, 3], [0, 0, 0], [0, 0, .1], .02)
        d = samples()
        p, f = d["pose"], d["fixture"]
        y = head.labels(p, f)
        np.testing.assert_allclose(head.to_palm(y, p[:, 0], f), head.labels(p), atol=1e-10)
        # Compute one target by independent matrix inversion and multiplication.
        ref = np.linalg.inv(f[1]) @ p[1, 20]
        np.testing.assert_allclose(y[1, 1, :3], ref[:3, 3] * 1000)

    def test_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "data.npz"
            np.savez(file, **samples())
            d = head.load(file)
            w = head.fit(d)
            report = head.evaluate(d, w)
            json.dumps(report, allow_nan=False)
            self.assertEqual(report["coverage"]["dev"]["valid"], 1)
            args = (d["state"][-1], d["local"][-1], d["pose"][-1, 0])
            np.testing.assert_array_equal(head.predict(w, "F", *args), head.predict(w, "L", *args))
            d["pose"][8:, 1:, :3, 3] += .1
            w2 = head.fit(d)
            for k in w:
                np.testing.assert_array_equal(w[k], w2[k])

    def test_contamination(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "data.npz"
            for case in ("group", "source", "fixture", "valid"):
                d = samples()
                if case == "group":
                    d["group"][-2:] = 0
                elif case == "source":
                    d["source"] = "oracle"
                elif case == "fixture":
                    d["fixture"][1, 1, 3] += .01
                else:
                    d["valid"][0] = 0
                np.savez(file, **d)
                with self.assertRaises(ValueError):
                    head.load(file)

    def test_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "input.csv"
            lines = ["layout,scene,image,marks,handle,boat,pan,door_visible,weigh_visible"]
            for name in ("open", "closed", "placed"):
                (file.parent / name).write_bytes(name.encode())
                lines.append(f"e1,{name},{name},A B C,A,B,C,1,1")
            file.write_text(chr(10).join(lines), encoding="utf-8")
            req = semantic.build(file)
            self.assertEqual(len(req), 6)
            answers = [dict(id=r["id"], raw=dict(zip(("skill", "target", "destination"), r["gold"])),
                            ms=123.) for r in req]
            ok = semantic.score(req, answers)
            self.assertEqual(ok["exact"], 6)
            self.assertEqual(ok["open_both_exact"], 1)
            i = next(i for i, r in enumerate(req) if r["scene"] == "open" and r["task"] == "weigh")
            answers[i]["raw"]["target"] = "A"
            bad = semantic.score(req, answers)
            self.assertEqual(bad["open_both_exact"], 0)
            self.assertEqual(bad["visible_skill"], 6)
            answers[i]["raw"] = "not valid JSON"
            self.assertEqual(semantic.score(req, answers)["visible_skill"], 5)
            with self.assertRaises(ValueError):
                semantic.score(req, answers[:-1])


if __name__ == "__main__":
    unittest.main()
