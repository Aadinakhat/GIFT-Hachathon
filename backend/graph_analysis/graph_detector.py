"""Explainable graph checks. Alerts are for human review, not proof of crime."""

import hashlib
import json
import warnings

import networkx as nx
import pandas as pd

from backend.graph_analysis.graph_builder import build_transaction_graph


def run_graph_checks(
    transactions: pd.DataFrame,
    *,
    min_cycle_length: int = 3,
    max_cycle_length: int = 4,
    cycle_window_hours: float = 72,
    max_cycles: int = 1000,
    pass_through_window_hours: float = 24,
    min_incoming_amount: float = 10_000,
    min_forward_ratio: float = 0.80,
    max_forward_ratio: float = 1.05,
    min_pass_through_events: int = 2,
) -> list[dict]:
    """Run all graph checks and return a list of alert dictionaries."""
    if not 2 <= min_cycle_length <= max_cycle_length:
        raise ValueError("Need 2 <= min_cycle_length <= max_cycle_length")

    full_graph = build_transaction_graph(transactions)
    alerts: list[dict] = []

    for currency, graph in _split_by_currency(full_graph).items():
        alerts += _find_cycles(
            graph, currency, min_cycle_length, max_cycle_length,
            cycle_window_hours, max_cycles,
        )
        alerts += _find_pass_through(
            graph, currency, pass_through_window_hours, min_incoming_amount,
            min_forward_ratio, max_forward_ratio, min_pass_through_events,
        )

    return sorted(alerts, key=lambda a: (a["rule_name"], a["alert_id"]))


def _split_by_currency(graph: nx.MultiDiGraph) -> dict:
    """Keep successful, non-self transfers, with one graph per currency."""
    graphs: dict = {}
    for sender, receiver, data in graph.edges(data=True):
        if data["status"] != "SUCCESS" or sender == receiver:
            continue
        currency_graph = graphs.setdefault(data["currency"], nx.MultiDiGraph())
        currency_graph.add_edge(sender, receiver, **data)
    return dict(sorted(graphs.items()))


def _by_time(transfer: dict) -> tuple:
    return transfer["timestamp"], transfer["transaction_id"]


def _describe(transfer: dict) -> dict:
    """Make a JSON-safe copy of one transaction."""
    return {
        "transaction_id": transfer["transaction_id"],
        "sender_id": transfer["sender_id"],
        "receiver_id": transfer["receiver_id"],
        "amount": transfer["amount"],
        "timestamp": transfer["timestamp"].isoformat(),
        "transaction_type": transfer["transaction_type"],
    }


def _make_alert(rule_name, severity, accounts, transfers, reason, evidence) -> dict:
    accounts = sorted(accounts)
    transaction_ids = [t["transaction_id"] for t in sorted(transfers, key=_by_time)]
    # The same input always produces the same alert_id.
    fingerprint = json.dumps([rule_name, evidence["currency"], accounts, transaction_ids])
    digest = hashlib.sha1(fingerprint.encode()).hexdigest()[:12]
    return {
        "alert_id": f"GRAPH-{digest}",
        "source": "graph",
        "rule_name": rule_name,
        "severity": severity,
        "involved_accounts": accounts,
        "transaction_ids": transaction_ids,
        "reason": reason,
        "evidence": evidence,
    }


def _time_ordered_chains(graph, cycle: list, window: pd.Timedelta) -> list:
    """Find transfer chains that go round the cycle in time order."""
    chains = []
    for start in range(len(cycle)):  # money could start at any account
        path = cycle[start:] + cycle[:start]
        hops = [
            sorted(graph[a][b].values(), key=_by_time)
            for a, b in zip(path, path[1:] + path[:1])
        ]
        for first in hops[0]:
            chain = [first]
            for options in hops[1:]:
                following = next(
                    (t for t in options if t["timestamp"] >= chain[-1]["timestamp"]),
                    None,
                )
                if following is None:
                    break
                chain.append(following)
            complete = len(chain) == len(hops)
            if complete and chain[-1]["timestamp"] - chain[0]["timestamp"] <= window:
                chains.append(chain)
    return chains


