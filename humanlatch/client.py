"""HumanLatch Python SDK — human-in-the-loop control plane for AI agents."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional

import requests


class HumanLatchError(Exception):
    """Raised when the HumanLatch API returns an error."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class HumanLatchDecision:
    id: str
    status: str  # approved_auto | approved_manual | pending_approval | blocked | rejected | cancelled
    risk_score: int
    summary: Optional[str] = None

    def is_approved(self) -> bool:
        return self.status in ("approved_auto", "approved_manual")

    def requires_approval(self) -> bool:
        return self.status == "pending_approval"

    def is_blocked(self) -> bool:
        return self.status in ("blocked", "rejected")


class HumanLatchClient:
    """Client for the HumanLatch control plane API.

    Args:
        api_key: Your workspace API key (starts with hl_).
        workspace_id: Your workspace UUID.
        base_url: API base URL. Defaults to the hosted cloud API.

    Example::

        from humanlatch import HumanLatchClient

        hl = HumanLatchClient(
            api_key="hl_your_key",
            workspace_id="your-workspace-id",
        )

        decision = hl.propose(
            action_type="database.delete",
            target="users-table",
            summary="Delete inactive users older than 2 years",
            context={"environment": "production"},
        )

        if decision.is_approved():
            run_delete()
        elif decision.requires_approval():
            print(f"Waiting for human approval: {decision.id}")
        else:
            raise RuntimeError("Blocked by policy")
    """

    def __init__(
        self,
        api_key: str,
        workspace_id: str,
        base_url: str = "https://api.humanlatch.verdictlayer.com",
        timeout: int = 30,
    ):
        self.workspace_id = workspace_id
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "humanlatch-python/0.1.0",
            }
        )

    def propose(
        self,
        action_type: str,
        target: str,
        summary: str,
        payload: Optional[dict[str, Any]] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> HumanLatchDecision:
        """Propose an action for policy evaluation.

        Sends the action to HumanLatch before execution. Returns a decision
        indicating whether the action is approved, pending human review, or blocked.

        Args:
            action_type: Dot-namespaced action type (e.g. ``aws.iam.policy_change``).
            target: The resource or entity being acted on.
            summary: Human-readable description shown to approvers.
            payload: Optional structured data about the action.
            context: Optional context dict (``environment``, ``requested_by``, etc.).

        Returns:
            A :class:`HumanLatchDecision` with ``status`` and ``risk_score``.

        Raises:
            HumanLatchError: If the API returns a non-2xx response.
        """
        body: dict[str, Any] = {
            "action_type": action_type,
            "target": target,
            "summary": summary,
        }
        if payload:
            body["payload"] = payload
        if context:
            body["context"] = context

        resp = self._session.post(
            f"{self.base_url}/api/v1/actions/propose",
            json=body,
            params={"workspace_id": self.workspace_id},
            timeout=self.timeout,
        )

        if not resp.ok:
            raise HumanLatchError(
                f"HumanLatch API error: {resp.status_code} {resp.text}",
                status_code=resp.status_code,
            )

        data = resp.json()
        return HumanLatchDecision(
            id=data["id"],
            status=data["status"],
            risk_score=data["risk_score"],
            summary=data.get("summary"),
        )

    def get(self, action_id: str) -> HumanLatchDecision:
        """Fetch the current status of a previously proposed action.

        Useful for polling ``pending_approval`` actions until a human decides.

        Args:
            action_id: The UUID returned by :meth:`propose`.

        Returns:
            Updated :class:`HumanLatchDecision`.
        """
        resp = self._session.get(
            f"{self.base_url}/api/v1/actions/{action_id}",
            params={"workspace_id": self.workspace_id},
            timeout=self.timeout,
        )
        if not resp.ok:
            raise HumanLatchError(
                f"HumanLatch API error: {resp.status_code} {resp.text}",
                status_code=resp.status_code,
            )
        data = resp.json()
        return HumanLatchDecision(
            id=data["id"],
            status=data["status"],
            risk_score=data["risk_score"],
            summary=data.get("summary"),
        )

    def wait_for_decision(
        self,
        action_id: str,
        poll_interval: float = 5.0,
        timeout: float = 300.0,
    ) -> HumanLatchDecision:
        """Poll until a pending action is decided or the timeout is reached.

        Args:
            action_id: The UUID of the pending action.
            poll_interval: Seconds between polls. Default 5.
            timeout: Maximum seconds to wait. Default 300 (5 minutes).

        Returns:
            Final :class:`HumanLatchDecision` once decided.

        Raises:
            TimeoutError: If the action is still pending after ``timeout`` seconds.
            HumanLatchError: If the API returns an error.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            decision = self.get(action_id)
            if not decision.requires_approval():
                return decision
            time.sleep(poll_interval)
        raise TimeoutError(
            f"Action {action_id} still pending after {timeout}s"
        )
