#!/usr/bin/env python3
# Tests for the Blender lane (v0.4.1): the shipped scene asset
# (blender-lane/forma_blender_assemble.py) and its verb
# (bin/forma-blender). VM-side and headless, same posture as
# test_forma_kernel.py: a fake blender stands in for the real
# one (this VM has no Blender), the shape-true fake forma
# (fake-forma-measures) drives real evals through the real
# bin/forma-run, so GLBs and receipts are the plugin's own.
# The REAL Blender exercise — a real GLB assembled by a real
# Blender on the founder's box — is the box's grade, not this
# suite's; what is proven here is every decision the verb
# makes: GLB resolution, receipt reading, the ASSEMBLED
# parse, and the named failures.
#
# Run: python3 -m unittest discover -s tests -v

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
FIXTURES = os.path.join(HERE, "fixtures")

BOX = "part = box(2, 1, 0.5)\n"


class BlenderCase(unittest.TestCase):
    """Isolated forma state dir + fake blender on the seam."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.blenderdir = os.path.join(root, "blenderbin")
        os.makedirs(os.path.join(self.state_dir, "bin"))
        os.makedirs(self.blenderdir)
        self.fake_blender = os.path.join(self.blenderdir, "blender")
        shutil.copy(os.path.join(FIXTURES, "fake-blender"),
                    self.fake_blender)
        os.chmod(self.fake_blender, 0o755)
        self.install_fake_forma("fake-forma-measures")
        self.argv_log = os.path.join(root, "blender-argv.log")
        self.env = dict(os.environ)
        self.env.update({
            "FORMA_STATE_DIR": self.state_dir,
            "FORMA_BLENDER_BIN": self.fake_blender,
            "BLENDER_FAKE_ARGV_LOG": self.argv_log,
        })
        # Runs land in the runs folder (the runsDir setting):
        # point it at this case's planted-runs folder, which
        # is where plant_run puts the runs under test.
        out = subprocess.run(
            [os.path.join(BIN, "forma-state"), "set", "runsDir",
             self.runs()], env=self.env, capture_output=True,
            text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)

    def tearDown(self):
        self.tmp.cleanup()

    def install_fake_forma(self, fixture):
        dst = os.path.join(self.state_dir, "bin", "forma")
        shutil.copy(os.path.join(FIXTURES, fixture), dst)
        os.chmod(dst, 0o755)

    def verb(self, *args, env_extra=None):
        env = dict(self.env)
        if env_extra:
            env.update(env_extra)
        proc = subprocess.run(
            [sys.executable, os.path.join(BIN, "forma-blender")]
            + list(args),
            capture_output=True, text=True, env=env, timeout=60)
        return proc

    def envelope(self, *args, **kw):
        proc = self.verb(*args, **kw)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def runs(self):
        # The planted-runs folder: the state dir's runs/ by
        # address, seated as the runs folder through the
        # runsDir setting in setUp (runs live wherever the
        # setting points; the fixtures point it here).
        return os.path.join(self.state_dir, "runs")

    def plant_run(self, stamp, receipt):
        os.makedirs(self.runs(), exist_ok=True)
        glb = os.path.join(self.runs(), f"{stamp}.glb")
        with open(glb, "wb") as fh:
            fh.write(b"FAKE-GLB\n")
        with open(os.path.join(self.runs(),
                               f"{stamp}.receipt.json"),
                  "w", encoding="utf-8") as fh:
            json.dump(receipt, fh)
        return glb


class AssembleTests(BlenderCase):

    def test_script_eval_assembles(self):
        env = self.envelope("--script", BOX)
        self.assertTrue(env["ok"], env)
        self.assertTrue(env["glb"].endswith(".glb"))
        self.assertTrue(os.path.isfile(env["png"]))
        # The render lands beside the GLB by default.
        self.assertEqual(os.path.dirname(env["png"]),
                         os.path.dirname(env["glb"]))
        self.assertEqual((env["meshes"], env["verts"],
                          env["faces"]), (1, 8, 6))
        self.assertTrue(env["assembled"].startswith("ASSEMBLED "))
        # Forma's side of the receipt: the measures fake's box.
        self.assertIsNotNone(env["forma"])
        self.assertEqual(env["forma"]["volume"], 1.0)
        self.assertTrue(env["forma"]["watertight"])
        self.assertTrue(env["formaReceipt"].endswith(
            ".receipt.json"))
        # Blender was driven with the SHIPPED scene asset.
        with open(self.argv_log, encoding="utf-8") as fh:
            logged = fh.read()
        self.assertIn("forma_blender_assemble.py", logged)
        self.assertIn("--background", logged)

    def test_explicit_out_path(self):
        out = os.path.join(self.tmp.name, "chosen.png")
        env = self.envelope("--script", BOX, "--out", out)
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["png"], out)
        self.assertTrue(os.path.isfile(out))

    def test_newest_glb_and_kernel_block_measures(self):
        older = self.plant_run("20260101-000000-1", {
            "ok": True, "subcommand": "eval", "stdout": "{}"})
        newer = self.plant_run("20260102-000000-2", {
            "ok": True, "subcommand": "eval", "stdout": "{}",
            "kernel": {"status": "compared",
                       "forma": {"volume": 0.8,
                                 "watertight": True,
                                 "verts": 16, "faces": 24}}})
        os.utime(older, (1000000000, 1000000000))
        os.utime(newer, (1000001000, 1000001000))
        env = self.envelope()
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["glb"], newer)
        # Measures came from the receipt's kernel block.
        self.assertEqual(env["forma"]["volume"], 0.8)

    def test_kernel_glb_is_not_the_newest_pick(self):
        glb = self.plant_run("20260101-000000-1", {
            "ok": True, "subcommand": "eval", "stdout": "{}"})
        lane = os.path.join(self.runs(), "20260103-000000-9.kernel.glb")
        with open(lane, "wb") as fh:
            fh.write(b"FAKE-GLB\n")
        os.utime(glb, (1000000000, 1000000000))
        os.utime(lane, (1000002000, 1000002000))
        env = self.envelope()
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["glb"], glb)

    def test_explicit_glb(self):
        glb = self.plant_run("20260101-000000-1", {
            "ok": True, "subcommand": "eval", "stdout": "{}"})
        env = self.envelope("--glb", glb)
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["glb"], glb)
        # The planted receipt's stdout carries no Observation:
        # forma's measures are honestly null, not invented.
        self.assertIsNone(env["forma"])


class RefusalTests(BlenderCase):

    def test_no_glb_no_script(self):
        env = self.envelope()
        self.assertFalse(env["ok"])
        self.assertIn("no GLB to assemble", env["error"])

    def test_missing_glb_path(self):
        env = self.envelope("--glb", "/nonexistent/x.glb")
        self.assertFalse(env["ok"])
        self.assertIn("GLB not found", env["error"])

    def test_blender_not_on_path(self):
        self.plant_run("20260101-000000-1", {
            "ok": True, "subcommand": "eval", "stdout": "{}"})
        env = dict(self.env)
        del env["FORMA_BLENDER_BIN"]
        # A PATH with the system basics but no blender (this
        # VM has none anywhere; /usr/bin + /bin carry python3
        # and jq for the sibling verbs).
        env["PATH"] = os.pathsep.join(["/usr/bin", "/bin"])
        proc = subprocess.run(
            [sys.executable, os.path.join(BIN, "forma-blender")],
            capture_output=True, text=True, env=env, timeout=60)
        out = json.loads(proc.stdout)
        self.assertFalse(out["ok"])
        self.assertIn("blender not found on PATH", out["error"])

    def test_blender_failure_is_named(self):
        env = self.envelope("--script", BOX,
                            env_extra={"FAKE_BLENDER_FAIL": "1"})
        self.assertFalse(env["ok"])
        self.assertIn("blender exited 1", env["error"])

    def test_eval_failure_carries_forma_error(self):
        self.install_fake_forma("fake-forma")
        env = self.envelope(
            "--script", BOX,
            env_extra={"FORMA_FAKE_FAIL": "1"})
        self.assertFalse(env["ok"])
        self.assertIn("forma", env["error"])

    def test_usage_error_exit_2(self):
        proc = self.verb("--sideways")
        self.assertEqual(proc.returncode, 2)


class StaticTests(unittest.TestCase):

    def test_asset_shipped_in_tree(self):
        asset = os.path.join(PLUGIN, "blender-lane",
                             "forma_blender_assemble.py")
        self.assertTrue(os.path.isfile(asset))
        with open(asset, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("ASSEMBLED", text)
        self.assertIn("import_scene.gltf", text)

    def test_verb_drives_the_shipped_asset(self):
        with open(os.path.join(BIN, "forma-blender"),
                  encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("blender-lane", text)
        self.assertIn("forma_blender_assemble.py", text)


if __name__ == "__main__":
    unittest.main()
