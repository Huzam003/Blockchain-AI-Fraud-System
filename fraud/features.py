"""
Feature Extraction for the Isolation Forest fraud model.

Each transaction gets turned into a numeric feature vector:
  [amount, sender_tx_count, sender_avg_amount, hour_of_day,
   sender_total_sent, time_since_last_tx, receiver_age]

The ML model learns the normal distribution of these features.
Statistical outliers get flagged.
"""

import time
import math


def hour_of_day(timestamp: float) -> float:
    """0-23 hour the tx was made."""
    return time.localtime(timestamp).tm_hour


def extract_features(tx, blockchain) -> list[float]:
    """
    Build a feature vector for a single transaction.
    Walks the chain history or queries the indexed DB to compute behavioural stats for the sender.
    Prevents future data leakage by strictly checking timestamps.
    """
    sender = tx.sender
    amount = tx.amount
    ts = tx.timestamp

    db_used = False
    if blockchain.fraud_checker and getattr(blockchain.fraud_checker, "persistence", None):
        persistence = blockchain.fraud_checker.persistence
        if sender:
            # Query sender history (only confirmed past transactions)
            sender_row = persistence.db.fetchone(
                """SELECT COUNT(*), SUM(amount), AVG(amount), MAX(timestamp)
                   FROM transactions
                   WHERE sender = ? AND timestamp < ? AND block_idx IS NOT NULL""",
                (sender, ts)
            )
            if sender_row and sender_row[0] > 0:
                sender_tx_count = sender_row[0]
                sender_total = sender_row[1] or 0.0
                sender_avg = sender_row[2] or 0.0
                last_tx_time = sender_row[3] or 0.0
            else:
                sender_tx_count = 0
                sender_total = 0.0
                sender_avg = 0.0
                last_tx_time = 0.0
        else:
            sender_tx_count = 0
            sender_total = 0.0
            sender_avg = 0.0
            last_tx_time = 0.0

        # Query receiver history (first seen timestamp)
        receiver_row = persistence.db.fetchone(
            """SELECT MIN(timestamp)
               FROM transactions
               WHERE receiver = ? AND timestamp < ? AND block_idx IS NOT NULL""",
            (tx.receiver, ts)
        )
        if receiver_row and receiver_row[0] is not None:
            receiver_first_seen = receiver_row[0]
        else:
            receiver_first_seen = ts

        db_used = True

    if not db_used:
        # Walk chain to gather sender history, preventing future leakage
        sender_amounts = []
        last_tx_time = 0.0
        receiver_first_seen = ts

        for block in blockchain.chain:
            for past_tx in block.transactions:
                # Restrict to transactions strictly in the past relative to ts
                if past_tx.timestamp < ts:
                    if past_tx.sender == sender and sender:
                        sender_amounts.append(past_tx.amount)
                        if past_tx.timestamp > last_tx_time:
                            last_tx_time = past_tx.timestamp
                    if past_tx.receiver == tx.receiver and past_tx.timestamp < receiver_first_seen:
                        receiver_first_seen = past_tx.timestamp

        sender_tx_count = len(sender_amounts)
        sender_avg = (sum(sender_amounts) / sender_tx_count) if sender_tx_count else 0.0
        sender_total = sum(sender_amounts)

    time_since_last = (ts - last_tx_time) if last_tx_time else 0.0
    receiver_age = ts - receiver_first_seen

    return [
        float(amount),
        float(sender_tx_count),
        float(sender_avg),
        float(hour_of_day(ts)),
        float(sender_total),
        float(time_since_last),
        float(receiver_age),
    ]


FEATURE_NAMES = [
    "amount",
    "sender_tx_count",
    "sender_avg_amount",
    "hour_of_day",
    "sender_total_sent",
    "time_since_last_tx",
    "receiver_age",
]
