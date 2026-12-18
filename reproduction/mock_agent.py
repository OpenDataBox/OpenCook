"""Two simulated cases using the original BaseAgent loop and ToolExecutor.

Model replies, planning and database verification are scripted mocks. No online
provider, user configuration or MCP server is used.
"""
from __future__ import annotations

import asyncio
import contextlib
import copy
import json
from pathlib import Path
import signal
from types import SimpleNamespace

from code_agent.agent.base_agent import BaseAgent
from code_agent.tools.base import Tool, ToolCall, ToolExecResult, ToolParameter
from code_agent.utils.llm_clients.llm_basics import LLMMessage, LLMResponse, LLMUsage


def benchmark_task(root: Path, task_id: str) -> dict:
    """Read the selected bundled task without any local audit dependencies."""
    with (root / "benchmark/tasks.jsonl").open(encoding="utf-8") as source:
        matches = [task for line in source if (task := json.loads(line)).get("id") == task_id]
    if len(matches) != 1:
        raise ValueError("Mock case must match exactly one bundled task")
    task = matches[0]
    if (task.get("database", "") + ":" + task.get("function_name", "") != task_id
            or not isinstance(task.get("description"), str)):
        raise ValueError("Mock task identity or description is invalid")
    return task


class MockLLMClient:
    """Return a finite tape as standard LLMResponse objects; fail closed."""

    def __init__(self, role: str, turns: list[dict]):
        self.role = role
        self.turns = copy.deepcopy(turns)
        self.cursor = 0
        self.client = self  # BaseAgent cancellation protocol.
        self.cancel_flag = None

    def set_chat_history(self, messages):
        # Do not persist prompts, process environment or user history.
        pass

    def chat(self, messages, model_config, tools=None, reuse_history=True, agent_type=None):
        if agent_type != self.role or self.cursor >= len(self.turns):
            raise ValueError("Mock reply tape exhausted or agent role mismatched")
        if any(m.tool_result is not None and not m.tool_result.success for m in messages):
            raise ValueError("Mock stopped after a rejected tool operation")
        turn = self.turns[self.cursor]
        self.cursor += 1
        available = {tool.name for tool in tools or []}
        calls = []
        for index, call in enumerate(turn["tool_calls"]):
            if call["name"] not in available:
                raise ValueError("Mock requested a tool unavailable in this agent step")
            calls.append(ToolCall(call["name"], f"{self.role}-{self.cursor}-{index}", call["arguments"]))
        return LLMResponse(turn["content"], usage=LLMUsage(0, 0), model="scripted-mock",
                           tool_calls=calls or None, finish_reason="tool_calls" if calls else "stop")


class MockTool(Tool):
    def __init__(self, name: str, source: Path, files: set[str], editor):
        super().__init__("mock")
        self.tool_name = name
        self.source = source
        self.files = files
        self.editor = editor

    def get_name(self):
        return self.tool_name

    def get_description(self):
        return "Local fixture editor" if self.tool_name == "str_replace_based_edit_tool" else "Simulated mock operation"

    def get_parameters(self):
        return [ToolParameter("command", "string", "Fixture edit command", required=True),
                ToolParameter("path", "string", "Declared relative fixture path", required=True)] if self.tool_name == "str_replace_based_edit_tool" else []

    async def execute(self, arguments):
        if self.tool_name == "str_replace_based_edit_tool":
            try:
                return ToolExecResult(output=self.editor(self.source, arguments, self.files))
            except (OSError, ValueError, KeyError, TypeError, RuntimeError):
                return ToolExecResult(error="Mock editor rejected the operation", error_code=-1)
            except Exception:
                # Do not export exception text containing arbitrary paths or credentials.
                return ToolExecResult(error="Mock editor rejected the operation", error_code=-1)
        if self.tool_name == "database_verify":
            return ToolExecResult(output=json.dumps({"mode": "mock", "actual_execution": False,
                "syntax": "simulated", "build": "simulated", "sql": "simulated",
                "note": "No database commands were executed; these are not experimental results."}))
        if self.tool_name == "task_done":
            return ToolExecResult(output="Mock stage complete.")
        return ToolExecResult(error="Unknown mock tool", error_code=-1)


