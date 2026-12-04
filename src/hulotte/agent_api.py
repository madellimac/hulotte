"""Hulotte for agents: the operations of the command line, returning JSON-ready data instead of printing.

The MCP server (`hulotte mcp`, mcp_server.py) exposes these functions as tools; they do not depend on MCP and
are tested on their own. Two rules hold everywhere, as in the command line:

- nothing is overwritten: a file that exists is refused, except where `force` says otherwise;
- nothing long runs here: no dependency installation and no synthesis. `synthesis_command` returns the Odatix
  command for a person to run; building and running the project stay with the agent's shell.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

from . import __version__
from . import cli
from . import graph as chain_graph

# Rules given to agents by the MCP server and the skill, so that they follow the same method as people.
METHOD = """\
Hulotte generates C++17/CMake projects for StreamPU (and AFF3CT) in which SystemVerilog blocks, simulated by
Verilator, run inside the software processing chain that tests them. Method:

1. src/main.cpp holds the chain and belongs to the user: Hulotte never edits it. After adding a module, insert
   the include, the instance and the socket bindings given in `integration`, replacing the bindings of the path
   the module takes. Never bind two producers to the same input socket.
2. Files Hulotte owns (CMakeLists.txt, adapters src/custom/<Block>.hpp/.cpp of Verilator and cfunction modules,
   AGENTS.md) are rewritten by `update_project`: do not edit them by hand. Edit src/hw/<Block>.sv, custom
   modules and C implementations instead.
3. A hardware block uses a Ready/Valid stream: lane i of a beat occupies bits [i*WIDTH +: WIDTH], in_last is
   high on the last input beat of a frame, the output side is always ready (no back-pressure), outputs come out
   in frame order. Keep the module header as generated (Odatix substitutes its parameters).
4. Every hardware block has a software reference in the chain, and a comparator checks the outputs. When the
   test passes, the program calls <block>.mark_verified("<test>") (and record_cycle_point() per operating
   condition before): only then is the RTL allowed to be synthesized.
5. Build and run with: cmake -S <project> -B <project>/build -DSTREAMPU_ROOT=<path>; cmake --build
   <project>/build; then run the executable or ctest. Hulotte does not build or run for you.
6. Synthesis and dependency installation are long jobs: give the person the command (synthesis_command,
   `hulotte deps install`) instead of running it without their agreement.
