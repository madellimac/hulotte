"""`hulotte graph`: draw the StreamPU chain of a project.

The generated `main.cpp` writes the chain with `Sequence::export_dot()` and stops when `HULOTTE_GRAPH` names a
file. StreamPU's DOT is meant for debugging (addresses, status sockets, execution order); this module reads it
back and draws one box per task, its input sockets on the left and its output sockets on the right, with the
hardware blocks of the project highlighted.
"""

from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

GRAPH_ENV = "HULOTTE_GRAPH"
FORMATS = ("svg", "png", "pdf", "dot")

# Colours of the Hulotte logo: teal ink, coral accent.
INK = "#0E4F56"
SOFTWARE_FILL = "#E1EAE7"
HARDWARE_FILL = "#FBE3DA"
HARDWARE_INK = "#C2462A"
C_FILL = "#ECE6F3"
C_INK = "#5B3F8C"

MAIN_SNIPPET = """\
    // hulotte graph: write the chain as Graphviz DOT and stop, without running it.
    if (const char* graph_path = std::getenv("HULOTTE_GRAPH"))
    {
        std::ofstream graph_file(graph_path);
        sequence.export_dot(graph_file);
        return graph_file ? 0 : 1;
    }"""

_SUBGRAPH = re.compile(r'^\s*subgraph\s+"([^"]*)"\s*\{\s*$')
_NODE = re.compile(r'^\s*"([^"]+)"\[label="(in|out|fwd)\[\d+\]:([^"]*)"')
_LABEL = re.compile(r'^\s*label="(.*)";\s*$')
_EDGE = re.compile(r'^\s*"([^"]+)"\s*->\s*"([^"]+)"')
_TASK_LABEL = re.compile(r"^(\S+) \(id = \d+\)$")


@dataclass
class Task:
    name: str = ""
    inputs: list = field(default_factory=list)      # [(node id, socket name)]
    outputs: list = field(default_factory=list)


@dataclass
class Module:
    name: str = ""
    tasks: list = field(default_factory=list)


def parse_streampu_dot(text: str) -> tuple[list[Module], list[tuple[str, str]]]:
    """Modules, their tasks and sockets, and the socket bindings of a DOT written by Sequence::export_dot()."""
    modules: list[Module] = []
    edges: list[tuple[str, str]] = []
    stack: list[dict] = []          # open subgraphs: {"task": Task, "module": Module, "label": str}
    for line in text.splitlines():
        if _SUBGRAPH.match(line):
            stack.append({"task": Task(), "module": Module(), "label": ""})
            continue
        if line.strip() == "}" and stack:
            frame = stack.pop()
            task_match = _TASK_LABEL.match(frame["label"])
            if task_match:
                frame["task"].name = task_match.group(1)
                owner = next((f for f in reversed(stack)), None)
                if owner is not None:
                    owner["module"].tasks.append(frame["task"])
            elif "exec order" in frame["label"]:
                frame["module"].name = frame["label"].split("\\n")[0]
                modules.append(frame["module"])
            continue
        node = _NODE.match(line)
        if node and stack:
            node_id, kind, socket = node.groups()
            task = stack[-1]["task"]
            if socket == "status":
                continue
            if kind in ("in", "fwd"):
                task.inputs.append((node_id, socket))
            if kind in ("out", "fwd"):
                task.outputs.append((node_id, socket))
            continue
        label = _LABEL.match(line)
        if label and stack:
            stack[-1]["label"] = label.group(1)
            continue
        edge = _EDGE.match(line)
        if edge:
            edges.append(edge.groups())
    return modules, edges


def _cell(text: str, port: str, rowspan: int) -> str:
    span = f' rowspan="{rowspan}"' if rowspan > 1 else ""
    return (f'<td port="{port}"{span} bgcolor="white" cellpadding="3">'
            f'<font point-size="10">{html.escape(text)}</font></td>')


def _task_label(title: str, subtitle: str, task: Task, fill: str, ink: str) -> str:
    rows = max(len(task.inputs), len(task.outputs), 1)
    lines = []
    for row in range(rows):
        cells = []
        if row < len(task.inputs):
            last = row == len(task.inputs) - 1
            cells.append(_cell(task.inputs[row][1], f"i{row}", rows - row if last else 1))
        if row == 0:
            sub = f'<br/><font point-size="9" color="{ink}">{html.escape(subtitle)}</font>' if subtitle else ""
            cells.append(f'<td rowspan="{rows}" bgcolor="{fill}" cellpadding="6">'
                         f'<font color="{ink}"><b>{html.escape(title)}</b></font>{sub}</td>')
        if row < len(task.outputs):
            last = row == len(task.outputs) - 1
            cells.append(_cell(task.outputs[row][1], f"o{row}", rows - row if last else 1))
        lines.append("<tr>" + "".join(cells) + "</tr>")
    return ('<<table border="1" cellborder="1" cellspacing="0" color="' + ink + '">' + "".join(lines) + "</table>>")


