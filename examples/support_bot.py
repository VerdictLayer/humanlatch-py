"""
HumanLatch example — Customer support bot with refund threshold.

The bot handles refunds under $100 automatically.
Refunds over $100 are proposed to HumanLatch, which routes them
to a human approver if the risk score warrants it.
"""

import os
from humanlatch import HumanLatchClient

hl = HumanLatchClient(
    api_key=os.environ["HUMANLATCH_API_KEY"],
    workspace_id=os.environ["HUMANLATCH_WORKSPACE_ID"],
)


def handle_refund_request(order_id: str, amount: float, customer_id: str):
    if amount < 100:
        issue_refund(order_id, amount)
        print(f"Auto-refunded ${amount} for {order_id}")
        return

    decision = hl.propose(
        action_type="support.refund.issue",
        target=order_id,
        summary=f"Issue ${amount} refund requested by customer {customer_id}",
        payload={"amount": amount, "currency": "USD", "customer_id": customer_id},
        context={
            "environment": "production",
            "requested_by": "agent:support-bot",
            "domain": "chatbot",
        },
    )

    if decision.is_approved():
        issue_refund(order_id, amount)
        print(f"Policy approved ${amount} refund for {order_id}")

    elif decision.requires_approval():
        print(f"Refund of ${amount} for {order_id} is pending human approval.")
        print(f"Action ID: {decision.id} — approver will review in dashboard.")

    else:
        print(f"Refund blocked by policy for {order_id}: {decision.status}")


def issue_refund(order_id: str, amount: float):
    print(f"[mock] Issuing ${amount} refund for order {order_id}")


if __name__ == "__main__":
    handle_refund_request("order-10428", 850.00, "cust_2041")
    handle_refund_request("order-10429", 45.00, "cust_2042")
