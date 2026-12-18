#!/usr/bin/env python3
"""Run offline mock demos or explicitly configured real synthesis experiments."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import textwrap
import time
from datetime import datetime, timezone
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
SCHEMA_VERSION = 1
CASE_SCHEMA_VERSION = 2


class ReplayError(Exception):
    pass


class ReplayDisplay:
    """Small terminal player; presentation never supplies or changes tool results."""

    def __init__(self, delay: float = 0.5, step: bool = False):
        self.delay = delay
        self.step = step
        self.terminal = sys.stdout.isatty() and os.environ.get("TERM") != "dumb"
        self.color = self.terminal and "NO_COLOR" not in os.environ
        self.case_id = ""
        self.total = 0
        self.index = 0
        self.reply = ""
        self.details: list[str] = []

    @staticmethod
    def clean(value: str) -> str:
        return "".join(c if c.isprintable() or c in "\n\t" else "?" for c in str(value))

    def start(self, manifest: dict, total: int, output: Path) -> None:
        self.case_id = manifest["case_id"]
        self.total = total
        self.index = 0
        self.output = output
        self.reply = manifest["description"]
        self.details = ["Prepared a fresh source copy: target callbacks and SQL registration removed.",
                        "Original / missing / edited source snapshots and removal.patch are saved."]
        self.draw("READY")
        self.wait()

    def wait(self) -> None:
        if self.step:
            input("> ")
        elif self.delay:
            time.sleep(self.delay)

    def turn(self, step: dict, before: dict[str, bytes], source: Path) -> None:
        self.index = step["turn"]
        self.reply = step["content"]
        self.details = []
        for call, result in zip(step["tool_calls"], step["tool_results"]):
            arguments = call.get("arguments", {})
            self.details.append(f"TOOL  {arguments.get('command', call['name'])}  {arguments.get('path', '')}")
            if not result["success"]:
                self.details.append("ERROR " + result["error"])
            elif arguments.get("command") == "view":
                self.details.extend(result["output"].splitlines())
            else:
                self.details.append(result["output"])
        # Use actual before/after bytes, not the requested replacement text.
        for name, original in before.items():
            current = (source / name).read_bytes()
            if current != original:
                self.details.extend(line.rstrip("\n") for line in difflib.unified_diff(
                    original.decode("utf-8").splitlines(keepends=True),
                    current.decode("utf-8").splitlines(keepends=True),
                    fromfile=f"a/{name}", tofile=f"b/{name}", n=1,
                ))
        if not self.details:
            self.details = ["No tool calls in this turn."]
        self.draw("FAILED" if any(not r["success"] for r in step["tool_results"]) else "RUNNING")

    def finish(self, result: dict) -> None:
        status = "STOPPED" if result.get("interrupted") else "COMPLETE" if result["success"] else "FAILED"
        self.reply = ("Editing completed; source hashes match the reference."
                      if result["success"] else result["error"] or "Replay failed.")
        self.details = [f"Patch: {'generated' if result['patch_nonempty'] else 'empty'}",
                        f"Result: {self.output / 'result.json'}",
                        f"Report: {self.output / 'report.html'}"]
        self.draw(status)

    def draw(self, status: str) -> None:
        size = shutil.get_terminal_size(fallback=(100, 32))
        width = max(24, min(size.columns - 2, 130))
        ratio = self.index / self.total if self.total else 0
        progress = "#" * int(ratio * 20) + "-" * (20 - int(ratio * 20))
        lines = ["OpenCook | EDIT REPLAY", f"{self.case_id}  [{progress}] {self.index}/{self.total}  {status}",
                 "Scripted replies | Real edits | Build / SQL: SKIPPED", "-" * width,
                 "REPLY"]
        reply = textwrap.wrap(self.clean(self.reply), width) or [""]
        lines.extend(reply[:3])
        if len(reply) > 3:
            lines.append("... full text in trajectory.json")
        lines.extend(["-" * width, "TOOLS / SOURCE"])
        details = [part for line in self.details for part in
                   (textwrap.wrap(self.clean(line).expandtabs(4), width,
                                  replace_whitespace=False, drop_whitespace=False) or [""])]
        budget = max(3, size.lines - len(lines) - 4) if self.terminal else 24
        if len(details) > budget:
            head = max(1, (budget - 1) * 2 // 3)
            details = details[:head] + ["... full details in trajectory.json / implementation.patch"] + details[-(budget - head - 1):]
        lines.extend(details)
        controls = ("Artifacts saved | Build / SQL validation skipped" if status in ("COMPLETE", "FAILED", "STOPPED")
                    else "Enter: next turn | Ctrl+C: stop" if self.step
                    else f"Auto playback | Delay: {self.delay:g}s | Ctrl+C: stop")
        lines.extend(["-" * width, controls])
        if self.terminal:
            print("\033[2J\033[H", end="")
        for line in lines:
            line = self.clean(line)
            code = "32" if line.startswith("+") else "31" if line.startswith(("-", "ERROR")) else "36" if line.startswith("OpenCook") else None
            print(f"\033[{code}m{line}\033[0m" if self.color and code else line)
        sys.stdout.flush()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def relative_path(value: str) -> Path:
    """Use portable relative paths, rejecting traversal and Windows drive syntax."""
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ReplayError(f"Invalid relative path: {value!r}")
    parts = value.split("/")
    if any(part in ("", ".", "..", ".git") for part in parts):
        raise ReplayError(f"Unsafe relative path: {value!r}")
    if PurePosixPath(value).is_absolute():
        raise ReplayError(f"Absolute path rejected: {value}")
    return Path(*parts)


def inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def no_symlinks(path: Path) -> None:
    for candidate in (path, *path.parents):
        if candidate.is_symlink():
            raise ReplayError(f"Symlink path rejected: {candidate}")


def new_output(path: Path, cases_root: Path) -> Path:
    path = path.absolute()
    no_symlinks(path)
    path = path.resolve()
    if inside(path, cases_root.resolve()) or ".git" in path.parts:
        raise ReplayError("Output must not be inside case fixtures or Git metadata")
    if path.exists():
        raise ReplayError(f"Output already exists; choose a new directory: {path}")
    return path


def load_case(case_id: str, cases_root: Path) -> tuple[dict, dict, dict[str, bytes]]:
    relative_path(case_id)
    if "/" in case_id:
        raise ReplayError("Case ID must be a single directory name")
    case_dir = cases_root / case_id
    no_symlinks(case_dir)
    no_symlinks(case_dir / "manifest.json")
    no_symlinks(case_dir / "replay.json")
    manifest = read_json(case_dir / "manifest.json")
    if manifest["schema_version"] != CASE_SCHEMA_VERSION or manifest["case_id"] != case_id:
        raise ReplayError("Case manifest version or ID mismatch")
    raw_replay = (case_dir / "replay.json").read_bytes()
    if sha256(raw_replay) != manifest["replay_sha256"]:
        raise ReplayError("Replay checksum mismatch")
    replay = json.loads(raw_replay.decode("utf-8"))
    if replay["schema_version"] != SCHEMA_VERSION or replay["kind"] != "scripted":
        raise ReplayError("Unsupported replay format")
    initial = {}
    if not manifest["files"] or not replay["turns"]:
        raise ReplayError("Case must contain files and replay turns")
    for name, hashes in manifest["files"].items():
        relative_path(name)
        path = cases_root / relative_path(hashes["source"])
        no_symlinks(path)
        original = path.read_bytes()
        if sha256(original) != hashes["original_sha256"]:
            raise ReplayError(f"Original source checksum mismatch: {name}")
        data = remove_implementation(original, hashes["removals"])
        if sha256(data) != hashes["initial_sha256"]:
            raise ReplayError(f"Initial source checksum mismatch: {name}")
        initial[name] = data
    return manifest, replay, initial


def remove_implementation(original: bytes, removals: list[dict]) -> bytes:
    """Remove only independently declared, checksum-verified source ranges."""
    lines = original.splitlines(keepends=True)
    parts = []
    cursor = 0
    if not removals:
        raise ReplayError("No source removals declared")
    for removal in removals:
        start, end = removal["start_line"], removal["end_line"]
        if (type(start) is not int or type(end) is not int
                or not cursor < start <= end <= len(lines)):
            raise ReplayError("Invalid or overlapping source removal ranges")
        block = b"".join(lines[start - 1:end])
        if sha256(block) != removal["removed_sha256"]:
            raise ReplayError("Source removal block checksum mismatch")
        replacement = removal["replacement"]
        if not isinstance(replacement, str):
            raise ReplayError("Invalid source removal placeholder")
        parts.extend((b"".join(lines[cursor:start - 1]), replacement.encode("utf-8")))
        cursor = end
    parts.append(b"".join(lines[cursor:]))
    return b"".join(parts)


def prepare_output(output: Path, cases_root: Path, manifest: dict,
                   initial: dict[str, bytes]) -> dict:
    """Copy pristine inputs, delete target code in the copy, and save evidence."""
    originals = {}
    prepared = {}
    for name, hashes in manifest["files"].items():
        path = cases_root / relative_path(hashes["source"])
        no_symlinks(path)
        data = path.read_bytes()
        if sha256(data) != hashes["original_sha256"]:
            raise ReplayError("Original source changed during preparation")
        missing = remove_implementation(data, hashes["removals"])
        if missing != initial[name]:
            raise ReplayError("Prepared source does not match its initial checksum")
        originals[name], prepared[name] = data, missing
    output.mkdir(parents=True, exist_ok=False)
    preparation = {"kind": "remove_target_implementation", "source_copy_only": True, "files": {}}
    for name, data in originals.items():
        for directory in ("original", "source"):
            dest = output / directory / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        # Delete from the working copy, never from the bundled input.
        source = output / "source" / name
        source.write_bytes(remove_implementation(source.read_bytes(), manifest["files"][name]["removals"]))
        dest = output / "initial" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.read_bytes())
        preparation["files"][name] = {
            "original_sha256": sha256(data), "initial_sha256": sha256(prepared[name]),
            "removals": manifest["files"][name]["removals"],
            "original": "original/" + name, "initial": "initial/" + name, "edited": "source/" + name,
        }
    (output / "removal.patch").write_bytes(make_patch(originals, output / "initial").encode("utf-8"))
    write_json(output / "preparation.json", preparation)
    return preparation


def execute_edit(source: Path, arguments: dict, allowed: set[str]) -> str:
    name = arguments["path"]
    path = source / relative_path(name)
    if name not in allowed:
        raise ReplayError(f"File not declared by the case: {name}")
    no_symlinks(path)
    command = arguments["command"]
    text = path.read_bytes().decode("utf-8")
    if command == "view":
        lines = text.splitlines()
        start, end = arguments.get("view_range", [1, len(lines)])
        if (type(start) is not int or type(end) is not int
                or not 1 <= start <= len(lines) or not start <= end <= len(lines)):
            raise ReplayError(f"Invalid view range for {name}")
        return "\n".join(f"{i + 1:5d}  {lines[i]}" for i in range(start - 1, end))
    if command == "str_replace":
        old, new = arguments["old_str"], arguments["new_str"]
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise ReplayError("Replacement must contain nonempty old_str and string new_str")
        count = text.count(old)
        if count != 1:
            raise ReplayError(f"Edit anchor must match exactly once in {name}; found {count}")
        path.write_bytes(text.replace(old, new, 1).encode("utf-8"))
        return f"Edited {name}: one exact replacement"
    raise ReplayError(f"Unsupported edit command: {command}")


def make_patch(initial: dict[str, bytes], source: Path) -> str:
    return "".join(
        "".join(difflib.unified_diff(
            data.decode("utf-8").splitlines(keepends=True),
            (source / name).read_bytes().decode("utf-8").splitlines(keepends=True),
            fromfile=f"a/{name}", tofile=f"b/{name}",
        )) for name, data in sorted(initial.items())
    )


def write_report(output: Path, result: dict, trajectory: dict, patch: str) -> None:
    e = html.escape
    source_rows = []
    for name, paths in result["source_files"].items():
        links = " · ".join(f'<a href="{e(quote(paths[key], safe="/"))}">{label}</a>'
                           for key, label in (("original", "Original"), ("initial", "Target removed"),
                                              ("edited", "Edited")))
        source_rows.append(f"<tr><td>{e(name)}</td><td>{links}</td></tr>")
    steps = []
    for step in trajectory["steps"]:
        calls = "\n".join(json.dumps(c, ensure_ascii=False, indent=2) for c in step["tool_calls"])
        results = "\n".join(json.dumps(r, ensure_ascii=False, indent=2) for r in step["tool_results"])
        steps.append(f"<details open><summary>Turn {step['turn']}</summary>"
                     f"<p>{e(step['content'])}</p><pre>{e(calls)}</pre><pre>{e(results)}</pre></details>")
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OpenCook edit replay: {e(result['case_id'])}</title>
<style>body{{max-width:1000px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui}}
pre{{background:#f3f5f7;padding:16px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}}
summary{{cursor:pointer;font-weight:bold}}a{{color:#1357a6}}</style>
<h1>OpenCook edit replay: {e(result['case_id'])}</h1>
<p><strong>{'Editing completed' if result['success'] else 'Replay failed'}.</strong>
Scripted replies; real file edits. Build and SQL tests were skipped.
{e('Original BaseAgent loops drive simulated Plan / Code / Test stages.' if result.get('base_agent_loop_executed') else 'The Agent loop was not executed.')}
This run does not measure model accuracy or database correctness.</p>
<nav><a href="result.json">Result JSON</a> · <a href="trajectory.json">Trajectory</a> ·
<a href="implementation.patch">Restoration patch</a> ·
<a href="removal.patch">Removal patch</a> · <a href="preparation.json">Preparation record</a></nav>
<h2>Source files</h2><table>{''.join(source_rows)}</table>
<p>The target callbacks and SQL registration were removed from a fresh copy before the task.
Original inputs were preserved. Only src/func.c is bundled; it is not a buildable SQLite tree.</p>
<h2>Result</h2><pre>{e(json.dumps(result, ensure_ascii=False, indent=2))}</pre>
<h2>Execution</h2>{''.join(steps)}
<h2>Generated patch</h2><pre>{e(patch)}</pre></html>"""
    (output / "report.html").write_text(page, encoding="utf-8")


