"""Explicit real experiments: isolated source, production Agent, build and tests.

This module is loaded only by --mode real. Local experiment configuration is
never copied into results. Removal targets come from the frozen task dataset.
"""
from __future__ import annotations

import hashlib
import ctypes
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from reproduction.run import (ROOT, ReplayError, inside, no_symlinks,
                              relative_path as _relative_path, remove_implementation, write_json)
from reproduction.isolation import IsolationError, require_isolation, sandbox_command


def relative_path(value) -> Path:
    try:
        return _relative_path(value)
    except (ReplayError, TypeError):
        raise ReplayError("Task file paths must be relative and stay inside the source snapshot") from None


def git(repository: Path, *arguments: str) -> bytes:
    result = subprocess.run(["git", "-C", str(repository), *arguments],
                            capture_output=True, timeout=60, check=False)
    if result.returncode:
        raise ReplayError("Git source inspection failed; check the configured repository and revision")
    return result.stdout


def command(value) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(v, str) and v for v in value):
        raise ReplayError("Generation, build and test commands must be nonempty argument lists")
    return value


def local_path(value, base: Path) -> Path:
    if not isinstance(value, str) or not value:
        raise ReplayError("A local file or repository path is required")
    path = Path(value).expanduser()
    return (base / path).resolve() if not path.is_absolute() else path.resolve()


def implementation_references(task: dict) -> list[dict]:
    """Select definitions of recorded symbols, preserving dependency excerpts.

    Inspect only the definition header: a symbol mentioned inside another
    function body is a dependency, not that symbol's implementation.
    """
    selected = []
    for reference in task["source_references"]:
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", reference["code"], flags=re.S)
        prefix = text.split("{", 1)[0]
        name = reference["symbol"].split("(", 1)[0].strip()
        if "{" not in text or ";" in prefix or not name:
            continue
        function = re.search(r"\b" + re.escape(name) + r"\s*\(", prefix)
        record_type = re.search(r"\b(?:struct|class)\s+" + re.escape(name) + r"\b", prefix)
        if function or record_type:
            selected.append(reference)
    expected = {r["symbol"] for r in task["source_references"]}
    if not selected or expected != {r["symbol"] for r in selected}:
        raise ReplayError("Could not identify every implementation symbol in task " + task["id"])
    return selected


def automatic_removal(task: dict, read_source) -> tuple[dict, dict]:
    """Use one exact-match algorithm for every database and every task."""
    original, spans = {}, {}
    for reference in implementation_references(task):
        name = reference["path"]
        relative_path(name)
        if name not in original:
            original[name] = read_source(name)
        code = reference["code"].encode("utf-8")
        data = original[name]
        if not code or data.count(code) != 1:
            raise ReplayError("Implementation must match exactly once in the fixed source for task " + task["id"])
        start = data.index(code)
        spans.setdefault(name, set()).add((start, start + len(code)))
    initial = {}
    for name, ranges in spans.items():
        merged = []
        for start, end in sorted(ranges):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        data = original[name]
        for start, end in reversed(merged):
            data = data[:start] + b"/* OPENCOOK: target implementation removed. */" + data[end:]
        initial[name] = data
    return original, initial


def validate_source_links(links: dict[str, str]) -> None:
    """Allow source links only when their complete resolution stays in the snapshot."""
    if not links:
        return
    with tempfile.TemporaryDirectory(prefix="opencook-source-links-") as temporary:
        root = Path(temporary)
        for name, target in links.items():
            path = root / relative_path(name)
            if not target or Path(target).is_absolute() or "\\" in target or "\0" in target:
                raise ReplayError("Source symbolic links must stay inside the source snapshot")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(target)
        for name in links:
            try:
                try:
                    resolved = (root / name).resolve(strict=True)
                except FileNotFoundError:
                    resolved = (root / name).resolve()
                safe = inside(resolved, root)
            except (OSError, RuntimeError):
                safe = False
            if not safe:
                raise ReplayError("Source symbolic links must stay inside the source snapshot")


