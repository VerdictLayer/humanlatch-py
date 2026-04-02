"""
HumanLatch Python SDK — Hello World

Install:
    pip install humanlatch

Set env vars:
    export HUMANLATCH_API_KEY=hl_your_key_here
    export HUMANLATCH_WORKSPACE_ID=your-workspace-id
"""

import os
from humanlatch import HumanLatchClient, HumanLatchError

hl = HumanLatchClient(
    api_key=os.environ["HUMANLATCH_API_KEY"],
    workspace_id=os.environ["HUMANLATCH_WORKSPACE_ID"],
)

try:
    decision = hl.propose(
        action_type="database.delete",
        target="users-table",
        summary="Delete inactive users older than 2 years",
        payload={"older_than_days": 730, "estimated_rows": 1400},
        context={"environment": "production", "requested_by": "agent:cleanup-bot"},
    )

    print(f"Decision: {decision.status}  (risk score: {decision.risk_score})")

    if decision.is_approved():
        print("Approved — executing.")
        # run_delete()

    elif decision.requires_approval():
        print(f"Waiting for human approval (action id: {decision.id})")
        final = hl.wait_for_decision(decision.id, poll_interval=5, timeout=300)
        if final.is_approved():
            print("Human approved — executing.")
            # run_delete()
        else:
            print(f"Human rejected: {final.status}")

    else:
        print(f"Blocked by policy: {decision.status}")

except HumanLatchError as e:
    print(f"API error ({e.status_code}): {e}")
