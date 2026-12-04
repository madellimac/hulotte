# Use with coding agents

Hulotte serves coding agents (Claude Code, GitHub Copilot, Cursor...) in three ways:

- an **MCP server**, `hulotte mcp`: the operations of Hulotte as tools that return structured data;
- a **Claude Code plugin**: that server, plus a skill with the method to follow;
- an **`AGENTS.md`** in every generated project, read by most agents.

With them, an agent asked to *"add a decoder that reads 16 LLRs of 6 bits per cycle"* creates the block with the
right interface, wires it next to its reference, runs the check, and tells you whether the RTL may be
synthesized, without guessing the file layout or the protocol.

## Install

=== "Claude Code (plugin)"

    ```sh
    pip install "hulotte[mcp] @ git+https://github.com/madellimac/hulotte.git@dev"
    ```

    Then, in Claude Code:

    ```text
    /plugin marketplace add madellimac/hulotte#dev
    /plugin install hulotte@hulotte
    ```

    The plugin starts `hulotte mcp` and loads the `hulotte` skill when you work on a Hulotte project.

=== "Claude Code (server only)"

    ```sh
    pip install "hulotte[mcp] @ git+https://github.com/madellimac/hulotte.git@dev"
    claude mcp add --transport stdio --scope user hulotte -- hulotte mcp
    ```

=== "VS Code (Copilot)"

    `.vscode/mcp.json` in your workspace:

    ```json
    {
      "servers": {
        "hulotte": { "type": "stdio", "command": "hulotte", "args": ["mcp"] }
      }
    }
    ```

=== "Cursor"

    `.cursor/mcp.json` in the project, or `~/.cursor/mcp.json`:

    ```json
    {
      "mcpServers": {
        "hulotte": { "command": "hulotte", "args": ["mcp"] }
      }
    }
    ```

`hulotte` must be on the `PATH` of the agent (activate the environment where it is installed, or give the full
path of the command). The `mcp` extra installs the MCP Python SDK.

## Tools

| Tool | Does | Writes |
|---|---|---|
| `environment` | Hulotte version, build tools, Verilator, Graphviz, Odatix, installed StreamPU and AFF3CT | |
| `catalog`, `catalog_module` | StreamPU and AFF3CT modules: arguments, tasks, sockets, C++ to use them | |
| `create_project` | a new project, with the commands to build it | yes |
| `add_module` | a custom, Verilator or cfunction module, and the C++ to add to `main.cpp` (`dry_run` to preview) | yes |
| `project_status` | modules, build, files Hulotte owns, check of each block | |
| `rtl_of_block` | the SystemVerilog of a block and the interface its adapter expects | |
| `draw_chain` | the chain of a built project: tasks, sockets, bindings, and a drawing | drawing |
| `update_project` | files that differ from the current templates; `apply` rewrites them | with `apply` |
| `synthesis_add` | the Odatix workspace of a block | yes |
| `synthesis_status` | verified, `MODIFIED` or never verified, per block | |
| `synthesis_command` | the command to synthesize checked blocks | |
| `synthesis_report` | Fmax, area, latency in ns and throughput, with their provenance | |

Two operations are deliberately missing: installing StreamPU or AFF3CT, and running a synthesis. They take
minutes to hours; the server returns the command (`environment`, `synthesis_command`) and leaves the decision
to you. Building and running the project go through the agent's shell, as for you. Nothing is overwritten
without `force`, and `src/main.cpp` is never modified: the agent edits it like any source file, under your
eyes.

The server also gives its instructions (the method below) to the agent when it connects, and serves them as the
resource `hulotte://method`.

## The method

The skill and `AGENTS.md` teach the agent the rules of a Hulotte project:

1. `src/main.cpp`, `src/hw/*.sv` and custom modules belong to you; `CMakeLists.txt`, the adapters and
   `AGENTS.md` belong to Hulotte and are only rewritten by `hulotte update`.
2. Modules are added with Hulotte, then wired by hand; an input socket has one producer.
3. A hardware block follows the Ready/Valid protocol of its adapter (lanes, `in_last`, output always ready).
4. Every hardware block has a software reference and a comparator; `mark_verified()` is called only when the
   test passes, and only verified RTL is synthesized.

## AGENTS.md

Every new project contains an `AGENTS.md` with its layout, these rules and the usual commands. Agents that read
`AGENTS.md` (Copilot, Cursor, Codex, and Claude Code when there is no `CLAUDE.md`) follow it without any
installation. If your project has a `CLAUDE.md`, add the line `@AGENTS.md` to it. Projects created before get it
with `hulotte update`.
