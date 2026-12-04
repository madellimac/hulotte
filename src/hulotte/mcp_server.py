"""`hulotte mcp`: the MCP server of Hulotte, over stdio, for coding agents (Claude Code, Copilot, Cursor...).

The tools are the functions of agent_api.py. Install with `pip install "hulotte[mcp]"`, then for Claude Code:
`claude mcp add --transport stdio --scope user hulotte -- hulotte mcp`, or install the plugin (docs: Agents).
"""

from __future__ import annotations

import inspect

from . import __version__
from . import agent_api

try:                                   # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:                    # 1.x
    from mcp.server.fastmcp import FastMCP as _Server
from mcp.types import ToolAnnotations

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
CREATE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
REWRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False)

# name, function, annotations: the description of each tool is the docstring of its function.
TOOLS = (
    ("environment", agent_api.environment, READ),
    ("catalog", agent_api.catalog, READ),
    ("catalog_module", agent_api.catalog_module, READ),
    ("create_project", agent_api.create_project, CREATE),
    ("add_module", agent_api.add_module, CREATE),
    ("project_status", agent_api.project_status, READ),
    ("rtl_of_block", agent_api.rtl_of_block, READ),
    ("draw_chain", agent_api.draw_chain, CREATE),
    ("update_project", agent_api.update_project, REWRITE),
    ("synthesis_add", agent_api.synthesis_add, CREATE),
    ("synthesis_status", agent_api.synthesis_status, READ),
    ("synthesis_command", agent_api.synthesis_command, READ),
    ("synthesis_report", agent_api.synthesis_report, READ),
)


def build_server():
    options = {"version": __version__} if "version" in inspect.signature(_Server).parameters else {}
    server = _Server(name="hulotte", instructions=agent_api.METHOD, **options)
    structured = {"structured_output": True} if "structured_output" in inspect.signature(server.tool).parameters else {}
    for name, function, annotations in TOOLS:
        server.tool(name=name, description=function.__doc__, annotations=annotations, **structured)(function)

    @server.resource("hulotte://method", name="method", description="How to work on a Hulotte project",
                     mime_type="text/markdown")
    def method() -> str:
        return agent_api.METHOD

    return server


def main() -> int:
    build_server().run("stdio")
    return 0
