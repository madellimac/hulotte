import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CLI_PATH = REPOSITORY_ROOT / "hulotte.py"
HAMMING_INTERFACE = ("--in-type", "int8_t", "--in-width", "6", "--in-lanes", "7",
                     "--out-width", "1", "--out-lanes", "4")
TARGET = "xc7a100t-csg324-1"
FAKE_ODATIX = '''#!{python}
import sys
print("Odatix 4.0.0")
'''


def odatix_record(step, last, metrics, kind="custom_freq_synthesis", frequency=100,
                  timestamp="2026-11-20_18-00-00", block="Decoder_hw", configuration="verified", index=None):
    """A record of results_vivado.yml as Odatix 4.0.0 writes it (schema 2, one record per step of a job)."""
    meta = {"type": kind, "tool": "vivado", "flow": "standard", "step": step, "target": TARGET,
            "architecture": block, "configuration": configuration, "timestamp": timestamp,
            "_step_index": SYNTH_STEPS.index(step) if index is None else index, "_last_step": last}
    if kind == "custom_freq_synthesis":
        meta["frequency"] = frequency
    return {"meta": meta, "metrics": metrics}


SYNTH_STEPS = ["elaboration", "synthesis", "pnr"]


class SynthReportTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.project_dir = self.directory / "project"
        for arguments in (("init", str(self.project_dir)),
                          ("module", "add", str(self.project_dir), "--type", "verilator", "--name", "Decoder_hw",
                           "--yes", *HAMMING_INTERFACE),
                          ("synth", "add", str(self.project_dir), "--name", "Decoder_hw", "--yes")):
            result = self.run_cli(*arguments)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.namespace = runpy.run_path(str(CLI_PATH))
        self.rtl_sha256 = self.namespace["rtl_manifest"](self.project_dir)[0]

    def tearDown(self):
        self.temporary_directory.cleanup()

    def run_cli(self, *arguments, **environment):
        return subprocess.run([sys.executable, str(CLI_PATH), *arguments], capture_output=True, text=True,
                              timeout=60, env={**os.environ, **environment})

    def mark_verified(self, cycles=None):
        """Write the check record as mark_verified() does, for the current RTL."""
        rtl_sha256, files = self.namespace["rtl_manifest"](self.project_dir)
        lines = ['module: "Decoder_hw"', 'test: "check_hw"', 'date: "2026-11-20T17:53:16"',
                 f'rtl_sha256: "{rtl_sha256}"', "rtl_files:"]
        lines += [f'  "{name}": "{digest}"' for name, digest in files.items()]
        lines += ['parameters: {"IN_WIDTH": 6, "IN_LANES": 7, "OUT_WIDTH": 1, "OUT_LANES": 4}', "cycles:"]
        for point in cycles if cycles is not None else [
                {"condition": "Eb/N0 = 0.0 dB", "frames": 10, "latency_min": 17, "latency_mean": 17, "latency_max": 17,
                 "interval_min": 18, "interval_mean": 18, "interval_max": 18},
                {"condition": "Eb/N0 = 7.0 dB", "frames": 10, "latency_min": 15, "latency_mean": 16, "latency_max": 17,
                 "interval_min": 16, "interval_mean": 16.5, "interval_max": 18}]:
            lines.append("  - " + json.dumps(point))
        path = self.project_dir / "synth/verified/Decoder_hw.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n")

    def write_runs(self, *runs):
        path = self.project_dir / "synth/results/hulotte_runs.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("runs:\n" + "".join("  - " + json.dumps(run) + "\n" for run in runs))

    def run_record(self, date="2026-11-20T17:59:30", rtl_sha256=None, state="verified", forced=False):
        return {"date": date, "command": "synth -c odatix.yml", "blocks": ["Decoder_hw"],
                "rtl_sha256": rtl_sha256 or self.rtl_sha256, "states": {"Decoder_hw": state},
                "forced": forced, "exit_code": 0, "interrupted": False}

    def write_results(self, *records):
        path = self.project_dir / "synth/results/results_vivado.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump({"schema": 2, "units": {"Fmax": "MHz", "Worst_Slack": "ns"},
                                        "results": list(records)}, sort_keys=False))

    def fixed_frequency_results(self, timestamp="2026-11-20_18-00-00"):
        """Hamming decoder at 100 MHz (met, the real run of 2026-11-20) and 200 MHz (failed), three steps each."""
        return [
            odatix_record("elaboration", False, {"RTL_Reg_count": 118}, timestamp=timestamp),
            odatix_record("synthesis", False, {"LUT_count": 90, "Reg_count": 118, "Worst_Slack": 1.5}, timestamp=timestamp),
            odatix_record("pnr", True, {"LUT_count": 84, "Reg_count": 118, "BRAM_count": 0, "DSP_count": 0,
                                        "Worst_Slack": 0.228}, timestamp=timestamp),
            odatix_record("pnr", True, {"LUT_count": 86, "Reg_count": 118, "Worst_Slack": -1.0},
                          frequency=200, timestamp=timestamp),
        ]

    def report(self):
        result = self.run_cli("synth", "report", str(self.project_dir))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout, yaml.safe_load((self.project_dir / "synth/report.yml").read_text())

    def test_estimated_fmax_from_the_highest_frequency_that_meets_timing(self):
        self.mark_verified()
        self.write_runs(self.run_record())
        self.write_results(*self.fixed_frequency_results())
        text, report = self.report()
        [block] = report["blocks"]
        self.assertEqual(block["check"], "verified")
        [synthesis] = block["synthesis"]
        self.assertEqual(synthesis["target"], TARGET)
        self.assertEqual(synthesis["result"], "yes")
        self.assertEqual(synthesis["fmax_kind"], "estimated")
        self.assertEqual(synthesis["from_frequency_mhz"], 100)
        self.assertAlmostEqual(synthesis["fmax_mhz"], 1000 / (10 - 0.228), places=2)
        self.assertEqual(synthesis["step"], "pnr")
        self.assertEqual(synthesis["area"]["LUT_count"], 84)  # the last step, not the synthesis
        first, last = synthesis["points"]
        fmax = 1000 / (10 - 0.228)
        self.assertAlmostEqual(first["latency_ns"], 17 * 1000 / fmax, places=2)
        self.assertAlmostEqual(first["throughput_mframes_per_s"], fmax / 18, places=4)
        self.assertAlmostEqual(last["throughput_mframes_per_s"], fmax / 16.5, places=4)
        self.assertIn("102.3 est.@100", text)
        self.assertIn("17 cy = 166.1 ns", text)
        self.assertIn("16 (15-17) cy", text)
        self.assertIn("Mframe/s", text)
        self.assertIn("Written: ", text)

    def test_lowest_frequency_when_none_meets_timing(self):
        self.mark_verified()
        self.write_runs(self.run_record())
        self.write_results(odatix_record("pnr", True, {"Worst_Slack": -2.0}, frequency=100),
                           odatix_record("pnr", True, {"Worst_Slack": -6.0}, frequency=200))
        _, report = self.report()
        [synthesis] = report["blocks"][0]["synthesis"]
        self.assertEqual(synthesis["from_frequency_mhz"], 100)
        self.assertAlmostEqual(synthesis["fmax_mhz"], 1000 / 12, places=2)

    def test_measured_fmax_comes_first(self):
        self.mark_verified()
        self.write_runs(self.run_record())
        self.write_results(*self.fixed_frequency_results(),
                           odatix_record("synthesis", True, {"Fmax": 131, "LUT_count": 95, "Reg_count": 118},
                                         kind="fmax_synthesis", timestamp="2026-11-20_19-00-00"))
        text, report = self.report()
        [synthesis] = report["blocks"][0]["synthesis"]
        self.assertEqual(synthesis["fmax_kind"], "measured")
        self.assertEqual(synthesis["fmax_mhz"], 131)
        self.assertIsNone(synthesis["from_frequency_mhz"])
        self.assertEqual(synthesis["area"]["LUT_count"], 95)
        self.assertNotIn("est.", text.splitlines()[1])

    def test_results_of_another_rtl_are_stale(self):
        self.mark_verified()
        self.write_runs(self.run_record(rtl_sha256="0" * 64))
        self.write_results(*self.fixed_frequency_results())
        text, report = self.report()
        self.assertEqual(report["blocks"][0]["synthesis"][0]["result"], "STALE")
        self.assertIn("run `hulotte synth run` again", text)

    def test_provenance_is_the_last_run_before_the_result(self):
        # A --reuse run after the results does not vouch for them: the run before them does.
        self.mark_verified()
        self.write_runs(self.run_record(date="2026-11-20T17:59:30", rtl_sha256="0" * 64),
                        self.run_record(date="2026-11-21T09:00:00"))
        self.write_results(*self.fixed_frequency_results(timestamp="2026-11-20_18-00-00"))
        _, report = self.report()
        self.assertEqual(report["blocks"][0]["synthesis"][0]["result"], "STALE")

    def test_forced_and_unknown_results(self):
        self.mark_verified()
        self.write_runs(self.run_record(state="MODIFIED", forced=True))
        self.write_results(*self.fixed_frequency_results())
        _, report = self.report()
        self.assertEqual(report["blocks"][0]["synthesis"][0]["result"], "forced")

        (self.project_dir / "synth/results/hulotte_runs.yml").unlink()
        text, report = self.report()
        self.assertEqual(report["blocks"][0]["synthesis"][0]["result"], "unknown")
        self.assertIn("Odatix run by hand", text)

    def test_verified_results_are_preferred_to_stale_ones(self):
        self.mark_verified()
        self.write_runs(self.run_record(date="2026-11-20T17:00:00", rtl_sha256="0" * 64),
                        self.run_record(date="2026-11-20T18:30:00"))
        self.write_results(odatix_record("pnr", True, {"Worst_Slack": 3.0}, frequency=200, timestamp="2026-11-20_17-00-05"),
                           odatix_record("pnr", True, {"Worst_Slack": 0.5}, frequency=100, timestamp="2026-11-20_18-30-05"))
        _, report = self.report()
        [synthesis] = report["blocks"][0]["synthesis"]
        self.assertEqual(synthesis["result"], "yes")
        self.assertEqual(synthesis["from_frequency_mhz"], 100)

    def test_other_configurations_and_types_are_ignored(self):
        self.mark_verified()
        self.write_runs(self.run_record())
        self.write_results(*self.fixed_frequency_results(),
                           odatix_record("pnr", True, {"Worst_Slack": 9.0}, frequency=300, configuration="by_hand"),
                           {"meta": {"type": "simulation", "architecture": "Decoder_hw"}, "metrics": {}})
        _, report = self.report()
        self.assertEqual(report["blocks"][0]["synthesis"][0]["from_frequency_mhz"], 100)

    def test_checked_block_without_synthesis(self):
        self.mark_verified()
        text, report = self.report()
        [block] = report["blocks"]
        self.assertEqual(block["synthesis"], [])
        self.assertEqual(len(block["cycles"]), 2)
        self.assertIn("not synthesized", text)

    def test_modified_rtl_is_reported(self):
        self.mark_verified()
        rtl = self.project_dir / "src/hw/Decoder_hw.sv"
        rtl.write_text(rtl.read_text() + "// changed\n")
        text, report = self.report()
        self.assertEqual(report["blocks"][0]["check"], "MODIFIED")
        self.assertIn("the simulation check is MODIFIED", text)

    def test_nothing_to_report(self):
        result = self.run_cli("synth", "report", str(self.project_dir))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Nothing to report", result.stderr)

    def test_unreadable_results(self):
        self.mark_verified()
        path = self.project_dir / "synth/results/results_vivado.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fmax_synthesis: {}\n")
        result = self.run_cli("synth", "report", str(self.project_dir))
        self.assertEqual(result.returncode, 1)
        self.assertIn("not an Odatix 4 results file", result.stderr)

    def test_doctor_reports_odatix(self):
        fake = self.directory / "odatix"
        fake.write_text(FAKE_ODATIX.format(python=sys.executable))
        fake.chmod(0o755)
        result = self.run_cli("doctor", HULOTTE_ODATIX=str(fake))
        self.assertIn(f"odatix: available ({fake}, version 4.0.0)", result.stdout)
        result = self.run_cli("doctor", HULOTTE_ODATIX="", PATH="/usr/bin:/bin")
        self.assertIn("odatix: not found (optional", result.stdout)


if __name__ == "__main__":
    unittest.main()
