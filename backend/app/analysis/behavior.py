from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import timedelta
from math import log1p, sqrt

from app.analysis.contracts import evidence


FEATURE_NAMES = (
    "log_amount", "prior_sends_one_day", "log_previous_send_gap_minutes",
    "log_sender_incoming_volume", "log_sender_outgoing_volume", "incoming_outgoing_ratio",
    "sender_counterparties", "receiver_counterparties", "prior_currency_sends",
)


@dataclass(slots=True)
class AmountHistory:
    count: int = 0
    mean_log: float = 0.0
    sum_squared: float = 0.0
    total_units: int = 0

    def add(self, transfer, logged):
        self.count += 1
        change = logged - self.mean_log
        self.mean_log += change / self.count
        self.sum_squared += change * (logged - self.mean_log)
        self.total_units += transfer.amount_units


def prune(records, time):
    while records and records[0].when < time:
        records.popleft()


class BehaviorHistory:
    def __init__(self, config):
        self.config = config
        self.last_send = {}
        self.outgoing = defaultdict(AmountHistory)
        self.incoming_units = defaultdict(int)
        self.recent_sends = defaultdict(deque)
        self.repeated = defaultdict(lambda: deque(maxlen=40))

    def update(self, transfer, sender_degree, receiver_degree, *, detect_patterns=True):
        amount = transfer.amount_units / 1_000_000
        logged = log1p(amount)
        sender_key = transfer.sender, transfer.currency
        history = self.outgoing[sender_key]
        incoming = self.incoming_units[sender_key]
        last = self.last_send.get(transfer.sender)
        gap = (transfer.when - last).total_seconds() / 60 if last is not None else 0
        day = self.recent_sends[transfer.sender]
        prune(day, transfer.when - timedelta(days=1))
        features = (
            logged, len(day), log1p(gap), log1p(incoming / 1_000_000),
            log1p(history.total_units / 1_000_000),
            min(incoming / max(1_000_000, history.total_units), 1_000),
            sender_degree, receiver_degree, history.count,
        )
        findings = self.detect(transfer, day, history, logged) if detect_patterns else []
        history.add(transfer, logged)
        self.incoming_units[transfer.receiver, transfer.currency] += transfer.amount_units
        self.last_send[transfer.sender] = transfer.when
        day.append(transfer)
        return features, findings

    def detect(self, transfer, day, history, logged):
        findings = []
        if history.count >= 5:
            deviation = sqrt(history.sum_squared / history.count)
            z = (logged - history.mean_log) / max(deviation, 0.25)
            if z >= self.config.unusual_z:
                findings.append(evidence(
                    "unusual_amount", "rules", "amount", 0.78, (transfer,),
                    f"Amount differs from the sender's prior {history.count} transfers in this currency (log-amount deviation {z:.1f}).",
                ))

        burst_start = transfer.when - timedelta(minutes=self.config.burst_minutes)
        burst = []
        for previous in reversed(day):
            if previous.when < burst_start or len(burst) >= self.config.burst_count - 1:
                break
            burst.append(previous)
        if len(burst) + 1 >= self.config.burst_count:
            findings.append(evidence(
                "transaction_burst", "rules", "velocity", 0.75, (*reversed(burst), transfer),
                f"The sender made at least {self.config.burst_count} transfers within {self.config.burst_minutes} minutes.",
            ))

        if transfer.sender != transfer.receiver:
            pair = self.repeated[transfer.sender, transfer.receiver, transfer.currency]
            prune(pair, transfer.when - timedelta(hours=self.config.repetition_hours))
            similar = [
                previous for previous in pair
                if abs(previous.amount_units - transfer.amount_units) / transfer.amount_units <= self.config.repetition_tolerance
            ]
            if len(similar) + 1 >= self.config.repetition_count and history.count >= 5:
                recent = similar[-(self.config.repetition_count - 1):]
                baseline = history.total_units / history.count
                combined = sum(item.amount_units for item in recent) + transfer.amount_units
                if transfer.amount_units <= baseline and combined >= 2 * baseline:
                    findings.append(evidence(
                        "possible_structuring", "rules", "velocity", 0.85, (*recent, transfer),
                        "Several similarly sized transfers to one counterparty combined to at least twice the sender's prior average transfer size.",
                    ))
            pair.append(transfer)

        return findings
