"""Turn cleaned transactions into a directed multi-graph."""

import networkx as nx
import pandas as pd

REQUIRED_COLUMNS = [
    "transaction_id", "sender_id", "receiver_id", "amount",
    "timestamp", "transaction_type", "currency", "status",
]


def build_transaction_graph(transactions: pd.DataFrame) -> nx.MultiDiGraph:
    """Build a graph with one edge (arrow) per transaction."""
    graph = nx.MultiDiGraph()

    if transactions is None:
        return graph
    if not isinstance(transactions, pd.DataFrame):
        raise TypeError("transactions must be a pandas DataFrame")
    if transactions.empty:
        return graph

    missing = [c for c in REQUIRED_COLUMNS if c not in transactions.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    data = transactions[REQUIRED_COLUMNS].copy()
    blank = data.isna() | data.astype(str).apply(lambda col: col.str.strip()).eq("")

    data["amount"] = pd.to_numeric(data["amount"], errors="coerce")
    # Timestamps without a time zone are treated as UTC.
    data["timestamp"] = pd.to_datetime(
        data["timestamp"], errors="coerce", utc=True, format="mixed"
    )

    bad = (
        blank.any(axis=1)
        | data["amount"].isna()
        | data["amount"].le(0)
        | data["amount"].eq(float("inf"))
        | data["timestamp"].isna()
        | data["transaction_id"].astype(str).str.strip().duplicated(keep=False)
    )
    # Person 1 should have removed these. Fail loudly instead of dropping them.
    if bad.any():
        positions = [i for i, is_bad in enumerate(bad) if is_bad]
        raise ValueError(f"Invalid rows at positions (starting at 0): {positions}")

    for row in data.itertuples(index=False):
        sender = str(row.sender_id).strip()
        receiver = str(row.receiver_id).strip()
        transaction_id = str(row.transaction_id).strip()
        graph.add_edge(
            sender,
            receiver,
            key=transaction_id,
            transaction_id=transaction_id,
            sender_id=sender,
            receiver_id=receiver,
            amount=float(row.amount),
            timestamp=row.timestamp,
            transaction_type=str(row.transaction_type).strip().upper(),
            currency=str(row.currency).strip().upper(),
            status=str(row.status).strip().upper(),
        )

    return graph