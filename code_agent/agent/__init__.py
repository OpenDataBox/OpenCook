# Copyright (c) 2025-2026 weAIDB
# OpenCook: Start with a generic project. End with a perfectly tailored solution.
# SPDX-License-Identifier: MIT

"""Agent package exports.

Keep imports resilient so lightweight modules can import agent metadata without
requiring every optional runtime dependency to be installed.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _optional_symbol(module_name: str, symbol_name: str):
    try:
        module = __import__(module_name, fromlist=[symbol_name])
        return getattr(module, symbol_name)
    except Exception as exc:
        logger.debug("Skipping optional agent export %s.%s: %s", module_name, symbol_name, exc)
        return None


_EXPORTS = {
    "Agent": "code_agent.agent.agent",
    "BaseAgent": "code_agent.agent.base_agent",
    "CodeAgent": "code_agent.agent.code_agent",
    "PlanAgent": "code_agent.subagents.plan_agent",
    "TestAgent": "code_agent.subagents.test_agent",
}


def __getattr__(name):
    if name == "__all__":
        return [key for key in _EXPORTS if __getattr__(key) is not None]
    if name not in _EXPORTS:
        raise AttributeError(name)
    if name not in globals():
        globals()[name] = _optional_symbol(_EXPORTS[name], name)
    return globals()[name]