def render_chain_dot(modules: list[Module], edges: list[tuple[str, str]],
                     hardware: frozenset = frozenset(), c_modules: frozenset = frozenset()) -> str:
    """A left-to-right Graphviz drawing of the chain; hardware blocks and C modules are highlighted."""
    ports: dict[str, str] = {}
    out = ["digraph chain {",
           '  graph [rankdir=LR, fontname="Helvetica", nodesep=0.35, ranksep=0.6, bgcolor="transparent"];',
           '  node [shape=plain, fontname="Helvetica"];',
           f'  edge [color="{INK}", arrowsize=0.7, penwidth=1.2];']
    counter = 0
    for module in modules:
        if module.name in hardware:
            fill, ink, kind = HARDWARE_FILL, HARDWARE_INK, "Verilator"
        elif module.name in c_modules:
            fill, ink, kind = C_FILL, C_INK, "C code"
        else:
            fill, ink, kind = SOFTWARE_FILL, INK, ""
        grouped = len(module.tasks) > 1
        if grouped:
            out.append(f'  subgraph "cluster_{counter}" {{ label="{module.name}"; color="{ink}"; '
                       f'fontcolor="{ink}"; style=rounded;')
        for task in module.tasks:
            node = f"t{counter}"
            counter += 1
            for index, (node_id, _) in enumerate(task.inputs):
                ports[f"in:{node_id}"] = f'{node}:i{index}:w'
            for index, (node_id, _) in enumerate(task.outputs):
                ports[f"out:{node_id}"] = f'{node}:o{index}:e'
            title = task.name if grouped else module.name
            subtitle = " / ".join(part for part in (kind, "" if grouped else task.name) if part)
            out.append(f"  {node} [label={_task_label(title, subtitle, task, fill, ink)}];")
        if grouped:
            out.append("  }")
    for source, target in edges:
        if f"out:{source}" in ports and f"in:{target}" in ports:
            out.append(f'  {ports[f"out:{source}"]} -> {ports[f"in:{target}"]};')
    out.append("}")
    return "\n".join(out) + "\n"


def project_modules(project_dir: Path) -> tuple[frozenset, frozenset]:
    """Names of the Verilator blocks and of the cfunction modules of a project."""
    hardware = frozenset(path.stem for path in (project_dir / "src/hw").glob("*.sv"))
    c_modules = set()
    for header in (project_dir / "src/custom").glob("*.hpp"):
        if f'"{header.stem.lower()}_api.h"' in header.read_text(encoding="utf-8", errors="replace"):
            c_modules.add(header.stem)
    return hardware, frozenset(c_modules)


def executable_path(project_dir: Path, build_dir: Path) -> Path:
    cmake = (project_dir / "CMakeLists.txt").read_text(encoding="utf-8")
    match = re.search(r"^add_executable\(([A-Za-z_][A-Za-z0-9_]*)", cmake, re.M)
    if not match:
        raise ValueError("CMakeLists.txt: cannot read the executable name (add_executable(...))")
    return build_dir / match.group(1)


def export_streampu_dot(executable: Path, project_dir: Path) -> str:
    """Run the executable with HULOTTE_GRAPH set and return the DOT it wrote."""
    if not executable.is_file():
        raise ValueError(f"{executable} does not exist: build the project first (cmake --build build)")
    with tempfile.TemporaryDirectory() as directory:
        dot_path = Path(directory) / "chain.dot"
        environment = dict(os.environ, **{GRAPH_ENV: str(dot_path)})
        try:
            result = subprocess.run([str(executable)], cwd=project_dir, env=environment, capture_output=True,
                                    text=True, timeout=120)
        except subprocess.TimeoutExpired:
            raise ValueError(f"{executable.name} ran for 2 minutes without writing the graph: "
                             f"src/main.cpp must stop after export_dot() when {GRAPH_ENV} is set") from None
        if not dot_path.is_file() or not dot_path.stat().st_size:
            detail = f" (exit code {result.returncode})" if result.returncode else ""
            raise ValueError(f"{executable.name} did not write the graph{detail}. Add these lines to src/main.cpp, "
                             f"after the Sequence is built (with #include <cstdlib> and <fstream>), then rebuild:\n"
                             f"{MAIN_SNIPPET}")
        return dot_path.read_text(encoding="utf-8")


def draw_graph(project_dir: Path, output: Path, build_dir: Path, raw: bool = False) -> Path:
    """Write the chain of a built project to output (.svg, .png, .pdf or .dot). Returns the file written."""
    text = export_streampu_dot(executable_path(project_dir, build_dir), project_dir)
    if not raw:
        modules, edges = parse_streampu_dot(text)
        if not modules:
            raise ValueError("no StreamPU module found in the exported graph")
        text = render_chain_dot(modules, edges, *project_modules(project_dir))
    output.parent.mkdir(parents=True, exist_ok=True)
    file_format = output.suffix.lstrip(".").lower()
    if file_format == "dot":
        output.write_text(text, encoding="utf-8")
        return output
    dot = shutil.which("dot")
    if dot is None:
        fallback = output.with_suffix(".dot")
        fallback.write_text(text, encoding="utf-8")
        raise ValueError(f"Graphviz is not installed (no 'dot' command): wrote {fallback} instead; "
                         f"install Graphviz to get .{file_format} output")
    subprocess.run([dot, f"-T{file_format}", "-o", str(output)], input=text, text=True, check=True,
                   capture_output=True)
    return output