def plan(config_path: Path, selection: str, output: Path) -> tuple[list[dict], dict]:
    config_path = config_path.resolve()
    config = json.loads(config_path.read_bytes())
    if config.get("schema_version") != 1 or not isinstance(config.get("databases"), dict):
        raise ReplayError("Expected experiment configuration schema_version 1")
    timeout = config.get("timeout_seconds", 1800)
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not math.isfinite(timeout) or timeout <= 0:
        raise ReplayError("timeout_seconds must be a finite positive number")
    tasks = [json.loads(line) for line in (ROOT.parent / "benchmark/tasks.jsonl").read_bytes().splitlines()]
    chosen = tasks if selection == "all" else [t for t in tasks if t["id"] == selection]
    if not chosen or (selection == "all" and len(chosen) != 348):
        raise ReplayError("Unknown task or incomplete 348-task dataset")
    require_isolation()
    missing = sum(not isinstance(config["databases"].get(t["database"]), dict) for t in chosen)
    if missing:
        raise ReplayError(f"Missing database setup for {missing} of {len(chosen)} selected tasks")
    agent_config = local_path(config.get("agent_config"), config_path.parent)
    if not agent_config.is_file():
        raise ReplayError("The local Agent configuration file is missing")
    no_symlinks(output.absolute())
    output = output.resolve()
    if output.exists() or ".git" in output.parts or inside(output, ROOT / "cases"):
        raise ReplayError("Real experiment output must be a new directory outside case inputs")
    if inside(output, PROJECT) and not any(inside(output, directory) for directory in
                                           (ROOT / "outputs", PROJECT / "opencook-replay-output")):
        raise ReplayError("Real results inside this checkout must use an ignored runtime output directory")
    cache = {}
    plans = []
    for task in chosen:
        db = config["databases"][task["database"]]
        entry = db.get("tasks", {}).get(task["id"], {})
        if not isinstance(entry, dict):
            raise ReplayError("Task overrides must be JSON objects")
        repository = local_path(db.get("repository"), config_path.parent)
        if inside(output, repository) or inside(repository, output):
            raise ReplayError("Experiment output and original repository must be separate")
        revision = db.get("revision", "")
        if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
            raise ReplayError("Each database requires a fixed 40-character Git commit")
        cache_key = (repository, revision)
        if cache_key not in cache:
            if Path(git(repository, "rev-parse", "--show-toplevel").decode().strip()).resolve() != repository:
                raise ReplayError("repository must point to the database repository root")
            if git(repository, "rev-parse", "--verify", revision + "^{commit}").decode().strip() != revision:
                raise ReplayError("Source revision does not match the configured commit")
            tree = git(repository, "ls-tree", "-rz", revision)
            if b"160000 commit " in tree:
                raise ReplayError("Source snapshot contains submodules; use a self-contained source commit")
            links = {}
            for record in tree.split(b"\0"):
                if record.startswith(b"120000 blob "):
                    name = record.split(b"\t", 1)[1].decode()
                    links[name] = git(repository, "show", revision + ":" + name).decode()
            validate_source_links(links)
            cache[cache_key] = {}
        def read_source(name):
            if name not in cache[cache_key]:
                cache[cache_key][name] = git(repository, "show", revision + ":" + name)
            return cache[cache_key][name]
        if "case" in entry:
            case_id = entry["case"]
            relative_path(case_id)
            if "/" in case_id:
                raise ReplayError("Invalid case reference")
            manifest = json.loads((ROOT / "cases" / case_id / "manifest.json").read_bytes())
            if manifest["benchmark_task_id"] != task["id"]:
                raise ReplayError("Case removal rules do not match the selected task")
            rules = manifest["files"]
        else:
            rules = entry.get("files")
        if rules is None:
            original, initial = automatic_removal(task, read_source)
        else:
            if not isinstance(rules, dict) or not rules:
                raise ReplayError("Explicit source removal rules must be a nonempty object")
            original, initial = {}, {}
            for name, rule in rules.items():
                relative_path(name)
                data = read_source(name)
                if hashlib.sha256(data).hexdigest() != rule["original_sha256"]:
                    raise ReplayError("Source checksum does not match the task removal rules")
                original[name] = data
                initial[name] = remove_implementation(data, rule["removals"])
                if data == initial[name]:
                    raise ReplayError("Task preparation must actually remove source code")
        build = command(entry.get("build", db.get("build")))
        test = command(entry.get("test", db.get("test")))
        if "test" not in entry and not any("{function_name}" in arg or "{task_id}" in arg for arg in test):
            raise ReplayError("A shared test command must explicitly select the target function")
        generator = config.get("generate")
        if generator is not None:
            command(generator)
        plans.append(dict(task=task, repository=repository, revision=revision, original=original,
                          initial=initial, build=build, test=test, generate=generator))
    return plans, dict(agent_config=agent_config, timeout=timeout, output=output)


