"""Graph-based transaction analysis module (Person 3).

MVP / DEMO NOTE:
This is a baseline implementation matching Person 3's fixed public interface
so the full AML Sentinel backend can run end-to-end immediately.
Findings are demonstration graph patterns only—they do not prove money
laundering. Replace this package with Person 3's final module whenever ready.
"""

from __future__ import annotations

from typing import Any

import networkx as nx
import pandas as pd

FAN_THRESHOLD: int = 3
MAX_CYCLE_LENGTH: int = 6
MAX_CYCLES_REPORTED: int = 10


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
        "source": "graph",
        "rule_name": rule_name,
        "severity": severity,
        "involved_accounts": involved_accounts,
        "transaction_ids": transaction_ids,
        "reason": reason,
        "evidence": evidence,
    }


def run_graph_checks(transactions: pd.DataFrame) -> list[dict[str, Any]]:
    """Analyze transaction flow relationships using a NetworkX directed graph.

    Patterns checked:
    - ``circular_flow_cycle``: directed cycles of length 2..6 (CRITICAL)
    - ``high_fan_out``: account sending to >= 3 unique receivers (MEDIUM)
    - ``high_fan_in``: account receiving from >= 3 unique senders (MEDIUM)
    """
    if transactions is None or len(transactions) == 0:
        return []

    graph = nx.DiGraph()
    for row in transactions.itertuples(index=False):
        sender = str(row.sender_id)
        receiver = str(row.receiver_id)
        tx_id = str(row.transaction_id)
        amount = float(row.amount) if pd.notna(row.amount) else 0.0

        if graph.has_edge(sender, receiver):
            edge = graph[sender][receiver]
            edge["transaction_ids"].append(tx_id)
            edge["total_amount"] += amount
        else:
            graph.add_edge(
                sender,
                receiver,
                transaction_ids=[tx_id],
                total_amount=amount,
            )

    alerts: list[dict[str, Any]] = []
    counter = 1

    def next_id() -> str:
        nonlocal counter
        alert_id = f"GRAPH-{counter:04d}"
        counter += 1
        return alert_id

    # 1. Circular flow cycles (ignore length-1 self-loops handled by rule checks).
    cycles_found = 0
    for cycle in nx.simple_cycles(graph, length_bound=MAX_CYCLE_LENGTH):
        if len(cycle) < 2:
            continue
        cycles_found += 1
        if cycles_found > MAX_CYCLES_REPORTED:
            break

        cycle_tx_ids: list[str] = []
        total_amount = 0.0
        for idx, src in enumerate(cycle):
            dst = cycle[(idx + 1) % len(cycle)]
            edge = graph[src][dst]
            cycle_tx_ids.extend(edge["transaction_ids"])
            total_amount += edge["total_amount"]

        cycle_path = " -> ".join(cycle + [cycle[0]])
        alerts.append(
            _build_alert(
                alert_id=next_id(),
                rule_name="circular_flow_cycle",
                severity="CRITICAL",
                involved_accounts=list(cycle),
                transaction_ids=cycle_tx_ids,
                reason=f"Circular transaction flow detected: {cycle_path}.",
                evidence={
                    "cycle_length": len(cycle),
                    "cycle_path": cycle + [cycle[0]],
                    "total_amount": round(total_amount, 2),
                },
            )
        )

    # 2. High fan-out (one sender -> many unique receivers).
    for node in sorted(graph.nodes()):
        out_neighbors = sorted(graph.successors(node))
        if len(out_neighbors) >= FAN_THRESHOLD:
            tx_ids: list[str] = []
            for dst in out_neighbors:
                tx_ids.extend(graph[node][dst]["transaction_ids"])
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="high_fan_out",
                    severity="MEDIUM",
                    involved_accounts=[str(node)] + [str(n) for n in out_neighbors],
                    transaction_ids=tx_ids,
                    reason=(
                        f"Account {node} sent funds to {len(out_neighbors)} "
                        "distinct receiver accounts."
                    ),
                    evidence={
                        "source_account": str(node),
                        "distinct_receivers": len(out_neighbors),
                        "threshold": FAN_THRESHOLD,
                    },
                )
            )

    # 3. High fan-in (many unique senders -> one receiver).
    for node in sorted(graph.nodes()):
        in_neighbors = sorted(graph.predecessors(node))
        if len(in_neighbors) >= FAN_THRESHOLD:
            tx_ids = []
            for src in in_neighbors:
                tx_ids.extend(graph[src][node]["transaction_ids"])
            alerts.append(
                _build_alert(
                    alert_id=next_id(),
                    rule_name="high_fan_in",
                    severity="MEDIUM",
                    involved_accounts=[str(node)] + [str(n) for n in in_neighbors],
                    transaction_ids=tx_ids,
                    reason=(
                        f"Account {node} received funds from {len(in_neighbors)} "
                        "distinct sender accounts."
                    ),
                    evidence={
                        "target_account": str(node),
                        "distinct_senders": len(in_neighbors),
                        "threshold": FAN_THRESHOLD,
                    },
                )
            )

    return alerts
