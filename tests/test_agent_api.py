import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hulotte import agent_api  # noqa: E402


class AgentApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.project = str(Path(self.directory.name) / "chain")
        self.created = agent_api.create_project(self.project)

    def tearDown(self):
        self.directory.cleanup()

    def test_create_project(self):
        self.assertEqual(self.created["executable"], "chain")
        self.assertIn("src/main.cpp", self.created["files"])
        self.assertIn("AGENTS.md", self.created["files"])
        self.assertTrue(any("cmake --build" in step for step in self.created["next_steps"]))
        with self.assertRaises(FileExistsError):
            agent_api.create_project(self.project)

    def test_add_verilator_module(self):
        preview = agent_api.add_module(self.project, "Decoder", "verilator", in_type="int8_t", in_width=6,
                                       in_lanes=16, out_width=1, out_lanes=8, dry_run=True)
        self.assertFalse(preview["written"])
        self.assertFalse((Path(self.project) / "src/hw/Decoder.sv").exists())
        self.assertIn("src/hw/Decoder.sv", preview["files"])
        self.assertIn("16 element(s) of 6 bit(s)", preview["integration"])
        added = agent_api.add_module(self.project, "Decoder", "verilator", in_type="int8_t", in_width=6,
                                     in_lanes=16, out_width=1, out_lanes=8)
        self.assertTrue(added["written"])
        self.assertTrue((Path(self.project) / "src/hw/Decoder.sv").is_file())
        with self.assertRaises(FileExistsError):
            agent_api.add_module(self.project, "Decoder", "verilator")
        block = agent_api.rtl_of_block(self.project, "Decoder")
        self.assertEqual(block["interface"]["in_lanes"], 16)
        self.assertEqual(block["interface"]["in_t"], "int8_t")
        self.assertIn("module Decoder", block["rtl"])

    def test_interface_options_only_for_verilator(self):
        with self.assertRaises(ValueError):
            agent_api.add_module(self.project, "Gain", "custom", in_lanes=4)
        added = agent_api.add_module(self.project, "Gain", "custom", in_type="float", out_type="float")
        self.assertIn("src/custom/Gain.hpp", added["files"])

    def test_status_and_synthesis_refused_without_check(self):
        agent_api.add_module(self.project, "Filter", "verilator")
        status = agent_api.project_status(self.project)
        self.assertFalse(status["built"])
        self.assertEqual(status["modules"]["verilator"], ["Filter"])
        self.assertEqual(status["blocks"][0]["check"], "never verified")
        self.assertTrue(all(f["state"] == "up to date" for f in status["generated_files"]))
        added = agent_api.synthesis_add(self.project, "Filter")
        self.assertIn("synth/odatix.yml", added["files"])
        self.assertFalse(agent_api.synthesis_status(self.project)["all_verified"])
        with self.assertRaisesRegex(ValueError, "did not check"):
            agent_api.synthesis_command(self.project)

    def test_update_project(self):
        cmake = Path(self.project) / "CMakeLists.txt"
        cmake.write_text(cmake.read_text() + "# local change\n")
        plan = agent_api.update_project(self.project)
        self.assertIn({"path": "CMakeLists.txt", "state": "edited"}, plan["files"])
        applied = agent_api.update_project(self.project, apply=True)
        self.assertEqual(applied["skipped_edited_by_hand"], ["CMakeLists.txt"])

    def test_catalog(self):
        modules = agent_api.catalog("aff3ct")
        self.assertTrue(any(m["id"] == "Channel_AWGN_LLR" for m in modules))
        described = agent_api.catalog_module("aff3ct", "Channel_AWGN_LLR")
        self.assertIn("tasks", described["module"])
        self.assertIn("Channel_AWGN_LLR", described["integration"])
        with self.assertRaises(ValueError):
            agent_api.catalog("vhdl")

    def test_not_a_project(self):
        with self.assertRaises(ValueError):
            agent_api.project_status(self.directory.name)

    def test_environment(self):
        environment = agent_api.environment()
        self.assertIn("streampu", environment["libraries"])
        self.assertIn("verilator", environment["tools"])


if __name__ == "__main__":
    unittest.main()