def snapshot(repository: Path, revision: str, destination: Path) -> dict[str, str]:
    """Export committed files only; never copy checkout config, credentials or .git."""
    destination.mkdir()
    links = {}
    with tempfile.TemporaryFile() as archive:
        result = subprocess.run(["git", "-C", str(repository), "archive", "--format=tar", revision],
                                stdout=archive, stderr=subprocess.DEVNULL, timeout=120)
        if result.returncode:
            raise ReplayError("Could not export the fixed source snapshot")
        archive.seek(0)
        with tarfile.open(fileobj=archive, mode="r:") as tar:
            for member in tar:
                path = destination / relative_path(member.name.rstrip("/"))
                if member.isdir():
                    path.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(member) as source, path.open("wb") as target:
                        shutil.copyfileobj(source, target)
                    path.chmod(member.mode & 0o777)
                elif member.issym():
                    links[member.name] = member.linkname
                else:
                    raise ReplayError("Source archive hard links and special files are not supported")
    validate_source_links(links)
    # Create links after ordinary files so extraction cannot follow a link.
    for name, target in links.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)
    return links


def execute(argv: list[str], source: Path, log: Path, timeout: float, values: dict,
            stdin: str | None = None) -> str:
    expanded = []
    for argument in argv:
        for key, value in values.items():
            argument = argument.replace("{" + key + "}", str(value))
        expanded.append(argument)
    with log.open("wb") as stream:
        process = subprocess.Popen(expanded, cwd=source, stdout=stream, stderr=subprocess.STDOUT,
                                   stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                   start_new_session=os.name != "nt")
        def stop():
            try:
                if os.name == "nt":
                    process.kill()
                else:
                    os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
        try:
            process.communicate(stdin.encode() if stdin is not None else None, timeout=timeout)
        except subprocess.TimeoutExpired:
            stop()
            return "timeout"
        except BaseException:
            stop()
            raise
    return "passed" if process.returncode == 0 else "failed"


def task_payload(task: dict) -> dict:
    # Reference implementations are preparation inputs, not the target prompt.
    return dict(database=task["database"], func_name=task["function_name"],
                description=task["description"], example="\n".join(task["examples"]),
                category=task["category"], file_path="\n".join(sorted({r["path"] for r in task["source_references"]})))


def reference_specs(database: str) -> dict:
    """Only foreign-database reference implementations may enter generation."""
    result = {name: [] for name in ("sqlite", "postgresql", "duckdb")}
    for line in (ROOT.parent / "benchmark/tasks.jsonl").read_bytes().splitlines():
        task = json.loads(line)
        if task["database"] == database:
            continue
        code = {str(i): [{}, {r["path"]: r["code"]}] for i, r in enumerate(task["source_references"])}
        result[task["database"]].append(dict(keyword=task["function_name"], description=task["description"],
                                            category=task["category"], example=task["examples"], code=code))
    return result


def isolated_execute(argv: list[str], source: Path, log: Path, timeout: float, values: dict,
                     protected: list[Path], *, job: dict | None = None) -> str:
    with tempfile.TemporaryDirectory(prefix="opencook-process-") as temporary:
        runtime = Path(temporary)
        write_json(runtime / "task.json", json.loads(Path(values["task_file"]).read_bytes()))
        mapped = dict(values, source="/workspace", output="/run/opencook",
                      task_file="/run/opencook/task.json")
        expanded = []
        for argument in argv:
            for key, value in mapped.items():
                argument = argument.replace("{" + key + "}", str(value))
            expanded.append(argument)
        wrapped = sandbox_command(expanded, source, runtime, PROJECT, protected, generation=job is not None)
        try:
            return execute(wrapped, source, log, timeout, {}, json.dumps(job) if job is not None else None)
        finally:
            trajectory = runtime / "trajectory.json"
            no_symlinks(trajectory)
            if trajectory.is_file():
                shutil.copyfile(trajectory, Path(values["output"]) / "trajectory.json")


def validate_generated_tree(source: Path, source_links: dict[str, str]) -> None:
    seen = set()
    for path in source.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            name = path.relative_to(source).as_posix()
            if source_links.get(name) != os.readlink(path) or not inside(path.resolve(), source):
                raise ReplayError("Generated source changed a symbolic link; verification was refused")
            seen.add(name)
        elif not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise ReplayError("Generated source contains a link or special file; verification was refused")
    if seen != set(source_links):
        raise ReplayError("Generated source removed a symbolic link; verification was refused")


