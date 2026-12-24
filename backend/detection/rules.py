
import pandas as pd

# ---------------- CONFIGURATION ----------------

RAPID_WINDOW_MINUTES = 30
RAPID_TRANSFER_RATIO = 0.80

FREQUENCY_WINDOW_MINUTES = 60
FREQUENCY_LIMIT = 5

STRUCTURING_THRESHOLD = 50000
STRUCTURING_MIN_COUNT = 3
STRUCTURING_WINDOW_HOURS = 12

DORMANT_DAYS = 30
DORMANT_ACTIVITY_MINUTES = 60


# ---------------- HELPER FUNCTION ----------------

def prepare_data(transactions):
    required = [
        "transaction_id", "sender_id", "receiver_id",
        "amount", "timestamp", "status"
    ]

    missing = set(required) - set(transactions.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    df = transactions.copy()
    df["timestamp"] = pd.to_datetime(
        df["timestamp"], errors="coerce", utc=True
    )
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    df = df[
        (df["status"] == "SUCCESS") &
        df["timestamp"].notna() &
        df["amount"].notna() &
        (df["amount"] > 0)
    ].copy()

    return df.sort_values("timestamp")


def make_alert(rule_name, account, tx_ids, reason, evidence,
               severity="MEDIUM"):
    return {
        "alert_id": None,
        "source": "rule",
        "rule_name": rule_name,
        "severity": severity,
        "involved_accounts": [account],
        "transaction_ids": list(dict.fromkeys(tx_ids)),
        "reason": reason,
        "evidence": evidence
    }


# ---------------- RULE 1: RAPID MOVEMENT ----------------

def detect_rapid_movement(transactions):
    df = prepare_data(transactions)
    alerts = []

    for account in set(df["receiver_id"].dropna()):
        incoming = df[df["receiver_id"] == account]
        outgoing = df[df["sender_id"] == account]

        for _, received in incoming.iterrows():
            later = outgoing[
                (outgoing["timestamp"] > received["timestamp"]) &
                (outgoing["timestamp"] <= received["timestamp"] +
                 pd.Timedelta(minutes=RAPID_WINDOW_MINUTES))
            ]

            outgoing_total = later["amount"].sum()
            ratio = outgoing_total / received["amount"]

            if ratio >= RAPID_TRANSFER_RATIO:
                alerts.append(make_alert(
                    "RAPID_FUND_MOVEMENT",
                    account,
                    [received["transaction_id"]] +
                    later["transaction_id"].tolist(),
                    "A large incoming transfer was followed by "
                    "outgoing transfers within a short time.",
                    {
                        "incoming_amount": float(received["amount"]),
                        "outgoing_amount": float(outgoing_total),
                        "outgoing_ratio": round(float(ratio), 2),
                        "window_minutes": RAPID_WINDOW_MINUTES
                    },
                    "HIGH"
                ))

    return alerts


# ---------------- RULE 2: HIGH FREQUENCY ----------------

def detect_high_frequency(transactions):
    df = prepare_data(transactions)
    alerts = []

    for account, group in df.groupby("sender_id"):
        group = group.sort_values("timestamp").reset_index(drop=True)

        for i, row in group.iterrows():
            end_time = row["timestamp"] + pd.Timedelta(
                minutes=FREQUENCY_WINDOW_MINUTES
            )

            window = group[
                (group["timestamp"] >= row["timestamp"]) &
                (group["timestamp"] <= end_time)
            ]

            if len(window) >= FREQUENCY_LIMIT:
                alerts.append(make_alert(
                    "HIGH_TRANSACTION_FREQUENCY",
                    account,
                    window["transaction_id"].tolist(),
                    "Multiple outgoing transactions occurred "
                    "within a short time window.",
                    {
                        "transaction_count": len(window),
                        "window_minutes": FREQUENCY_WINDOW_MINUTES
                    }
                ))
                break

    return alerts


# ---------------- RULE 3: STRUCTURING INDICATOR ----------------

def detect_structuring(transactions):
    df = prepare_data(transactions)
    alerts = []

    lower_limit = STRUCTURING_THRESHOLD * 0.80

    eligible = df[
        (df["amount"] >= lower_limit) &
        (df["amount"] < STRUCTURING_THRESHOLD)
    ]

    for account, group in eligible.groupby("sender_id"):
        group = group.sort_values("timestamp").reset_index(drop=True)

        for i, row in group.iterrows():
            end_time = row["timestamp"] + pd.Timedelta(
                hours=STRUCTURING_WINDOW_HOURS
            )

            window = group[
                (group["timestamp"] >= row["timestamp"]) &
                (group["timestamp"] <= end_time)
            ]

            if len(window) >= STRUCTURING_MIN_COUNT:
                alerts.append(make_alert(
                    "STRUCTURING_INDICATOR",
                    account,
                    window["transaction_id"].tolist(),
                    "Multiple transactions near the configured "
                    "demonstration threshold were observed.",
                    {
                        "transaction_count": len(window),
                        "configured_threshold": STRUCTURING_THRESHOLD,
                        "window_hours": STRUCTURING_WINDOW_HOURS
                    },
                    "HIGH"
                ))
                break

    return alerts


# ---------------- RULE 4: DORMANT TO ACTIVE ----------------

def detect_dormant_to_active(transactions):
    df = prepare_data(transactions)
    alerts = []

    accounts = set(df["sender_id"].dropna()) | set(
        df["receiver_id"].dropna()
    )

    for account in accounts:
        activity = df[
            (df["sender_id"] == account) |
            (df["receiver_id"] == account)
        ].sort_values("timestamp").reset_index(drop=True)

        if len(activity) < 2:
            continue

        for i in range(1, len(activity)):
            previous = activity.iloc[i - 1]
            current = activity.iloc[i]

            gap_days = (
                current["timestamp"] - previous["timestamp"]
            ).total_seconds() / 86400

            if gap_days >= DORMANT_DAYS:
                end_time = current["timestamp"] + pd.Timedelta(
                    minutes=DORMANT_ACTIVITY_MINUTES
                )

                later_activity = activity[
                    (activity["timestamp"] >= current["timestamp"]) &
                    (activity["timestamp"] <= end_time)
                ]

                if len(later_activity) >= 3:
                    alerts.append(make_alert(
                        "DORMANT_TO_ACTIVE",
                        account,
                        later_activity["transaction_id"].tolist(),
                        "An account with a long observed inactivity "
                        "gap became active again.",
                        {
                            "inactivity_days": round(gap_days, 2),
                            "subsequent_transaction_count":
                                len(later_activity)
                        },
                        "HIGH"
                    ))
                    break

    return alerts
