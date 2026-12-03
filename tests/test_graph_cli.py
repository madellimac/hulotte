import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hulotte import graph  # noqa: E402
from hulotte.cli import main, render_template  # noqa: E402

# Written by Sequence::export_dot() for source -> Filter_block -> comparator (StreamPU b036089).
STREAMPU_DOT = """digraph Sequence {
	subgraph "cluster_Sub-sequence 0 (depth = 0)_0x16b5501e0" {
		node [style=filled];
		subgraph "cluster_0x16b550610_0x10528b7b8" {
			node [style=filled];
			subgraph "cluster_0xb9d001ca0" {
				node [style=filled];
				"0x10528ba68"[label="out[0]:out_data"];
				"0x10528bb28"[label="out[1]:out_count"];
				"0x10528bbe8"[label="out[2]:status"];
				label="generate (id = 0)";
				color=blue;
			}
			label="Source_random\\nexec order: [0]\\naddr: 0x16b550610";
			color=blue;
		}
		subgraph "cluster_0x16b5504d0_0x10528d4f8" {
			node [style=filled];
			subgraph "cluster_0xb9d001ca8" {
				node [style=filled];
				"0x10528d6f8"[label="in[0]:input", penwidth="2.0"];
				"0x10528d7b8"[label="out[1]:output"];
				"0x10528d878"[label="out[2]:status"];
				label="simulate (id = 1)";
				color=blue;
			}
			label="Filter_block\\nexec order: [1]\\naddr: 0x16b5504d0";
			color=blue;
		}
		subgraph "cluster_0x16b550410_0x10528d9d8" {
			node [style=filled];
			subgraph "cluster_0xb9d001cb0" {
				node [style=filled];
				"0x10528dbd8"[label="in[0]:in_ref"];
				"0x10528dc98"[label="in[1]:in_got", penwidth="2.0"];
				"0x10528dd58"[label="out[2]:status"];
				label="check (id = 2)";
				color=red;
			}
			label="Comparator\\nexec order: [2]\\naddr: 0x16b550410";
			color=blue;
		}
		label="Sub-sequence 0 (depth = 0)";
		color=blue;
	}
	"0x10528ba68" -> "0x10528dbd8"[label="0"]
	"0x10528ba68" -> "0x10528d6f8"[label="1"]
	"0x10528d7b8" -> "0x10528dc98"
}
"""


class ParseTests(unittest.TestCase):
    def test_modules_tasks_and_sockets(self):
        modules, edges = graph.parse_streampu_dot(STREAMPU_DOT)
        self.assertEqual([m.name for m in modules], ["Source_random", "Filter_block", "Comparator"])
        source, block, comparator = modules
        self.assertEqual([t.name for t in block.tasks], ["simulate"])
        self.assertEqual([s for _, s in source.tasks[0].outputs], ["out_data", "out_count"])   # status dropped
        self.assertEqual([s for _, s in block.tasks[0].inputs], ["input"])
        self.assertEqual([s for _, s in comparator.tasks[0].inputs], ["in_ref", "in_got"])
        self.assertEqual(len(edges), 3)

    def test_render_highlights_hardware(self):
        modules, edges = graph.parse_streampu_dot(STREAMPU_DOT)
        text = graph.render_chain_dot(modules, edges, hardware=frozenset({"Filter_block"}))
        self.assertIn("rankdir=LR", text)
        self.assertIn("Verilator / simulate", text)
        self.assertIn(graph.HARDWARE_FILL, text)
        self.assertNotIn("0x", text)                # no addresses left
        self.assertNotIn("status", text)
        self.assertEqual(text.count(" -> "), 3)
        self.assertIn("t0:o0:e -> t1:i0:w;", text)

    def test_multi_task_module_is_a_cluster(self):
        module = graph.Module("Monitor_BFER", [graph.Task("check_errors", [("a", "U")], []),
                                               graph.Task("get_fer", [], [("b", "fer")])])
        text = graph.render_chain_dot([module], [])
        self.assertIn('label="Monitor_BFER"', text)
        self.assertIn("check_errors", text)


class CommandTests(unittest.TestCase):
    def test_main_template_exports_the_graph(self):
        main_cpp = render_template("project/main.cpp.j2", project_name="p", executable_name="p")
        self.assertIn('std::getenv("HULOTTE_GRAPH")', main_cpp)
        self.assertIn("sequence.export_dot(graph_file);", main_cpp)
        self.assertIn("#include <fstream>", main_cpp)

    def test_unbuilt_project_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "demo"
            self.assertEqual(main(["init", str(project)]), 0)
            error = io.StringIO()
            with redirect_stderr(error):
                self.assertEqual(main(["graph", str(project)]), 1)
            self.assertIn("build the project first", error.getvalue())

    def test_unknown_format_is_refused(self):
        error = io.StringIO()
        with redirect_stderr(error):
            self.assertEqual(main(["graph", ".", "-o", "chain.jpg"]), 1)
        self.assertIn(".svg", error.getvalue())


if __name__ == "__main__":
    unittest.main()