"""


def _project(project_dir: str) -> Path:
    return cli.validate_project_directory(Path(project_dir))


def _relative(project_dir: Path, paths) -> list[str]:
    return [str(Path(path).resolve().relative_to(project_dir)) for path in paths]


def _tool(name: str, version_argument: str = "--version") -> dict[str, Any]:
    path = shutil.which(name)
    if path is None:
        return {"available": False}
    try:
        output = subprocess.run([path, version_argument], capture_output=True, text=True, timeout=30)
        version = (output.stdout or output.stderr).strip().splitlines()[0] if (output.stdout or output.stderr) else ""
    except (OSError, subprocess.TimeoutExpired):
        version = ""
    return {"available": True, "path": path, "version": version}


def environment() -> dict[str, Any]:
    """Version of Hulotte, build tools, and the StreamPU and AFF3CT installed by `hulotte deps install`."""
    home = cli.hulotte_home()
    libraries = {}
    for name, root, is_built, revision in (
            ("streampu", cli.stream_pu_path(home), cli.stream_pu_is_built, cli.STREAMPU_REVISION),
            ("aff3ct", cli.aff3ct_path(home), cli.aff3ct_is_built, cli.AFF3CT_REVISION)):
        entry = {"path": str(root), "built": is_built(root), "expected_revision": revision}
        if entry["built"]:
            try:
                entry["revision"] = cli.checkout_revision(root)
            except RuntimeError:
                entry["revision"] = None
            entry["cmake_option"] = f"-D{'STREAMPU' if name == 'streampu' else 'AFF3CT'}_ROOT={root}"
        libraries[name] = entry
    cmake = cli.cmake_version()
    return {
        "hulotte_version": __version__,
        "tools": {
            "cmake": {"available": cmake is not None, "version": ".".join(map(str, cmake)) if cmake else None,
                      "sufficient": cmake is not None and cmake >= (3, 20, 0)},
            "cxx_compiler": cli.available_compiler(),
            "git": shutil.which("git"),
            "verilator": _tool("verilator"),
            "graphviz_dot": _tool("dot", "-V"),
            "odatix": cli.odatix_doctor_line(),
        },
        "libraries": libraries,
        "missing": cli.missing_install_tools(),
        "install_hint": None if any(entry["built"] for entry in libraries.values())
        else "hulotte deps install --library streampu (or aff3ct): a long build, to run with the user's agreement",
    }


def catalog(library: Optional[str] = None) -> list[dict[str, Any]]:
    """Existing StreamPU and AFF3CT modules described by the catalog: library, id and summary."""
    libraries = [library] if library else list(cli.CATALOG_LIBRARIES)
    for name in libraries:
        if name not in cli.CATALOG_LIBRARIES:
            raise ValueError(f"Unknown library: {name} (one of {', '.join(cli.CATALOG_LIBRARIES)})")
    return [{"library": name, "id": entry["id"], "summary": entry["summary"]}
            for name in libraries for entry in cli.load_catalog(name)["modules"]]


def catalog_module(library: str, module_id: str, project_dir: Optional[str] = None) -> dict[str, Any]:
    """Full description of a catalog module (arguments, tasks, sockets, notes) and the C++ to use it."""
    if library not in cli.CATALOG_LIBRARIES:
        raise ValueError(f"Unknown library: {library} (one of {', '.join(cli.CATALOG_LIBRARIES)})")
    entry = cli.catalog_entry(library, module_id)
    if project_dir:
        cli.check_project_library_support(_project(project_dir), library)
    return {"library": library, "module": entry, "integration": cli.preview_catalog_module(library, entry)}


def create_project(project_dir: str) -> dict[str, Any]:
    """Create a project: StreamPU source, example module and comparator, CMake and a CTest smoke test."""
    path = cli.create_project(Path(project_dir))
    name = cli.executable_target_name(cli.project_target_name(path))
    files = sorted(str(p.relative_to(path)) for p in path.rglob("*") if p.is_file())
    root = cli.stream_pu_path(cli.hulotte_home())
    return {
        "project_dir": str(path),
        "executable": name,
        "files": files,
        "next_steps": [f"cmake -S {path} -B {path}/build -DSTREAMPU_ROOT={root}",
                       f"cmake --build {path}/build", f"ctest --test-dir {path}/build --output-on-failure"],
    }


def add_module(project_dir: str, name: str, module_type: str = "custom", in_type: Optional[str] = None,
               out_type: Optional[str] = None, in_width: Optional[int] = None, in_lanes: Optional[int] = None,
               out_width: Optional[int] = None, out_lanes: Optional[int] = None, out_unsigned: bool = False,
               dry_run: bool = False) -> dict[str, Any]:
    """Create a custom C++, Verilator or cfunction module; returns its files and the C++ to add to main.cpp."""
    project = _project(project_dir)
    if module_type not in ("custom", "verilator", "cfunction"):
        raise ValueError("module_type must be custom, verilator or cfunction (use catalog_module for StreamPU and "
                         "AFF3CT modules)")
    options = {"in_type": in_type, "out_type": out_type, "in_width": in_width, "in_lanes": in_lanes,
               "out_width": out_width, "out_lanes": out_lanes, "out_unsigned": True if out_unsigned else None}
    rejected = [key for key, value in options.items()
                if value is not None and module_type != "verilator" and key not in cli.CFUNCTION_INTERFACE_OPTIONS]
    if rejected:
        raise ValueError(", ".join(rejected) + " only apply to verilator modules")
    cli.validate_module_name(name, module_type)
    if module_type == "custom":
        files = cli.custom_module_files(name, in_type, out_type)
        integration = cli.preview_custom_module(project, name, in_type, out_type)
    elif module_type == "cfunction":
        cli.check_project_c_support(project)
        files = cli.cfunction_module_files(name, in_type, out_type)
        integration = cli.preview_cfunction_module(project, name, in_type, out_type)
    else:
        interface = cli.stream_interface(**options)
        files = cli.verilator_module_files(name, interface)
        integration = cli.preview_verilator_module(project, name, interface)
    cli.check_output_paths(project, files)
    if not dry_run:
        cli.write_project_files(project, files)
        if module_type != "custom":
            cli.record_generated_files(project, cli.generated_subset(files))
    return {"project_dir": str(project), "module": name, "type": module_type, "files": sorted(files),
            "written": not dry_run, "integration": integration,
            "reminder": "main.cpp was not modified: insert the include, instance and bindings of `integration`."}


def _modules(project: Path) -> dict[str, Any]:
    custom_dir, hw_dir = project / "src/custom", project / "src/hw"
    hardware = sorted(p.stem for p in hw_dir.glob("*.sv")) if hw_dir.is_dir() else []
    headers = sorted(custom_dir.glob("*.hpp")) if custom_dir.is_dir() else []
    c_modules = [h.stem for h in headers if f'"{cli.module_instance_name(h.stem)}_api.h"' in h.read_text(encoding="utf-8")]
    others = [h.stem for h in headers if h.stem not in hardware and h.stem not in c_modules]
    return {"verilator": hardware, "cfunction": c_modules, "other_cpp": others}


def project_status(project_dir: str) -> dict[str, Any]:
    """Modules of a project, whether its executable is built, files Hulotte owns, and the check of each block."""
    project = _project(project_dir)
    executable = chain_graph.executable_path(project, project / "build")
    states, rtl_sha256 = cli.synth_block_states(project)
    return {
        "project_dir": str(project),
        "executable": str(executable),
        "built": executable.is_file(),
        "modules": _modules(project),
        "generated_files": [{"path": name, "state": state} for name, state, _, _ in cli.plan_update(project)],
        "blocks": [{"block": block, "check": state, "details": details} for block, (state, details) in states.items()],
        "rtl_sha256": rtl_sha256,
        "synthesis_workspace": (project / "synth/odatix.yml").is_file(),
    }


def update_project(project_dir: str, apply: bool = False, force: bool = False) -> dict[str, Any]:
    """Compare the files Hulotte owns with the current templates; with apply, rewrite them (.orig copies kept)."""
    project = _project(project_dir)
    plan = cli.plan_update(project)
    result = {"project_dir": str(project), "files": [{"path": n, "state": s} for n, s, _, _ in plan],
              "diff": cli.describe_update(plan, show_all_diffs=True)}
    if apply:
        written, skipped = cli.apply_update(project, plan, force)
        result.update({"written": written, "skipped_edited_by_hand": skipped,
                       "next_step": "configure again from an empty build directory"})
    return result


def draw_chain(project_dir: str, output: Optional[str] = None) -> dict[str, Any]:
    """Run the built executable to export its chain; return the chain as text and write a drawing (SVG...)."""
    project = _project(project_dir)
    text = chain_graph.export_streampu_dot(chain_graph.executable_path(project, project / "build"), project)
    modules, edges = chain_graph.parse_streampu_dot(text)
    if not modules:
        raise ValueError("no StreamPU module found in the exported graph")
    hardware, c_modules = chain_graph.project_modules(project)
    ports = {}
    tasks = []
    for module in modules:
        kind = "verilator" if module.name in hardware else "cfunction" if module.name in c_modules else "software"
        for task in module.tasks:
            name = f"{module.name}.{task.name}"
            tasks.append({"module": module.name, "task": task.name, "kind": kind,
                          "inputs": [socket for _, socket in task.inputs],
                          "outputs": [socket for _, socket in task.outputs]})
            ports.update({node: f"{name}::{socket}" for node, socket in task.inputs + task.outputs})
    bindings = [{"from": ports[a], "to": ports[b]} for a, b in edges if a in ports and b in ports]
    result = {"tasks": tasks, "bindings": bindings}
    if output is not None:
        result["drawing"] = str(chain_graph.draw_graph(project, Path(output).resolve(), project / "build"))
    return result


def synthesis_add(project_dir: str, block: str, tool: str = cli.SYNTH_TOOLS[0],
                  target: str = cli.DEFAULT_SYNTH_TARGET, wrap_io: bool = True, force: bool = False,
                  dry_run: bool = False) -> dict[str, Any]:
    """Prepare the Odatix workspace of a Verilator block under synth/."""
    project = _project(project_dir)
    files, preview = cli.plan_synth_add(project, block, tool, target, wrap_io, force)
    if not dry_run:
        cli.write_synth_files(project, files)
    return {"project_dir": str(project), "block": block, "files": sorted(files), "written": not dry_run,
            "preview": preview}


def synthesis_status(project_dir: str) -> dict[str, Any]:
    """For each Verilator block: verified (the RTL the simulation checked), MODIFIED or never verified."""
    project = _project(project_dir)
    states, rtl_sha256 = cli.synth_block_states(project)
    blocks = [{"block": block, "check": state, "details": details} for block, (state, details) in states.items()]
    return {"blocks": blocks, "all_verified": all(b["check"] == "verified" for b in blocks), "rtl_sha256": rtl_sha256}


def synthesis_command(project_dir: str, blocks: Optional[list] = None, frequencies: Optional[list] = None,
                      fmax: bool = False, synth_only: bool = False, targets: Optional[list] = None) -> dict[str, Any]:
    """The command that synthesizes checked blocks, for a person to run (synthesis takes minutes to hours)."""
    project = _project(project_dir)
    if any(frequency <= 0 for frequency in frequencies or []):
        raise ValueError("frequencies must be positive")
    names, states, _, tool = cli.plan_synth_run(project, blocks)
    arguments = [f"--name {name}" for name in (blocks or [])] + [f"--freq {f:g}" for f in frequencies or []]
    arguments += ["--fmax"] if fmax else []
    arguments += ["--synth-only"] if synth_only else []
    arguments += [f"--target {t}" for t in targets or []]
    odatix = cli.synth_run_command("odatix", tool, names, frequencies, fmax, synth_only, targets)
    return {"blocks": states,
            "command": " ".join(["hulotte synth run", str(project), *arguments]),
            "odatix_command": " ".join(odatix), "odatix_working_directory": str(project / "synth"),
            "then": f"hulotte synth report {project}"}


def synthesis_report(project_dir: str) -> dict[str, Any]:
    """Cycles of the simulation check combined with the Odatix results: Fmax, area, latency in ns, throughput."""
    report = cli.synth_report(_project(project_dir))
    report["result_states"] = cli.SYNTH_RESULT_STATES
    return report


def rtl_of_block(project_dir: str, block: str) -> dict[str, Any]:
    """The SystemVerilog of a block and the interface its adapter expects (widths, lanes, types)."""
    project = _project(project_dir)
    cli.validate_module_name(block, "verilator")
    rtl = project / f"src/hw/{block}.sv"
    if not rtl.is_file():
        raise ValueError(f"Hardware block not found: src/hw/{block}.sv")
    header = (project / f"src/custom/{block}.hpp").read_text(encoding="utf-8")
    types = dict(re.findall(r"using\s+(in_t|out_t)\s*=\s*([A-Za-z0-9_]+)\s*;", header))
    return {"block": block, "rtl_path": str(rtl), "rtl": rtl.read_text(encoding="utf-8"),
            "interface": {**cli.read_verilator_interface(project, block), **types}}
