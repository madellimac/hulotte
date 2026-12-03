import importlib.util
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "docs" / "hooks" / "cli_reference.py"


def load_hook():
    spec = importlib.util.spec_from_file_location("cli_reference", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CliReferenceTests(unittest.TestCase):
    def test_every_command_has_a_section(self):
        text = load_hook().cli_reference()
        for command in ("init", "module list", "module add", "synth add", "synth run", "synth report",
                        "synth status", "update", "deps install", "deps status", "doctor"):
            self.assertIn(f"`hulotte {command}`", text)
        self.assertIn("--dry-run", text)

    def test_marker_is_replaced(self):
        hook = load_hook()
        page = hook.on_page_markdown(f"# CLI\n\n{hook.MARKER}\n", page=None)
        self.assertNotIn(hook.MARKER, page)
        self.assertIn("usage: hulotte", page)


if __name__ == "__main__":
    unittest.main()
