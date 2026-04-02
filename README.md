# humanlatch-py

Python SDK for [HumanLatch](https://humanlatch.verdictlayer.com) — the human-in-the-loop control plane for AI agents.

## Install

```bash
pip install humanlatch
```

## Quick start

```python
from humanlatch import HumanLatchClient

hl = HumanLatchClient(
    api_key="hl_your_key_here",
    workspace_id="your-workspace-id",
)

decision = hl.propose(
    action_type="database.delete",
    target="users-table",
    summary="Delete inactive users older than 2 years",
    payload={"older_than_days": 730},
    context={"environment": "production", "requested_by": "agent:cleanup-bot"},
)

if decision.is_approved():
    run_delete()
elif decision.requires_approval():
    print(f"Pending human approval: {decision.id}")
    final = hl.wait_for_decision(decision.id)
    if final.is_approved():
        run_delete()
else:
    raise RuntimeError(f"Blocked by policy: {decision.status}")
```

## Self-hosted (CE)

Point `base_url` at your own deployment:

```python
hl = HumanLatchClient(
    api_key="hl_your_key",
    workspace_id="your-workspace-id",
    base_url="http://localhost:8000",
)
```

## Examples

| File | Description |
|---|---|
| [`examples/hello_world.py`](examples/hello_world.py) | Basic propose + wait flow |
| [`examples/support_bot.py`](examples/support_bot.py) | Customer support refund threshold |
| [`examples/arduino/robot_arm.ino`](examples/arduino/robot_arm.ino) | ESP32/ESP8266 robot arm motion approval |

## Decision statuses

| Status | Meaning |
|---|---|
| `approved_auto` | Policy approved it automatically |
| `approved_manual` | A human approved it in the dashboard |
| `pending_approval` | Waiting for a human decision |
| `blocked` | Policy blocked it — do not execute |
| `rejected` | A human rejected it |

## Links

- Product: [humanlatch.verdictlayer.com](https://humanlatch.verdictlayer.com)
- App: [app.humanlatch.verdictlayer.com](https://app.humanlatch.verdictlayer.com)
- Developer docs: [humanlatch.verdictlayer.com/developers](https://humanlatch.verdictlayer.com/developers)
