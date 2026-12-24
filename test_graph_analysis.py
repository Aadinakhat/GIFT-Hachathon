import pandas as pd
import pytest

from Backend.graph_analysis.graph_builder import REQUIRED_COLUMNS, build_transaction_graph
from Backend.graph_analysis.graph_detector import run_graph_checks


def make_df(rows, status="SUCCESS"):
    """Each row is (transaction_id, sender, receiver, amount, hour)."""
    start = pd.Timestamp("2026-01-01 00:00:00")
    return pd.DataFrame(
        [
            [tx, s, r, amount, start + pd.Timedelta(hours=hour), "UPI", "INR", status]
            for tx, s, r, amount, hour in rows
        ],
        columns=REQUIRED_COLUMNS,
    )


CYCLE = [("T1", "A", "B", 500, 0), ("T2", "B", "C", 500, 1), ("T3", "C", "A", 500, 2)]


def test_known_cycle():
    alerts = run_graph_checks(make_df(CYCLE))
    assert len(alerts) == 1
    assert alerts[0]["rule_name"] == "circular_flow"
    assert alerts[0]["involved_accounts"] == ["A", "B", "C"]
    assert alerts[0]["transaction_ids"] == ["T1", "T2", "T3"]


def test_no_cycle():
    rows = [("T1", "A", "B", 500, 0), ("T2", "B", "C", 500, 1), ("T3", "A", "C", 500, 2)]
    assert run_graph_checks(make_df(rows)) == []


def test_multiple_transfers_on_same_edge():
    df = make_df([
        ("T1", "A", "B", 500, 0), ("T2", "A", "B", 700, 1),
        ("T3", "B", "C", 500, 2), ("T4", "C", "A", 500, 3),
    ])
    assert build_transaction_graph(df).number_of_edges("A", "B") == 2
    assert run_graph_checks(df)[0]["transaction_ids"] == ["T1", "T2", "T3", "T4"]


def test_empty_input():
    assert run_graph_checks(pd.DataFrame()) == []
    assert run_graph_checks(pd.DataFrame(columns=REQUIRED_COLUMNS)) == []


def test_disconnected_components():
    alerts = run_graph_checks(make_df(CYCLE + [("T4", "X", "Y", 500, 3)]))
    assert len(alerts) == 1
    assert "X" not in alerts[0]["involved_accounts"]


def test_self_transfer_is_stored_but_not_flagged():
    df = make_df([("T1", "A", "A", 50_000, 0)])
    assert build_transaction_graph(df).number_of_edges() == 1
    assert run_graph_checks(df) == []


def test_pass_through():
    alerts = run_graph_checks(make_df([
        ("T1", "A", "B", 20_000, 0), ("T2", "B", "C", 19_000, 1),
        ("T3", "D", "B", 30_000, 10), ("T4", "B", "E", 29_000, 11),
    ]))
    assert len(alerts) == 1
    assert alerts[0]["evidence"]["intermediary_account"] == "B"


def test_many_connections_alone_is_not_flagged():
    rows = [(f"T{i}", f"A{i}", "HUB", 50_000, i) for i in range(10)]
    assert run_graph_checks(make_df(rows)) == []


def test_cycle_in_wrong_time_order_is_not_flagged():
    rows = [("T1", "A", "B", 500, 2), ("T2", "B", "C", 500, 1), ("T3", "C", "A", 500, 0)]
    assert run_graph_checks(make_df(rows)) == []


def test_failed_transactions_are_ignored():
    assert run_graph_checks(make_df(CYCLE, status="FAILED")) == []


def test_missing_column_raises_error():
    with pytest.raises(ValueError):
        run_graph_checks(make_df(CYCLE).drop(columns=["amount"]))