"""Command bundle models for TCL protocol profiles."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator, Mapping
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any

_INLINE_BEEP_MUTE: ContextVar[bool] = ContextVar(
    "tcl_udp_ac_inline_beep_mute", default=False
)


def is_inline_beep_mute_active() -> bool:
    """Return True when the active command scope requests inline beep mute."""
    return bool(_INLINE_BEEP_MUTE.get())


@contextlib.contextmanager
def inline_beep_mute_scope(*, mute: bool) -> Iterator[None]:
    """Propagate whether outbound commands in this async context mute beeps."""
    token = _INLINE_BEEP_MUTE.set(bool(mute))
    try:
        yield
    finally:
        _INLINE_BEEP_MUTE.reset(token)


class VerificationPolicy(StrEnum):
    """How a command transaction should verify device application."""

    NONE = "none"
    STATUS_MATCH = "status_match"


class TransactionOutcome(StrEnum):
    """Result level for a command transaction."""

    APPLIED = "applied"
    CLOUD_ONLY_OR_IGNORED = "cloud_only_or_ignored"
    FAILED = "failed"


class CommandTransport(StrEnum):
    """Transport family required by a command bundle."""

    LEGACY_XML = "legacy_xml"
    TSL_PROPERTY = "tsl_property"


class TransportAttempt(StrEnum):
    """Result of attempting one concrete command transport."""

    SKIPPED = "skipped"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True)
class TransportDelivery:
    """Per-transport delivery result for one command intent."""

    cloud: TransportAttempt = TransportAttempt.SKIPPED
    udp: TransportAttempt = TransportAttempt.SKIPPED

    @property
    def accepted(self) -> bool:
        """Return whether at least one transport accepted the command."""
        return TransportAttempt.ACCEPTED in (self.cloud, self.udp)

    @property
    def outcome(self) -> str:
        """Return a stable summary for events and diagnostics."""
        if self.cloud == self.udp == TransportAttempt.ACCEPTED:
            return "accepted_by_both"
        if self.cloud == TransportAttempt.ACCEPTED:
            return "accepted_by_cloud"
        if self.udp == TransportAttempt.ACCEPTED:
            return "accepted_by_udp"
        return "not_sent"

    def as_dict(self) -> dict[str, str]:
        """Return each concrete transport attempt."""
        return {"cloud": self.cloud.value, "udp": self.udp.value}


@dataclass(frozen=True)
class CommandReceipt:
    """Transport result and state projection for one command intent."""

    intent: str
    expected_status: Mapping[str, Any]
    delivery: TransportDelivery
    status_tolerances: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Isolate and freeze the expected status projection."""
        values = deepcopy(dict(self.expected_status))
        object.__setattr__(self, "expected_status", MappingProxyType(values))
        object.__setattr__(
            self, "status_tolerances", MappingProxyType(dict(self.status_tolerances))
        )


@dataclass(frozen=True)
class TransactionResult:
    """Verification result for a command transaction."""

    intent: str
    outcome: TransactionOutcome
    transport_accepted: bool
    matches: dict[str, str]
    mismatches: dict[str, dict[str, str]]
    status_after: dict[str, Any]


@dataclass(frozen=True)
class CaptureEvidence:
    """Traceability from implementation behavior back to capture evidence."""

    level: str
    source: str
    rationale: str


@dataclass(frozen=True)
class TclCommandBundle:
    """A grouped TCL command payload produced by a protocol profile."""

    intent: str
    payload: dict[str, Any]
    evidence: CaptureEvidence
    requires_power_on: bool
    expected_status: dict[str, Any]
    transport: CommandTransport = CommandTransport.LEGACY_XML
    module_id: str | None = None
    source_type: str | None = None
    status_tolerances: dict[str, float] = field(default_factory=dict)

    def to_command_items(self) -> list[tuple[str, str]]:
        """Convert protocol fields to integration command item names."""
        command_map = {
            "turnOn": "TurnOn",
            "baseMode": "BaseMode",
            "setTemp": "SetTemp",
            "degreeH": "DegreeH",
            "windSpd": "WindSpeed",
            "optSuper": "Opt_super",
            "optECO": "Opt_ECO",
            "optHealthy": "OptHealthy",
            "optSleepMd": "Opt_sleepMode",
            "optHeat": "OptHeat",
            "optDisplay": "OptDisplay",
            "beepEn": "BeepEnable",
            "directH": "WindDirection_H",
            "directV": "WindDirection_V",
            "optSolidWd": "OptSolidWd",
        }
        return [
            (command_map.get(key, key), str(value))
            for key, value in self.payload.items()
        ]


@dataclass(frozen=True)
class TclCommandTransaction:
    """A command payload plus the status projection needed to verify it."""

    intent: str
    payload: dict[str, str]
    evidence: CaptureEvidence
    expected_status_projection: dict[str, Any]
    verification_policy: VerificationPolicy = VerificationPolicy.STATUS_MATCH

    def to_command_items(self) -> list[tuple[str, str]]:
        """Convert payload fields to cloud command item names."""
        return TclCommandBundle(
            intent=self.intent,
            payload=self.payload,
            evidence=self.evidence,
            requires_power_on=False,
            expected_status=self.expected_status_projection,
        ).to_command_items()

    def classify_result(
        self,
        *,
        transport_accepted: bool,
        status_after: dict[str, Any],
    ) -> TransactionResult:
        """Classify a transaction without equating transport success with apply."""
        if not transport_accepted:
            return TransactionResult(
                intent=self.intent,
                outcome=TransactionOutcome.FAILED,
                transport_accepted=False,
                matches={},
                mismatches={},
                status_after=status_after,
            )

        matches: dict[str, str] = {}
        mismatches: dict[str, dict[str, str]] = {}
        if self.verification_policy == VerificationPolicy.STATUS_MATCH:
            for key, expected in self.expected_status_projection.items():
                actual = str(status_after.get(key, "?"))
                expected_str = str(expected)
                if actual == expected_str:
                    matches[key] = actual
                else:
                    mismatches[key] = {
                        "expected": expected_str,
                        "actual": actual,
                    }

        outcome = (
            TransactionOutcome.APPLIED
            if not mismatches
            else TransactionOutcome.CLOUD_ONLY_OR_IGNORED
        )
        return TransactionResult(
            intent=self.intent,
            outcome=outcome,
            transport_accepted=True,
            matches=matches,
            mismatches=mismatches,
            status_after=status_after,
        )
