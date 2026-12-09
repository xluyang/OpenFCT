"""openfct —— 与硬件无关的测试框架内核。"""

from .batch import (
    BatchResult,
    BatchStep,
    load_batch,
    plan_batch,
    run_batch,
    run_batch_file,
)
from .case import BaseCase, CaseContext, ContextFactory
from .channel import Channel, MockChannel, NullChannel
from .config import case_filter_rules
from .criteria import (
    apply_criteria,
    criteria_for,
    evaluate,
    parse_measures,
    validate_criteria_config,
)
from .junit import render_junit, save_junit
from .models import CaseResult, Check, SkipCase, Status
from .registry import (
    REGISTRY,
    discover_cases,
    filter_cases_by_config,
    plan_cases,
    register,
    select_cases,
)
from .runner import Runner
from .schema import Param, resolve_params, validate_case_config
from .serial_channel import SerialChannel
from .session import Plan, RunResult, Session, SessionOptions
from .ssh_channel import SshChannel
from .tap import render_tap, save_tap

__version__ = "0.2.0b1"

__all__ = [
    "BatchResult",
    "BatchStep",
    "REGISTRY",
    "BaseCase",
    "CaseContext",
    "ContextFactory",
    "CaseResult",
    "Channel",
    "Check",
    "MockChannel",
    "NullChannel",
    "Param",
    "Runner",
    "SerialChannel",
    "SshChannel",
    "Session",
    "SessionOptions",
    "Plan",
    "RunResult",
    "SkipCase",
    "Status",
    "apply_criteria",
    "case_filter_rules",
    "criteria_for",
    "discover_cases",
    "evaluate",
    "filter_cases_by_config",
    "parse_measures",
    "load_batch",
    "plan_batch",
    "render_junit",
    "render_tap",
    "save_junit",
    "save_tap",
    "validate_criteria_config",
    "plan_cases",
    "register",
    "resolve_params",
    "run_batch",
    "run_batch_file",
    "select_cases",
    "validate_case_config",
]
