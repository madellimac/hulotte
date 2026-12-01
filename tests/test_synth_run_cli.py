import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CLI_PATH = REPOSITORY_ROOT / "hulotte.py"
HAMMING_INTERFACE = ("--in-type", "int8_t", "--in-width", "6", "--in-lanes", "7",
                     "--out-width", "1", "--out-lanes", "4")
# Stands for odatix: records its arguments and working directory, answers --version.
FAKE_ODATIX = '''#!{python}
import json, os, sys
if sys.argv[1:] == ["--version"]:
    print("Odatix " + os.environ.get("FAKE_ODATIX_VERSION", "4.0.0"))
    sys.exit(0)
with open(os.environ["FAKE_ODATIX_LOG"], "a") as log:
    log.write(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd()}}) + "\\n")
sys.exit(int(os.environ.get("FAKE_ODATIX_EXIT", "0")))
'''


class SynthRunTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.fake = self.directory / "odatix"
        self.fake.write_text(FAKE_ODATIX.format(python=sys.executable))
        self.fake.chmod(0o755)
        self.log = self.directory / "odatix.log"
        self.environment = {**os.environ, "HULOTTE_ODATIX": str(self.fake), "FAKE_ODATIX_LOG": str(self.log)}
        self.project_dir = self.make_project()

    def tearDown(self):
        self.temporary_directory.cleanup()

    def run_cli(self, *arguments, **environment):
        return subprocess.run([sys.executable, str(CLI_PATH), *arguments], capture_output=True, text=True,
                              timeout=60, env={**self.environment, **environment})

    def make_project(self) -> Path:
        project_dir = self.directory / "project"
        for arguments in (("init", str(project_dir)),
                          ("module", "add", str(project_dir), "--type", "verilator", "--name", "Decoder_hw",
                           "--yes", *HAMMING_INTERFACE),
                          ("synth", "add", str(project_dir), "--name", "Decoder_hw", "--yes")):
            result = self.run_cli(*arguments)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return project_dir

    def mark_verified(self):
        """Write the check record as mark_verified() does, for the current RTL."""
        namespace = runpy.run_path(str(CLI_PATH))
        rtl_sha256, files = namespace["rtl_manifest"](self.project_dir)
        lines = ['module: "Decoder_hw"', 'test: "check_hw"', 'date: "2026-11-20T10:00:00"',
                 f'rtl_sha256: "{rtl_sha256}"', "rtl_files:"]
        lines += [f'  "{name}": "{digest}"' for name, digest in files.items()]
        lines += ['parameters: {"IN_WIDTH": 6, "IN_LANES": 7, "OUT_WIDTH": 1, "OUT_LANES": 4}', "cycles:"]
        record = self.project_dir / "synth/verified/Decoder_hw.yml"
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text("\n".join(lines) + "\n")

    def calls(self) -> list:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.is_file() else []

    def runs(self) -> list:
        path = self.project_dir / "synth/results/hulotte_runs.yml"
        return [json.loads(line[4:]) for line in path.read_text().splitlines() if line.startswith("  - ")]

    def test_run_builds_the_odatix_command_and_runs_it_in_synth(self):
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir), "--freq", "100", "--freq", "150.5",
                              "--synth-only", "--target", "xc7a35t-cpg236-1", "-j", "2", "--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Running in synth/:", result.stdout)
        self.assertIn("odatix ps", result.stdout)
        [call] = self.calls()
        self.assertEqual(Path(call["cwd"]), (self.project_dir / "synth").resolve())
        self.assertEqual(call["argv"], [
            "synth", "-c", "odatix.yml", "-t", "vivado", "-a", "Decoder_hw/verified",
            "--target", "xc7a35t-cpg236-1", "--at", "100", "--at", "150.5", "--until", "synthesis",
            "-j", "2", "-o", "-y", "-E", "-Q"])
        self.assertIn("hulotte synth report", result.stdout)
        [run] = self.runs()
        self.assertEqual(run["blocks"], ["Decoder_hw"])
        self.assertEqual(run["states"], {"Decoder_hw": "verified"})
        self.assertFalse(run["forced"])
        self.assertEqual(run["exit_code"], 0)
        namespace = runpy.run_path(str(CLI_PATH))
        self.assertEqual(run["rtl_sha256"], namespace["rtl_manifest"](self.project_dir)[0])

    def test_default_run_lets_odatix_ask_and_uses_the_settings_frequencies(self):
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        [call] = self.calls()
        self.assertEqual(call["argv"], ["synth", "-c", "odatix.yml", "-t", "vivado", "-a", "Decoder_hw/verified", "-o", "-E", "-Q"])

    def test_reuse_lets_odatix_skip_finished_jobs(self):
        # Without -o, Odatix skips a finished job without looking at the RTL: only on request.
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir), "--reuse", "--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("may come from a former RTL", result.stdout)
        self.assertNotIn("-o", self.calls()[0]["argv"])

    def test_dry_run_prints_the_command_without_odatix(self):
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir), "--fmax", "--dry-run",
                              HULOTTE_ODATIX="", PATH="/usr/bin:/bin")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("dry run, nothing was started", result.stdout)
        self.assertIn("odatix fmax -c odatix.yml -t vivado -a Decoder_hw/verified -o -E -Q", result.stdout)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.project_dir / "synth/results/hulotte_runs.yml").exists())

        result = self.run_cli("synth", "run", str(self.project_dir), "--dry-run",
                              FAKE_ODATIX_VERSION="3.0.0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.calls(), [])

    def test_dry_run_still_refuses_unchecked_rtl(self):
        result = self.run_cli("synth", "run", str(self.project_dir), "--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("never verified", result.stderr)

    def test_fmax_runs_odatix_fmax_and_excludes_fixed_frequencies(self):
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir), "--fmax", "--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.calls()[0]["argv"][:1], ["fmax"])
        result = self.run_cli("synth", "run", str(self.project_dir), "--fmax", "--freq", "100")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)

    def test_run_refuses_unchecked_or_modified_rtl_unless_forced(self):
        result = self.run_cli("synth", "run", str(self.project_dir), "--yes")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Decoder_hw: never verified", result.stderr)
        self.assertIn("--force", result.stderr)

        self.mark_verified()
        rtl = self.project_dir / "src/hw/Decoder_hw.sv"
        rtl.write_text(rtl.read_text() + "// changed\n")
        result = self.run_cli("synth", "run", str(self.project_dir), "--yes")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Decoder_hw: MODIFIED", result.stderr)
        self.assertIn("src/hw/Decoder_hw.sv", result.stderr)
        self.assertEqual(self.calls(), [])

        result = self.run_cli("synth", "run", str(self.project_dir), "--yes", "--force")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("WARNING: Decoder_hw is MODIFIED", result.stdout)
        [run] = self.runs()
        self.assertTrue(run["forced"])
        self.assertEqual(run["states"], {"Decoder_hw": "MODIFIED"})

    def test_run_checks_the_blocks_and_odatix(self):
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir), "--name", "Other_hw")
        self.assertEqual(result.returncode, 1)
        self.assertIn("No Odatix architecture for: Other_hw (available: Decoder_hw)", result.stderr)

        result = self.run_cli("synth", "run", str(self.project_dir), FAKE_ODATIX_VERSION="3.9.1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Odatix 3.9.1 is too old: 4.0.0 or later is required", result.stderr)

        result = self.run_cli("synth", "run", str(self.project_dir), HULOTTE_ODATIX=str(self.directory / "missing"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("HULOTTE_ODATIX does not name a file", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_run_returns_the_exit_code_of_odatix(self):
        self.mark_verified()
        result = self.run_cli("synth", "run", str(self.project_dir), "--yes", FAKE_ODATIX_EXIT="3")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(self.runs()[-1]["exit_code"], 3)

    def test_run_needs_a_synth_workspace(self):
        project_dir = self.directory / "bare"
        self.assertEqual(self.run_cli("init", str(project_dir)).returncode, 0)
        result = self.run_cli("synth", "run", str(project_dir))
        self.assertEqual(result.returncode, 1)
        self.assertIn("run `hulotte synth add` first", result.stderr)


if __name__ == "__main__":
    unittest.main()