def _find_cycles(graph, currency, min_length, max_length, window_hours, max_cycles):
    # A simple graph avoids finding the same account cycle once per transaction.
    simple = nx.DiGraph()
    simple.add_edges_from(sorted(set(graph.edges())))
    window = pd.Timedelta(hours=window_hours)
    alerts = []

    cycles = nx.simple_cycles(simple, length_bound=max_length)
    for number, cycle in enumerate(cycles, start=1):
        if number > max_cycles:
            warnings.warn(f"Cycle search stopped after {max_cycles} cycles")
            break
        if len(cycle) < min_length:
            continue

        first = cycle.index(min(cycle))
        cycle = cycle[first:] + cycle[:first]
        chains = _time_ordered_chains(graph, cycle, window)
        if not chains:
            continue

        used = {t["transaction_id"]: t for chain in chains for t in chain}
        fastest = min(chains, key=lambda c: c[-1]["timestamp"] - c[0]["timestamp"])
        duration = fastest[-1]["timestamp"] - fastest[0]["timestamp"]
        path = [t["sender_id"] for t in fastest] + [fastest[-1]["receiver_id"]]

        alerts.append(_make_alert(
            "circular_flow",
            "HIGH",
            cycle,
            list(used.values()),
            f"Funds moved in a loop {' -> '.join(path)} within "
            f"{window_hours} hours. This pattern needs human review.",
            {
                "currency": currency,
                "cycle_path": path,
                "cycle_length": len(cycle),
                "fastest_loop_hours": round(duration.total_seconds() / 3600, 2),
                "transactions": [_describe(t) for t in sorted(used.values(), key=_by_time)],
                "criteria": {
                    "min_cycle_length": min_length,
                    "max_cycle_length": max_length,
                    "window_hours": window_hours,
                    "time_ordered": True,
                },
            },
        ))
    return alerts


def _find_pass_through(
    graph, currency, window_hours, min_amount, min_ratio, max_ratio, min_events
):
    window = pd.Timedelta(hours=window_hours)
    alerts = []

    for account in sorted(graph.nodes):
        incoming = sorted(
            (d for _, _, d in graph.in_edges(account, data=True)), key=_by_time
        )
        outgoing = sorted(
            (d for _, _, d in graph.out_edges(account, data=True)), key=_by_time
        )
        used_ids: set = set()  # one outgoing transfer can only be matched once
        events = []

        for received in incoming:
            if received["amount"] < min_amount:
                continue
            forwarded, total = [], 0.0
            for sent in outgoing:
                delay = sent["timestamp"] - received["timestamp"]
                if (
                    sent["transaction_id"] in used_ids
                    or sent["receiver_id"] == received["sender_id"]  # possible refund
                    or not pd.Timedelta(0) < delay <= window
                    or total + sent["amount"] > received["amount"] * max_ratio
                ):
                    continue
                forwarded.append(sent)
                total += sent["amount"]
                if total >= received["amount"] * min_ratio:
                    break
            if total >= received["amount"] * min_ratio:
                used_ids.update(t["transaction_id"] for t in forwarded)
                events.append((received, forwarded, total))

        if len(events) < min_events:
            continue

        transfers = [t for received, forwarded, _ in events for t in [received, *forwarded]]
        # An ID can appear twice if money received was also forwarded money.
        transfers = list({t["transaction_id"]: t for t in transfers}.values())
        accounts = {t["sender_id"] for t in transfers} | {t["receiver_id"] for t in transfers}

        alerts.append(_make_alert(
            "pass_through",
            "MEDIUM",
            accounts,
            transfers,
            f"Account {account} quickly forwarded most of the money it received "
            f"on {len(events)} occasions. This pattern needs human review.",
            {
                "currency": currency,
                "intermediary_account": account,
                "events": [
                    {
                        "received": _describe(received),
                        "forwarded": [_describe(t) for t in forwarded],
                        "forward_ratio": round(total / received["amount"], 3),
                    }
                    for received, forwarded, total in events
                ],
                "criteria": {
                    "window_hours": window_hours,
                    "min_incoming_amount": min_amount,
                    "min_forward_ratio": min_ratio,
                    "max_forward_ratio": max_ratio,
                    "min_events": min_events,
                },
            },
        ))
    return alerts