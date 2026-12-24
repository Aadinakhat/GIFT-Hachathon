"""Rule-based transaction detection module (Person 2).

MVP / DEMO NOTE:
This is a baseline implementation matching Person 2's fixed public interface
so the full AML Sentinel backend can run end-to-end immediately.
Thresholds are demonstration values only—not regulatory standards—and alerts
do not prove money laundering. Replace this package with Person 2's final
module whenever it is ready.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

LARGE_AMOUNT_THRESHOLD: float = 10000.0
CRITICAL_AMOUNT_THRESHOLD: float = 50000.0
NEAR_THRESHOLD_LOW: float = 9000.0
RAPID_REPEAT_WINDOW_SECONDS: int = 3600  # 1 hour


def _build_alert(
    alert_id: str,
    rule_name: str,
    severity: str,
    involved_accounts: list[str],
    transaction_ids: list[str],
    reason: str,
    evidence: dict[str, Any],
) -> dict[str, Any]:
    return {
        "alert_id": alert_id,
        "source": "rule",
        "rule_name": rule_name,
        "severity": severity,
        "involved_accounts": involved_accounts,
        "transaction_ids": transaction_ids,
        "reason": reason,
        "evidence": evidence,
    }


def run_rule_checks(transactions: pd.DataFrame) -> list[dict[str, Any]]:
    """Run demonstration rule checks over a cleaned transaction DataFrame.

    Rules included:
    - ``large_transaction``: amount >= 10,000 (HIGH) or >= 50,000 (CRITICAL)
    - ``near_threshold_transfer``: 9,000 <= amount < 10,000 (MEDIUM)
    - ``rapid_repeat_pair``: same sender -> receiver >= 2 times within 1 hour (HIGH)
    - ``self_transfer``: sender_id == receiver_id (LOW)
    """
    if transactions is None or len(transactions) == 0:
        return []

    df = transactions.copy()
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["_parsed_ts"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)

    alerts: list[dict[str, Any]] = []
    counter = 1

    def next_id() -> str:
        nonlocal counter
        alert_id = f"RULE-{counter:04d}"
        counter += 1
        return alert_id

    for row in df.itertuples(index=False):
        tx_id = str(row.transaction_id)
        sender = str(row.sender_id)
        receiver = str(row.receiver_id)
        amount = float(row.amount) if pd.notna(row.amount) else 0.0
        currency = str(row.currency)
        accounts = [sender] if sender == receiver else [sender, receiver]

        # Rule 1: Large transaction
        if amount >= CRITICAL_AMOUNT_THRESHOLD:
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="large_transaction",
                    severity="CRITICAL",
                    involved_accounts=accounts,
                    transaction_ids=[tx_id],
                    reason=(
                        f"Transaction {tx_id} amount ({amount:.2f} {currency}) "
                        f"meets demo critical threshold ({CRITICAL_AMOUNT_THRESHOLD:.2f})."
                    ),
                    evidence={
                        "amount": amount,
                        "currency": currency,
                        "threshold": CRITICAL_AMOUNT_THRESHOLD,
                    },
                )
            )
        elif amount >= LARGE_AMOUNT_THRESHOLD:
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="large_transaction",
                    severity="HIGH",
                    involved_accounts=accounts,
                    transaction_ids=[tx_id],
                    reason=(
                        f"Transaction {tx_id} amount ({amount:.2f} {currency}) "
                        f"meets demo large-transfer threshold ({LARGE_AMOUNT_THRESHOLD:.2f})."
                    ),
                    evidence={
                        "amount": amount,
                        "currency": currency,
                        "threshold": LARGE_AMOUNT_THRESHOLD,
                    },
                )
            )
        # Rule 2: Near-threshold transfer (demo structuring indicator)
        elif NEAR_THRESHOLD_LOW <= amount < LARGE_AMOUNT_THRESHOLD:
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="near_threshold_transfer",
                    severity="MEDIUM",
                    involved_accounts=accounts,
                    transaction_ids=[tx_id],
                    reason=(
                        f"Transaction {tx_id} amount ({amount:.2f} {currency}) "
                        f"falls just below the demo threshold ({LARGE_AMOUNT_THRESHOLD:.2f})."
                    ),
                    evidence={
                        "amount": amount,
                        "currency": currency,
                        "range_low": NEAR_THRESHOLD_LOW,
                        "range_high": LARGE_AMOUNT_THRESHOLD,
                    },
                )
            )

        # Rule 3: Self-transfer
        if sender == receiver:
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="self_transfer",
                    severity="LOW",
                    involved_accounts=[sender],
                    transaction_ids=[tx_id],
                    reason=f"Account {sender} transferred funds to itself in {tx_id}.",
                    evidence={"amount": amount, "currency": currency},
                )
            )

    # Rule 4: Rapid repeat transfers between the same sender/receiver pair
    valid_ts = df.dropna(subset=["_parsed_ts"]).sort_values("_parsed_ts")
    for (sender, receiver), group in valid_ts.groupby(["sender_id", "receiver_id"]):
        if len(group) < 2:
            continue
        span_seconds = (
            group["_parsed_ts"].iloc[-1] - group["_parsed_ts"].iloc[0]
        ).total_seconds()
        if span_seconds <= RAPID_REPEAT_WINDOW_SECONDS:
            tx_ids = [str(tx) for tx in group["transaction_id"].tolist()]
            sender_str = str(sender)
            receiver_str = str(receiver)
            accounts = (
                [sender_str]
                if sender_str == receiver_str
                else [sender_str, receiver_str]
            )
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="rapid_repeat_pair",
                    severity="HIGH",
                    involved_accounts=accounts,
                    transaction_ids=tx_ids,
                    reason=(
                        f"{len(tx_ids)} transfers from {sender_str} to {receiver_str} "
                        f"occurred within {int(span_seconds)} seconds."
                    ),
                    evidence={
                        "transfer_count": len(tx_ids),
                        "window_seconds": int(span_seconds),
                        "max_window_seconds": RAPID_REPEAT_WINDOW_SECONDS,
                    },
                )
            )

    return alerts
