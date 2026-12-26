"""Seeded communication simulator and message freshness validator."""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Any

from pydantic import ValidationError

from netra.simulation.message import HazardMessage
from netra.simulation.node import NodeHealth


@dataclass(frozen=True)
class CommunicationEvent:
    """Log entry for simulated message transport and validation."""

    sim_time_s: float
    source_node_id: str
    message_id: str | None
    sequence_number: int | None
    status: str  # SENT, DROPPED, DUPLICATE_IGNORED, STALE_REJECTED, INVALID_SCHEMA, ACCEPTED, NODE_OFFLINE
    latency_ms: float | None
    detail: str


class CommunicationSimulator:
    """Simulates unreliable wireless transport with seeded latency, loss, duplicates, and reordering."""

    def __init__(
        self,
        seed: int = 42,
        min_latency_ms: float = 40.0,
        max_latency_ms: float = 120.0,
        packet_loss_prob: float = 0.0,
        duplicate_prob: float = 0.0,
        out_of_order_prob: float = 0.0,
    ) -> None:
        self._rng = random.Random(seed)
        self.min_latency_ms = min_latency_ms
        self.max_latency_ms = max(min_latency_ms, max_latency_ms)
        self.packet_loss_prob = packet_loss_prob
        self.duplicate_prob = duplicate_prob
        self.out_of_order_prob = out_of_order_prob
        self._in_flight: list[tuple[float, float, HazardMessage]] = []
        self.events: list[CommunicationEvent] = []

    def send(self, message: HazardMessage, send_time_s: float) -> None:
        """Queue a message through simulated channel impairments."""
        if self._rng.random() < self.packet_loss_prob:
            self.events.append(
                CommunicationEvent(
                    sim_time_s=send_time_s,
                    source_node_id=message.source_node_id,
                    message_id=message.message_id,
                    sequence_number=message.sequence_number,
                    status="DROPPED",
                    latency_ms=None,
                    detail="Simulated packet loss dropped message.",
                )
            )
            return

        latency_ms = self._rng.uniform(self.min_latency_ms, self.max_latency_ms)
        if self._rng.random() < self.out_of_order_prob:
            latency_ms += self._rng.uniform(150.0, 400.0)

        deliver_at = send_time_s + (latency_ms / 1000.0)
        self._in_flight.append((deliver_at, latency_ms, message))
        self.events.append(
            CommunicationEvent(
                sim_time_s=send_time_s,
                source_node_id=message.source_node_id,
                message_id=message.message_id,
                sequence_number=message.sequence_number,
                status="SENT",
                latency_ms=latency_ms,
                detail=f"Queued for delivery at t={deliver_at:.2f}s.",
            )
        )

        if self._rng.random() < self.duplicate_prob:
            dup_latency = latency_ms + self._rng.uniform(20.0, 80.0)
            self._in_flight.append((send_time_s + dup_latency / 1000.0, dup_latency, message))

    def receive_due(self, current_time_s: float) -> list[tuple[HazardMessage, float]]:
        """Return all messages whose simulated arrival time <= current_time_s in chronological order."""
        due_items: list[tuple[float, float, HazardMessage]] = []
        remaining: list[tuple[float, float, HazardMessage]] = []
        for deliver_at, latency_ms, msg in self._in_flight:
            if deliver_at <= current_time_s + 1e-9:
                due_items.append((deliver_at, latency_ms, msg))
            else:
                remaining.append((deliver_at, latency_ms, msg))
        self._in_flight = remaining
        due_items.sort(key=lambda item: (item[0], item[2].sequence_number, item[2].source_node_id))
        return [(msg, latency_ms) for _, latency_ms, msg in due_items]