def run_mock_case(case_id: str, output: Path, cases_root: Path | None = None,
                  quiet: bool = False, display: ReplayDisplay | None = None) -> dict:
    cases_root = cases_root or ROOT / "cases"
    output = new_output(output, cases_root)
    manifest, replay, initial = load_case(case_id, cases_root)
    project_root = Path(__file__).resolve().parents[1]
    # Import only this checkout's mock adapter; never import the CLI/config loader.
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    spec = importlib.util.spec_from_file_location("opencook_mock_agent", project_root / "reproduction/mock_agent.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    task_id = manifest["task"]["database"] + ":" + manifest["task"]["func_name"]
    if task_id not in ("sqlite:abs", "sqlite:sum"):
        raise ReplayError("Only the two bundled cases have mock reply tapes")
    if manifest.get("benchmark_task_id", task_id) != task_id:
        raise ReplayError("Case task binding does not match the benchmark")
    task = module.benchmark_task(project_root, task_id)
    preparation = prepare_output(output, cases_root, manifest, initial)
    source = output / "source"
    write_json(output / "manifest.resolved.json", dict(manifest, benchmark_task_id=task_id))
    trajectory = {"schema_version": SCHEMA_VERSION, "case_id": case_id, "mode": "agent-mock",
                  "reply_origin": "scripted", "preparation": preparation, "steps": []}
    result = {"schema_version": SCHEMA_VERSION, "case_id": case_id, "mode": "agent-mock",
        "case_type": manifest["case_type"], "benchmark_task_id": task_id, "reply_origin": "scripted",
        "started_at": datetime.now(timezone.utc).isoformat(), "success": False,
        "editing_completed": False, "matches_expected_files": False, "patch_nonempty": False,
        "base_agent_loop_executed": False, "full_agent_loop": "mock_base_agent",
        "orchestration": "scripted_plan_code_test", "production_code_agent_orchestrator": "not_executed",
        "build_status": "skipped", "sql_test_status": "skipped", "database_validation": "mock_only",
        "llm_api_calls": 0, "shell_commands_executed": 0, "files": {}, "error": None,
        "source_prepared": True, "preparation_file": "preparation.json",
        "source_files": {name: {key: info[key] for key in ("original", "initial", "edited")}
                         for name, info in preparation["files"].items()}}
    state = {}
    before = dict(initial)

    def on_step(role, step):
        nonlocal before
        result["base_agent_loop_executed"] = True
        response = step.llm_response
        record = {"turn": len(trajectory["steps"]) + 1, "agent_type": role,
            "content": f"[{role}] " + (response.content if response else "Mock stage error"),
            "tool_calls": [{"name": c.name, "arguments": c.arguments} for c in step.tool_calls or []],
            "tool_results": [{"call_id": r.call_id, "success": r.success, "output": r.result,
                              "error": r.error} for r in step.tool_results or []]}
        trajectory["steps"].append(record)
        if display:
            display.turn(record, before, source)
        elif not quiet:
            print(f"[{case_id} / {record['turn']}] {record['content']}")
        before = {name: (source / name).read_bytes() for name in initial}
        if display and record["turn"] < len(replay["turns"]) + 6:
            try:
                display.wait()
            except EOFError:
                raise KeyboardInterrupt from None

    try:
        if not quiet and not display:
            print(f"[{case_id} / prepare] Copied original source; removed target callbacks and SQL registration.")
        if display:
            display.start(manifest, len(replay["turns"]) + 6, output)
        module.execute_stages(manifest, replay, task, source, execute_edit, on_step, state)
        for name, hashes in manifest["files"].items():
            actual = sha256((source / name).read_bytes())
            result["files"][name] = {"actual_sha256": actual, "expected_sha256": hashes["expected_sha256"],
                                     "matches": actual == hashes["expected_sha256"]}
        result["matches_expected_files"] = all(v["matches"] for v in result["files"].values())
        if not result["matches_expected_files"]:
            raise ReplayError("Final source checksum mismatch")
        if not make_patch(initial, source):
            raise ReplayError("Implementation restoration must produce a nonempty patch")
        result["editing_completed"] = result["success"] = True
    except (KeyboardInterrupt, EOFError):
        result["interrupted"] = True
        result["error"] = "Mock stopped; partial edits were preserved."
    except (ReplayError, OSError, ValueError, KeyError, TypeError) as exc:
        # Only known, self-authored diagnostics are exported; do not dump config/prompts.
        result["error"] = "Mock failed: " + type(exc).__name__
    result["agent_roles_executed"] = state.get("roles", [])
    result["mock_llm_calls"] = state.get("mock_llm_calls", 0)
    result["database_mock_executed"] = any(
        step["agent_type"] == "test_agent" and any(c["name"] == "database_verify" for c in step["tool_calls"])
        for step in trajectory["steps"]
    )
    patch = make_patch(initial, source)
    result["patch_nonempty"] = bool(patch)
    result["finished_at"] = datetime.now(timezone.utc).isoformat()
    (output / "implementation.patch").write_bytes(patch.encode("utf-8"))
    write_json(output / "trajectory.json", trajectory)
    write_json(output / "result.json", result)
    write_report(output, result, trajectory, patch)
    if display:
        display.finish(result)
    return result


def run_case(case_id: str, output: Path, cases_root: Path | None = None,
             quiet: bool = False, display: ReplayDisplay | None = None, engine: str = "edit") -> dict:
    if engine == "mock":
        return run_mock_case(case_id, output, cases_root, quiet, display)
    if engine != "edit":
        raise ReplayError("Unknown engine")
    cases_root = cases_root or ROOT / "cases"
    output = new_output(output, cases_root)
    manifest, replay, initial = load_case(case_id, cases_root)
    preparation = prepare_output(output, cases_root, manifest, initial)
    source = output / "source"
    write_json(output / "manifest.resolved.json", manifest)
    trajectory = {
        "schema_version": SCHEMA_VERSION, "case_id": case_id, "mode": "edit-replay",
        "reply_origin": "scripted", "preparation": preparation, "steps": [],
    }
    result = {
        "schema_version": SCHEMA_VERSION, "case_id": case_id, "mode": "edit-replay",
        "case_type": manifest["case_type"], "reply_origin": "scripted",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "success": False, "editing_completed": False, "matches_expected_files": False,
        "patch_nonempty": False, "build_status": "skipped", "sql_test_status": "skipped",
        "full_agent_loop": "not_executed", "llm_api_calls": 0, "shell_commands_executed": 0,
        "files": {}, "error": None,
        "source_prepared": True, "preparation_file": "preparation.json",
        "source_files": {name: {key: info[key] for key in ("original", "initial", "edited")}
                         for name, info in preparation["files"].items()},
    }
    try:
        if not quiet and not display:
            print(f"[{case_id} / prepare] Copied original source; removed target callbacks and SQL registration.")
        if display:
            display.start(manifest, len(replay["turns"]), output)
        for index, turn in enumerate(replay["turns"], 1):
            before = {name: (source / name).read_bytes() for name in initial} if display else {}
            step = {"turn": index, "content": turn["content"],
                    "tool_calls": turn["tool_calls"], "tool_results": []}
            trajectory["steps"].append(step)
            if not quiet and not display:
                print(f"[{case_id} / {index}] {turn['content']}")
            for call_index, call in enumerate(turn["tool_calls"], 1):
                call_id = f"turn-{index}-call-{call_index}"
                try:
                    if call["name"] != "str_replace_based_edit_tool":
                        raise ReplayError(f"Only local editor calls are permitted: {call['name']}")
                    text = execute_edit(source, call["arguments"], set(initial))
                except (ReplayError, OSError, ValueError, KeyError, TypeError) as exc:
                    step["tool_results"].append({"call_id": call_id, "success": False, "error": str(exc)})
                    if display:
                        display.turn(step, before, source)
                    raise
                step["tool_results"].append({"call_id": call_id, "success": True, "output": text})
            if display:
                display.turn(step, before, source)
                if index < len(replay["turns"]):
                    display.wait()
        result["editing_completed"] = True
        for name, hashes in manifest["files"].items():
            actual = sha256((source / name).read_bytes())
            result["files"][name] = {"actual_sha256": actual, "expected_sha256": hashes["expected_sha256"],
                                     "matches": actual == hashes["expected_sha256"]}
        result["matches_expected_files"] = all(f["matches"] for f in result["files"].values())
        if not result["matches_expected_files"]:
            raise ReplayError("Final source checksum mismatch")
        if not make_patch(initial, source):
            raise ReplayError("Implementation restoration must produce a nonempty patch")
        result["success"] = True
    except (ReplayError, OSError, ValueError, KeyError, TypeError) as exc:
        result["error"] = str(exc)
    except (KeyboardInterrupt, EOFError):
        result["interrupted"] = True
        result["error"] = "Replay interrupted; partial edits and artifacts were preserved."
    patch = make_patch(initial, source)
    result["patch_nonempty"] = bool(patch)
    result["finished_at"] = datetime.now(timezone.utc).isoformat()
    (output / "implementation.patch").write_bytes(patch.encode("utf-8"))
    write_json(output / "trajectory.json", trajectory)
    write_json(output / "result.json", result)
    write_report(output, result, trajectory, patch)
    if display:
        display.finish(result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("mock", "real"), default="mock",
                        help="mock: offline demos; real: configured model, build and function tests")
    parser.add_argument("--experiment-config", type=Path, help="Local JSON configuration for real experiments")
    parser.add_argument("--task", help="Real experiment task ID (e.g. sqlite:abs), or all 348 tasks")
    parser.add_argument("--check", action="store_true", help="Real mode: validate setup without model/build/test calls")
    parser.add_argument("--list", action="store_true", help="List bundled cases and exit")
    parser.add_argument("--case", default="sqlite-abs", help="Bundled case ID, or all")
    parser.add_argument("--engine", choices=("mock", "edit"), default="mock",
                        help="mock: original BaseAgent loop with scripted Plan/Code/Test; edit: legacy edit-only replay")
    parser.add_argument("--output", type=Path, default=Path("opencook-replay-output"),
                        help="New output directory; existing paths are never overwritten")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quiet", action="store_true")
    mode.add_argument("--play", action="store_true", help="Play a terminal page with real tool results and edit diffs")
    mode.add_argument("--step", action="store_true", help="Press Enter to advance each turn (interactive stdin required)")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds between turns with --play (default: 0.5)")
    args = parser.parse_args(argv)
    if args.mode == "real":
        if not args.experiment_config or not args.task:
            parser.error("--mode real requires --experiment-config and --task")
        if args.play or args.step or args.list or args.engine != "mock" or args.case != "sqlite-abs":
            parser.error("Real mode uses --task; demo playback and case/engine options apply to mock mode")
        project_root = ROOT.parent
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        from reproduction.real import run_experiment
        return run_experiment(args.experiment_config, args.task, args.output, check=args.check)
    if args.experiment_config or args.task or args.check:
        parser.error("--experiment-config, --task and --check require --mode real")
    if not math.isfinite(args.delay) or not 0 <= args.delay <= 60:
        parser.error("--delay must be between 0 and 60 seconds")
    if args.step and not args.list and not sys.stdin.isatty():
        parser.error("--step requires interactive stdin; use --play for redirected input")
    cases_root = ROOT / "cases"
    case_ids = sorted(p.name for p in cases_root.iterdir() if (p / "manifest.json").is_file())
    if args.list:
        for case_id in case_ids:
            print(case_id)
        return 0
    try:
        display = ReplayDisplay(delay=args.delay, step=args.step) if args.play or args.step else None
        if args.case == "all":
            output = new_output(args.output, cases_root)
            # Validate inputs for every case before creating the suite output.
            for case_id in case_ids:
                load_case(case_id, cases_root)
            output.mkdir(parents=True, exist_ok=False)
            results = []
            for case_id in case_ids:
                result = run_case(case_id, output / case_id, quiet=args.quiet, display=display, engine=args.engine)
                results.append(result)
                if result.get("interrupted"):
                    break
            write_json(output / "summary.json", results)
        else:
            if args.case not in case_ids:
                raise ReplayError(f"Unknown case: {args.case}")
            results = [run_case(args.case, args.output, quiet=args.quiet, display=display, engine=args.engine)]
        for result in results:
            status = ("STOPPED" if result.get("interrupted") else
                      ("PASS (mock)" if result.get("mode") == "agent-mock" else "PASS (edits only)")
                      if result["success"] else "FAIL: " + str(result["error"]))
            print(f"{result['case_id']}: {status}")
        print(f"Artifacts: {args.output.absolute()}")
        return 130 if any(r.get("interrupted") for r in results) else 0 if all(r["success"] for r in results) else 1
    except (ReplayError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Replay refused: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Replay interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