def capture_patch(source: Path, output: Path) -> bytes:
    untracked = git(source, "ls-files", "--others", "--exclude-standard", "-z").decode().split("\0")
    for name in untracked:
        if not name or name.startswith((".opencook/", ".env")):
            continue
        path = source / relative_path(name)
        no_symlinks(path)
        if path.is_file():
            git(source, "add", "--intent-to-add", "--", name)
    patch = git(source, "diff", "--no-ext-diff", "--binary", "HEAD")
    (output / "implementation.patch").write_bytes(patch)
    return patch


def run_one(item: dict, settings: dict, output: Path) -> dict:
    task = item["task"]
    output.mkdir()
    result = dict(task_id=task["id"], source_revision=item["revision"], mode="real", success=False, generation_status="not_run",
                  generation_backend="opencook" if item["generate"] is None else "external_command",
                  build_status="not_run", sql_test_status="not_run", error=None)
    source = output / "source"
    source_links = {}
    try:
        source_links = snapshot(item["repository"], item["revision"], source)
        for name, data in item["original"].items():
            if (source / name).read_bytes() != data:
                raise ReplayError("Exported snapshot does not match the checked source")
        for name, data in item["initial"].items():
            (source / name).write_bytes(data)
        # History begins after removal; original implementations are absent from .git.
        git(source, "init", "--quiet")
        git(source, "add", "--all")
        git(source, "-c", "user.name=OpenCook", "-c", "user.email=reproduction@localhost",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull,
            "commit", "--quiet", "-m", "Prepared experiment task")
        payload = task_payload(task)
        write_json(output / "task.json", payload)
        values = dict(source=source, output=output, task_file=output / "task.json", task_id=task["id"],
                      function_name=task["function_name"], database=task["database"], python=sys.executable)
        generator = item["generate"] or [sys.executable, "/app/reproduction/real.py", "--agent-worker"]
        job = dict(task=payload, config_text=settings["agent_config"].read_text(),
                   config_format=settings["agent_config"].suffix, source="/workspace",
                   trajectory="/run/opencook/trajectory.json", reference_specs=reference_specs(task["database"]),
                   environment={key: value for key, value in os.environ.items()
                                if re.search(r"(?:_API_KEY|_BASE_URL|_ACCESS_TOKEN|_SECRET_KEY|_PROXY)$", key, re.I)})
        common = Path(git(item["repository"], "rev-parse", "--git-common-dir").decode().strip())
        if not common.is_absolute():
            common = item["repository"] / common
        protected = [PROJECT, item["repository"], common, output, settings["agent_config"]]
        result["generation_status"] = isolated_execute(generator, source, output / "generation.log", settings["timeout"],
                                                        values, protected, job=job)
        validate_generated_tree(source, source_links)
        for name in item["initial"]:
            no_symlinks(source / name)
        generated_patch = capture_patch(source, output)
        if result["generation_status"] == "passed" and not generated_patch:
            result["generation_status"] = "failed"
            result["error"] = "Generation produced no source changes"
        if result["generation_status"] == "passed":
            result["build_status"] = isolated_execute(item["build"], source, output / "build.log", settings["timeout"], values, protected)
        if result["build_status"] == "passed":
            result["sql_test_status"] = isolated_execute(item["test"], source, output / "test.log", settings["timeout"], values, protected)
        result["success"] = all(result[key] == "passed" for key in ("generation_status", "build_status", "sql_test_status"))
    except KeyboardInterrupt:
        result["interrupted"] = True
        result["error"] = "Experiment interrupted"
    except Exception as exc:
        result["error"] = "Experiment failed: " + type(exc).__name__
    if (source / ".git").is_dir() and not (output / "implementation.patch").exists():
        try:
            validate_generated_tree(source, source_links)
            capture_patch(source, output)
        except Exception:
            result["success"] = False
    write_json(output / "result.json", result)
    return result


def run_experiment(config_path: Path, selection: str, output: Path, *, check: bool = False) -> int:
    try:
        items, settings = plan(config_path, selection, output)
        if check:
            print(f"Real configuration checked for {len(items)} tasks. No model, build or test commands executed.")
            return 0
        settings["output"].mkdir(parents=True)
        results = []
        for item in items:
            result = run_one(item, settings, settings["output"] / item["task"]["id"].replace(":", "-"))
            results.append(result)
            write_json(settings["output"] / "summary.json", results)
            print(item["task"]["id"] + ": " + ("PASS (real tests)" if result["success"] else "FAIL"))
            if result.get("interrupted"):
                return 130
        return 0 if all(r["success"] for r in results) else 1
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        # Never print config content, commands, SDK exception text or credentials.
        message = str(exc) if isinstance(exc, (ReplayError, IsolationError)) else type(exc).__name__
        print("Real experiment refused: " + message, file=sys.stderr)
        return 1