class MockCaseAgent(BaseAgent):
    """Only task/completion hooks differ; execute_task and tool dispatch are original."""

    def __init__(self, role, turns, tools, task, on_step):
        self.mock_client = MockLLMClient(role, turns)
        model = SimpleNamespace(model="scripted-mock", parallel_tool_calls=False,
                                model_provider=SimpleNamespace(provider="mock"))
        config = SimpleNamespace(model=model, max_steps=len(turns) + 1, run_steps=len(turns),
                                 tools=[], bash_timeout=0)
        super().__init__(config, role, llm_client=self.mock_client, tools=tools, cleanup_ckg=False)
        self._task = dict(task, task_kind="batch_function")
        self.on_step = on_step
        self.last_step = 0
        self._initial_messages = [LLMMessage("user", task["description"])]

    def new_task(self, task, extra_args=None, tool_names=None):
        self._task = task

    async def cleanup_mcp_clients(self):
        pass

    def llm_indicates_task_completed(self, response):
        return any(c.name == "task_done" for c in response.tool_calls or []), {}

    async def _is_task_completed(self, content_dict, step):
        return all(r.success for r in step.tool_results or []), []

    async def _finalize_step(self, step, messages, execution):
        await super()._finalize_step(step, messages, execution)
        if step.step_number != self.last_step:
            self.last_step = step.step_number
            self.on_step(self.agent_type, step)


def done():
    return {"content": "Complete this simulated stage.",
            "tool_calls": [{"name": "task_done", "arguments": {}}]}


async def _run_stages(manifest, replay, task, source, editor, on_step, state):
    stages = [
        ("plan_agent", [{"content": "Mock plan: inspect missing callbacks, restore the implementation and SQL registration.", "tool_calls": []}, done()]),
        ("code_agent", [{"content": "Mock analysis: implement the selected task in the isolated source fixture.", "tool_calls": []}, *replay["turns"], done()]),
        ("test_agent", [{"content": "Simulate database verification; do not execute syntax, build or SQL commands.",
                         "tool_calls": [{"name": "database_verify", "arguments": {}}]}, done()]),
    ]
    state["total_turns"] = sum(len(turns) for _, turns in stages)
    state["roles"] = []
    state["mock_llm_calls"] = 0
    for role, turns in stages:
        names = {"task_done", "str_replace_based_edit_tool" if role == "code_agent" else "database_verify"} if role != "plan_agent" else {"task_done"}
        tools = [MockTool(name, source, set(manifest["files"]), editor) for name in sorted(names)]
        agent = MockCaseAgent(role, turns, tools, task, on_step)
        state["roles"].append(role)
        try:
            execution = await agent.execute_task()
            if not execution.success or agent.mock_client.cursor != len(turns):
                raise ValueError("Mock agent stage failed or did not consume its reply tape: " + role)
        finally:
            state["mock_llm_calls"] += agent.mock_client.cursor
            agent.close()
    state["completed"] = True


async def run_stages(*args):
    # Mock calls finish in a worker thread almost instantly. Keep a timer pending
    # so restricted runtimes whose self-pipe notifications are suppressed still
    # dispatch their completion callbacks. The original Agent loop is unchanged.
    async def wakeup():
        while True:
            await asyncio.sleep(0.01)
    timer = asyncio.create_task(wakeup())
    try:
        return await _run_stages(*args)
    finally:
        timer.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await timer


def execute_stages(*args):
    # asyncio's default SIGINT cancellation cannot interrupt synchronous Enter
    # prompts. Give this mock-only CLI the same immediate Ctrl+C behavior as
    # edit replay, and restore the caller's handler afterwards.
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    previous = None
    try:
        previous = signal.signal(signal.SIGINT, interrupt)
    except ValueError:
        pass  # Embedded calls outside the main thread do not own signal handlers.
    try:
        return asyncio.run(run_stages(*args))
    finally:
        if previous is not None:
            signal.signal(signal.SIGINT, previous)
