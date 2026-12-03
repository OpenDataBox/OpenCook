# Copyright (c) 2025-2026 weAIDB
# OpenCook: Start with a generic project. End with a perfectly tailored solution.
# SPDX-License-Identifier: MIT

"""Skill discovery helpers.

Provides walk_up_to_root() for ancestor-directory scanning and
scan_standalone_root() for finding all SKILL.md packages inside a root
directory.  SkillManager.discover() calls these to visit all configured
roots in tier order.
"""

from __future__ import annotations

import logging
import sysconfig
from pathlib import Path
from typing import Iterator

from code_agent.skills.loader import load_standalone_package
from code_agent.skills.model import SkillPackage, SkillSourceScope

logger = logging.getLogger(__name__)

# In a source checkout, open-cookbook/ is a repository-level sibling of
# code_agent/. Wheels install the same tree as data files under the selected
# installation prefix, which may differ from the running interpreter's prefix.
_SOURCE_BUILTIN_ROOT = Path(__file__).parent.parent.parent / "open-cookbook"


def _builtin_root_candidates(package_file: Path | None = None) -> Iterator[Path]:
    """Yield source and installation locations for the bundled cookbook.

    ``data-files`` are installed relative to the selected pip prefix.  That
    prefix is not necessarily ``sysconfig.get_path("data")`` for ``--user``,
    ``--prefix``, or ``--target`` installs, so also inspect the package file's
    ancestors before falling back to interpreter-wide data schemes.
    """
    resolved_package_file = (package_file or Path(__file__)).resolve()
    candidates = [_SOURCE_BUILTIN_ROOT]
    candidates.extend(parent / "open-cookbook" for parent in resolved_package_file.parents)
    candidates.append(Path(sysconfig.get_path("data")) / "open-cookbook")
    try:
        user_scheme = sysconfig.get_preferred_scheme("user")
        candidates.append(
            Path(sysconfig.get_path("data", scheme=user_scheme)) / "open-cookbook"
        )
    except (AttributeError, KeyError):
        pass

    seen: set[Path] = set()
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate not in seen:
            seen.add(candidate)
            yield candidate


BUILTIN_ROOT: Path = next(
    (root for root in _builtin_root_candidates() if root.is_dir()),
    _SOURCE_BUILTIN_ROOT,
)


def walk_up_to_root(start: Path) -> Iterator[Path]:
    """Yield ancestor directories from *start* upward.

    Stops at the nearest git root (directory containing .git) or the
    filesystem root, whichever comes first.  The start directory itself
    is yielded first.
    """
    current = start.resolve()
    while True:
        yield current
        if (current / ".git").exists():
            break
        parent = current.parent
        if parent == current:
            break
        current = parent


def scan_standalone_root(
    root: Path,
    scope: SkillSourceScope,
    resource_limit: int,
) -> list[SkillPackage]:
    """Scan *root*/*/SKILL.md and return all successfully loaded packages.

    Candidate subdirectories are sorted by their resolved absolute path
    before loading, ensuring a stable, platform-independent order.
    discovery_order is NOT assigned here; SkillManager sets it after each call.
    """
    if not root.is_dir():
        return []

    try:
        candidates = sorted(root.iterdir(), key=lambda p: str(p.resolve()))
    except OSError as exc:
        logger.warning("Cannot scan skill root %s: %s", root, exc)
        return []

    packages: list[SkillPackage] = []
    for child in candidates:
        if not child.is_dir():
            continue
        skill_file = child / "SKILL.md"
        if not skill_file.is_file():
            continue
        pkg = load_standalone_package(skill_file, scope, resource_limit)
        if pkg is not None:
            packages.append(pkg)

    return packages
