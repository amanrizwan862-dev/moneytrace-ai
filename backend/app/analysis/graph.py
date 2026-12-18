from collections import defaultdict, deque
from datetime import timedelta

import networkx as nx

from app.analysis.contracts import evidence


PATH_VISIT_LIMIT = 48
INCOMING_BUFFER = 32


class RecentReceipts:
    def __init__(self, config):
        self.config = config
        self.incoming = defaultdict(lambda: deque(maxlen=INCOMING_BUFFER))

    def record(self, transfer):
        self.incoming[transfer.receiver, transfer.currency].append(transfer)

    def rapid_evidence(self, transfer):
        if transfer.sender == transfer.receiver:
            return None
        match = self.find_rapid_transfer(transfer)
        if match is None:
            return None
        return evidence(
            "rapid_movement", "rules", "flow", 0.80, (match, transfer),
            "An account sent a similar amount in the same currency shortly after receiving it.",
        )

    def find_rapid_transfer(self, transfer):
        if transfer.currency is None:
            return None
        earliest = transfer.when - timedelta(minutes=self.config.rapid_minutes)
        for previous in reversed(self.incoming.get((transfer.sender, transfer.currency), ())):
            if previous.when < earliest:
                break
            delta = abs(previous.amount_units - transfer.amount_units) / previous.amount_units
            if previous.when < transfer.when and previous.sender not in {transfer.sender, transfer.receiver}:
                if delta <= self.config.rapid_amount_tolerance:
                    return previous
        return None


class FlowGraph(RecentReceipts):
    def __init__(self, config):
        super().__init__(config)
        self.graph = nx.MultiDiGraph()
        self.counterparties = defaultdict(set)

    def prior_counterparties(self, account):
        return len(self.counterparties[account])

    def update(self, transfer, *, detect_rapid=True):
        findings = []
        if transfer.sender != transfer.receiver:
            if path := self.find_cycle(transfer):
                findings.append(evidence(
                    "circular_flow", "graph", "flow", 0.95, (*path, transfer),
                    "A time-ordered path returned to its starting account within the configured window.",
                ))
            if detect_rapid and (finding := self.rapid_evidence(transfer)):
                findings.append(finding)
            pair = (transfer.sender, transfer.receiver)
            self.counterparties[pair[0]].add(pair[1])
            self.counterparties[pair[1]].add(pair[0])
            connected = tuple(account for account in pair if self.prior_counterparties(account) >= self.config.connectivity_minimum)
            if connected:
                counts = ", ".join(f"{account}: {self.prior_counterparties(account)}" for account in connected)
                findings.append(evidence(
                    "high_connectivity", "graph", "connectivity", 0.72, (transfer,),
                    f"Observed counterparties reached the configured minimum ({counts}).", connected,
                ))

        self.graph.add_edge(transfer.sender, transfer.receiver, key=transfer.id, currency=transfer.currency)
        self.record(transfer)
        return findings

    def find_cycle(self, transfer):
        earliest = transfer.when - timedelta(hours=self.config.cycle_hours)
        stack = [(transfer.sender, transfer.when, (), frozenset({transfer.sender}))]
        visited = 0
        while stack and visited < PATH_VISIT_LIMIT:
            account, before, path, seen = stack.pop()
            for edge in reversed(self.incoming.get((account, transfer.currency), ())):
                if edge.when < earliest or visited >= PATH_VISIT_LIMIT:
                    break
                visited += 1
                if edge.when >= before or edge.sender in seen:
                    continue
                next_path = (edge, *path)
                if edge.sender == transfer.receiver:
                    return next_path
                if len(next_path) < 3:
                    stack.append((edge.sender, edge.when, next_path, seen | {edge.sender}))
        return ()

    def summary(self):
        cyclic_components = sum(
            len(component) > 1 for component in nx.strongly_connected_components(self.graph)
        )
        return {
            "account_count": self.graph.number_of_nodes(), "edge_count": self.graph.number_of_edges(),
            "weak_components": nx.number_weakly_connected_components(self.graph),
            "cyclic_components": cyclic_components,
        }
