"""openfct —— 与硬件无关的测试框架内核。"""

from .case import BaseCase, CaseContext
from .channel import Channel, MockChannel, NullChannel
from .criteria import (
    apply_criteria,
    criteria_for,
    evaluate,
    parse_measures,
    validate_criteria_config,
)
from .models import CaseResult, Check, SkipCase, Status
from .registry import REGISTRY, discover_cases, plan_cases, register, select_cases
from .runner import Runner
from .schema import Param, resolve_params, validate_case_config
from .session import Plan, RunResult, Session, SessionOptions
from .ssh_channel import SshChannel

__version__ = "0.1.0.dev0"

__all__ = [
    "REGISTRY",
    "BaseCase",
    "CaseContext",
    "CaseResult",
    "Channel",
    "Check",
    "MockChannel",
    "NullChannel",
    "Param",
    "Runner",
    "SshChannel",
    "Session",
    "SessionOptions",
    "Plan",
    "RunResult",
    "SkipCase",
    "Status",
    "apply_criteria",
    "criteria_for",
    "discover_cases",
    "evaluate",
    "parse_measures",
    "validate_criteria_config",
    "plan_cases",
    "register",
    "resolve_params",
    "select_cases",
    "validate_case_config",
]