class MessageFreshnessValidator:
    """Validates schema, deduplicates, checks TTL/clock-skew, and tracks node heartbeat timeouts."""

    def __init__(self, heartbeat_timeout_s: float = 3.0, max_future_skew_s: float = 0.5) -> None:
        if heartbeat_timeout_s <= 0:
            raise ValueError("heartbeat_timeout_s must be > 0.")
        if max_future_skew_s < 0:
            raise ValueError("max_future_skew_s must be >= 0.")
        self.heartbeat_timeout_s = heartbeat_timeout_s
        self.max_future_skew_s = max_future_skew_s
        self._seen_message_ids: set[str] = set()
        self._last_seq_by_node: dict[str, int] = {}
        self._last_valid_rx_by_node: dict[str, float] = {}
        self._latest_msg_by_node: dict[str, HazardMessage] = {}
        self.events: list[CommunicationEvent] = []

    def ingest(
        self,
        raw_or_msg: HazardMessage | dict[str, Any],
        current_time_s: float,
        latency_ms: float | None = None,
    ) -> tuple[bool, str]:
        """Validate and ingest a message. Returns (accepted, reason)."""
        try:
            msg = (
                raw_or_msg
                if isinstance(raw_or_msg, HazardMessage)
                else HazardMessage.model_validate(raw_or_msg)
            )
        except ValidationError as exc:
            self.events.append(
                CommunicationEvent(
                    sim_time_s=current_time_s,
                    source_node_id="unknown",
                    message_id=None,
                    sequence_number=None,
                    status="INVALID_SCHEMA",
                    latency_ms=latency_ms,
                    detail=f"Schema validation failed: {exc}",
                )
            )
            return False, "Invalid message schema."

        if msg.message_id in self._seen_message_ids:
            self.events.append(
                CommunicationEvent(
                    sim_time_s=current_time_s,
                    source_node_id=msg.source_node_id,
                    message_id=msg.message_id,
                    sequence_number=msg.sequence_number,
                    status="DUPLICATE_IGNORED",
                    latency_ms=latency_ms,
                    detail="Duplicate message_id ignored.",
                )
            )
            return False, "Duplicate message_id ignored."

        last_seq = self._last_seq_by_node.get(msg.source_node_id, -1)
        if msg.sequence_number <= last_seq:
            self.events.append(
                CommunicationEvent(
                    sim_time_s=current_time_s,
                    source_node_id=msg.source_node_id,
                    message_id=msg.message_id,
                    sequence_number=msg.sequence_number,
                    status="DUPLICATE_IGNORED",
                    latency_ms=latency_ms,
                    detail=f"Out-of-order or duplicate sequence {msg.sequence_number} <= {last_seq}.",
                )
            )
            return False, "Out-of-order or duplicate sequence number."

        if (msg.timestamp_s - current_time_s) > self.max_future_skew_s:
            self.events.append(
                CommunicationEvent(
                    sim_time_s=current_time_s,
                    source_node_id=msg.source_node_id,
                    message_id=msg.message_id,
                    sequence_number=msg.sequence_number,
                    status="FUTURE_TIMESTAMP_REJECTED",
                    latency_ms=latency_ms,
                    detail=(
                        f"Message timestamp ({msg.timestamp_s:.2f}s) exceeds future skew "
                        f"limit ({current_time_s + self.max_future_skew_s:.2f}s)."
                    ),
                )
            )
            return False, "Future timestamp rejected (clock skew exceeds tolerance)."

        age_s = current_time_s - msg.timestamp_s
        if age_s > msg.ttl_s:
            self.events.append(
                CommunicationEvent(
                    sim_time_s=current_time_s,
                    source_node_id=msg.source_node_id,
                    message_id=msg.message_id,
                    sequence_number=msg.sequence_number,
                    status="STALE_REJECTED",
                    latency_ms=latency_ms,
                    detail=f"Message age ({age_s:.2f}s) exceeded TTL ({msg.ttl_s:.2f}s).",
                )
            )
            return False, f"Stale message rejected (age {age_s:.2f}s > TTL {msg.ttl_s:.2f}s)."

        self._seen_message_ids.add(msg.message_id)
        self._last_seq_by_node[msg.source_node_id] = msg.sequence_number
        self._last_valid_rx_by_node[msg.source_node_id] = current_time_s
        self._latest_msg_by_node[msg.source_node_id] = msg
        self.events.append(
            CommunicationEvent(
                sim_time_s=current_time_s,
                source_node_id=msg.source_node_id,
                message_id=msg.message_id,
                sequence_number=msg.sequence_number,
                status="ACCEPTED",
                latency_ms=latency_ms,
                detail="Message accepted.",
            )
        )
        return True, "Accepted"

    def get_node_health(self, node_id: str, current_time_s: float) -> tuple[NodeHealth, float | None, str]:
        """Return (NodeHealth, last_message_age_s, status_note)."""
        last_rx = self._last_valid_rx_by_node.get(node_id)
        latest_msg = self._latest_msg_by_node.get(node_id)
        if last_rx is None or latest_msg is None:
            return NodeHealth.OFFLINE, None, f"{node_id} has not sent any valid messages."

        age_s = max(0.0, current_time_s - latest_msg.timestamp_s)
        if (current_time_s - last_rx) > self.heartbeat_timeout_s:
            return (
                NodeHealth.OFFLINE,
                age_s,
                f"{node_id} heartbeat timed out ({current_time_s - last_rx:.1f}s > {self.heartbeat_timeout_s:.1f}s).",
            )
        if age_s > latest_msg.ttl_s:
            return (
                NodeHealth.STALE,
                age_s,
                f"{node_id} latest message is stale (age {age_s:.1f}s > TTL {latest_msg.ttl_s:.1f}s).",
            )
        return NodeHealth.ONLINE, age_s, f"{node_id} online (message age {age_s:.2f}s)."

    def get_latest_valid_message(self, node_id: str, current_time_s: float) -> HazardMessage | None:
        """Return the latest message for node_id only if it is currently ONLINE."""
        health, _, _ = self.get_node_health(node_id, current_time_s)
        if health != NodeHealth.ONLINE:
            return None
        return self._latest_msg_by_node.get(node_id)
