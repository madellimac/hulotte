"""The MCP server, end to end: a real MCP client starts `python -m hulotte mcp` and calls its tools over stdio.
Skipped when the MCP Python SDK is not installed (pip install "hulotte[mcp]")."""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[1] / "src"

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    ClientSession = None


def field(result, snake, camel):
    return getattr(result, snake, None) if hasattr(result, snake) else getattr(result, camel, None)


@unittest.skipIf(ClientSession is None, "MCP Python SDK not installed")
class McpServerTests(unittest.TestCase):
    def run_client(self, scenario):
        environment = dict(os.environ, PYTHONPATH=str(SOURCES))
        parameters = StdioServerParameters(command=sys.executable, args=["-m", "hulotte", "mcp"], env=environment)

        async def main():
            async with stdio_client(parameters) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await scenario(session)

        return asyncio.run(asyncio.wait_for(main(), timeout=60))

    def test_tools_and_a_project(self):
        with tempfile.TemporaryDirectory() as directory:
            project = str(Path(directory) / "chain")

            async def scenario(session):
                tools = {tool.name for tool in (await session.list_tools()).tools}
                created = await session.call_tool("create_project", {"project_dir": project})
                added = await session.call_tool("add_module", {"project_dir": project, "name": "Filter",
                                                               "module_type": "verilator", "in_lanes": 4})
                again = await session.call_tool("add_module", {"project_dir": project, "name": "Filter",
                                                               "module_type": "verilator"})
                status = await session.call_tool("project_status", {"project_dir": project})
                return tools, created, added, again, status

            tools, created, added, again, status = self.run_client(scenario)
        self.assertTrue({"environment", "catalog", "create_project", "add_module", "project_status",
                         "synthesis_command", "synthesis_report", "draw_chain"} <= tools)
        self.assertFalse(field(created, "is_error", "isError"))
        added_data = field(added, "structured_content", "structuredContent")
        self.assertTrue(added_data["written"])
        self.assertIn("simulate::input", added_data["integration"])
        self.assertTrue(field(again, "is_error", "isError"))
        status_data = field(status, "structured_content", "structuredContent")
        self.assertEqual(status_data["modules"]["verilator"], ["Filter"])


if __name__ == "__main__":
    unittest.main()