def agent_worker(job: dict) -> int:
    """Production adapter with anonymous credentials and filtered references."""
    os.chdir(job["source"])
    # Protect memory/FDs from tool subprocesses; credentials have no public pathname.
    if ctypes.CDLL(None).prctl(4, 0, 0, 0, 0) != 0:
        raise IsolationError("Could not protect the model worker process")
    credentials = tempfile.TemporaryFile(mode="w+b")
    credentials.write(job["config_text"].encode())
    credentials.flush()
    credentials.seek(0)
    config_path = "/proc/self/fd/" + str(credentials.fileno())
    model_environment = job.get("environment", {})
    previous_environment = {key: os.environ.get(key) for key in model_environment}
    os.environ.update(model_environment)
    original_popen = subprocess.Popen
    class ToolProcess(original_popen):
        def __init__(self, *arguments, **kwargs):
            arguments = list(arguments)
            environment = arguments[10] if len(arguments) > 10 else kwargs.get("env")
            environment = dict(os.environ if environment is None else environment)
            environment = {key: value for key, value in environment.items()
                           if key not in model_environment
                           and not re.search(r"KEY|TOKEN|SECRET|PASSWORD|PROXY|CREDENTIAL", key, re.I)}
            if len(arguments) > 10:
                arguments[10] = environment
            else:
                kwargs["env"] = environment
            super().__init__(*arguments, **kwargs)
    subprocess.Popen = ToolProcess
    original_factory = None
    configuration = None
    original_config = None
    cli = None
    cli_database = None
    try:
        from code_agent.utils import demo_mode, constants
        demo_mode.DEMO_RECORDING_MODE = False
        constants.LOCAL_STORAGE_PATH = Path(job["source"]) / ".opencook"
        from code_agent.utils import config as configuration
        original_config = configuration.get_database_config
        databases = {database: original_config(database, config_path)
                     for database in ("sqlite", "postgresql", "duckdb", "clickhouse")}
        if job.get("config_format") == ".json":
            prepared_config = configuration.Config.create_from_legacy_config(config_file=config_path)
        else:
            prepared_config = configuration.Config.create(config_file=config_path)
        original_factory = configuration.Config.__dict__["create"]
        def create(cls, config_file=None, config_string=None):
            if config_file != config_path or config_string is not None:
                raise IsolationError("Only the prepared Agent configuration may be used")
            return prepared_config
        configuration.Config.create = classmethod(create)
        # The SDK keeps the parsed configuration in memory. Even in-process file
        # tools must not be able to reopen its descriptor during the Agent loop.
        credentials.close()
        def database_config(database, config_file=None):
            value = databases[database]
            root = Path(job["source"])
            selected = database == job["task"]["database"] and database in ("sqlite", "duckdb")
            value.install_folder = str(root if selected else root / ".install" / database)
            value.data_folder = str(root / ".database" / database)
            return value
        configuration.get_database_config = database_config
        from code_agent.agent import base_agent
        import code_agent.cli as cli
        cli_database = getattr(cli, "get_current_database", None)
        cli.get_current_database = lambda config_file=None: job["task"]["database"]
        with tempfile.TemporaryDirectory(prefix="opencook-specs-") as temp:
            specs = {}
            for database in ("sqlite", "postgresql", "duckdb"):
                rows = job["reference_specs"].get(database, [])
                if database == job["task"]["database"] and rows:
                    raise IsolationError("Target-database references must not enter the model worker")
                path = Path(temp) / (database + ".json")
                write_json(path, rows)
                specs[database] = str(path)
            base_agent._spec_files = specs
            succeeded, _, _ = cli.run(task=job["task"], file_path=None, patch_path=None,
                                  config_file=config_path, working_dir=job["source"],
                                  trajectory_file=job["trajectory"], console_type=None)
        return 0 if succeeded else 1
    finally:
        subprocess.Popen = original_popen
        credentials.close()
        if original_factory is not None:
            configuration.Config.create = original_factory
        if original_config is not None:
            configuration.get_database_config = original_config
        if cli is not None:
            if cli_database is None:
                del cli.get_current_database
            else:
                cli.get_current_database = cli_database
        for key, value in previous_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--agent-worker":
        try:
            raise SystemExit(agent_worker(json.load(sys.stdin)))
        except Exception as exc:
            print("Agent worker failed: " + type(exc).__name__, file=sys.stderr)
            raise SystemExit(1)
    raise SystemExit("Use reproduction/run.py --mode real")
