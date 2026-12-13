"""Conceptual ServiceNow alignment adapter (mock by default).

CareLoop is NOT built on ServiceNow. Unless SERVICENOW_MODE=live and valid
environment variables are configured and verified, this module returns clearly
labelled mock responses and never claims an active ServiceNow connection.
"""
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.core.config import get_settings


@dataclass
class ServiceNowDispatchResult:
    mode: str
    connected: bool
    external_id: str | None
    table: str
    message: str
    timestamp: str


class ServiceNowAdapter(Protocol):
    def sync_case(self, case_id: int, student_code: str, tier: str, routed_role: str) -> ServiceNowDispatchResult: ...
    def status(self) -> dict: ...


class MockServiceNowAdapter:
    def status(self) -> dict:
        return {
            "mode": "mock",
            "connected": False,
            "notice": "Not connected to a ServiceNow instance in this prototype. Conceptual alignment adapter only.",
            "table_mapping": {
                "students": "u_careloop_student",
                "weekly_signals": "u_careloop_signal",
                "cases": "u_careloop_case (extends task)",
                "routing_rules": "Flow Designer Decision Table",
                "sla_timers": "contract_sla (24h / 72h / 7d)",
                "acls": "Role-based ACLs + Scoped Counselling Table",
            },
        }

    def sync_case(self, case_id: int, student_code: str, tier: str, routed_role: str) -> ServiceNowDispatchResult:
        return ServiceNowDispatchResult(
            mode="mock",
            connected=False,
            external_id=f"MOCK-SN-CASE-{case_id:05d}",
            table="u_careloop_case",
            message=f"Simulated ServiceNow Task payload for {student_code} ({tier} -> {routed_role}). No external call made.",
            timestamp=datetime.now(UTC).isoformat(),
        )


def get_servicenow_adapter() -> ServiceNowAdapter:
    settings = get_settings()
    if settings.SERVICENOW_MODE == "live" and settings.SERVICENOW_INSTANCE_URL:
        # Live integration is intentionally unimplemented without real instance credentials
        return MockServiceNowAdapter()
    return MockServiceNowAdapter()


def get_conceptual_mapping_payload() -> dict:
    adapter = get_servicenow_adapter()
    payload = adapter.status()
    payload["sample_dispatch"] = asdict(
        adapter.sync_case(case_id=1, student_code="S001", tier="urgent", routed_role="counsellor")
    )
    return payload
