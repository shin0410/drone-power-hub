from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import socket
from math import isfinite
from time import monotonic, time

from .config import SwarmConfig
from .models import OdometryState, PeerState


LOG = logging.getLogger(__name__)
PROTOCOL_VERSION = 1
MAXIMUM_DATAGRAM = 2048


class SwarmPacketError(ValueError):
    pass


class SwarmCodec:
    def __init__(self, swarm_id: str, key: bytes | None) -> None:
        self.swarm_id = swarm_id
        self.key = key

    @property
    def authenticated(self) -> bool:
        return self.key is not None and len(self.key) >= 16

    def encode(self, state: PeerState) -> bytes:
        payload = {
            "v": PROTOCOL_VERSION,
            "swarm": self.swarm_id,
            "node": state.node_id,
            "seq": state.sequence,
            "unix_ms": state.sent_unix_ms,
            "n": round(state.x_north_m, 5),
            "e": round(state.y_east_m, 5),
            "d": round(state.z_down_m, 5),
            "vn": round(state.velocity_north_m_s, 5),
            "ve": round(state.velocity_east_m_s, 5),
            "yaw": round(state.yaw_rad, 6),
            "q": round(state.quality, 4),
        }
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        ).encode()
        signature = (
            hmac.new(self.key, canonical, hashlib.sha256).hexdigest()
            if self.authenticated
            else ""
        )
        return json.dumps(
            {"payload": payload, "hmac": signature},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()

    def decode(self, datagram: bytes) -> PeerState:
        if len(datagram) > MAXIMUM_DATAGRAM:
            raise SwarmPacketError("datagram too large")
        try:
            envelope = json.loads(datagram)
            payload = envelope["payload"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as error:
            raise SwarmPacketError("invalid JSON envelope") from error
        if payload.get("v") != PROTOCOL_VERSION:
            raise SwarmPacketError("unsupported protocol")
        if payload.get("swarm") != self.swarm_id:
            raise SwarmPacketError("different swarm")

        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        ).encode()
        received_signature = str(envelope.get("hmac", ""))
        authenticated = False
        if self.authenticated:
            expected = hmac.new(self.key, canonical, hashlib.sha256).hexdigest()
            authenticated = hmac.compare_digest(received_signature, expected)
            if not authenticated:
                raise SwarmPacketError("bad HMAC")

        try:
            values = [
                float(payload[name])
                for name in ("n", "e", "d", "vn", "ve", "yaw", "q")
            ]
            if not all(isfinite(value) for value in values):
                raise ValueError("non-finite value")
            node_id = int(payload["node"])
            sequence = int(payload["seq"])
            unix_ms = int(payload["unix_ms"])
        except (KeyError, TypeError, ValueError) as error:
            raise SwarmPacketError("invalid state fields") from error
        if not 0 <= node_id <= 255 or not 0 <= values[-1] <= 1:
            raise SwarmPacketError("state out of bounds")
        return PeerState(
            node_id=node_id,
            sequence=sequence,
            sent_unix_ms=unix_ms,
            x_north_m=values[0],
            y_east_m=values[1],
            z_down_m=values[2],
            velocity_north_m_s=values[3],
            velocity_east_m_s=values[4],
            yaw_rad=values[5],
            quality=values[6],
            authenticated=authenticated,
        )


class PeerRegistry:
    def __init__(self) -> None:
        self.peers: dict[int, PeerState] = {}

    def update(self, peer: PeerState) -> None:
        current = self.peers.get(peer.node_id)
        sequence_is_newer = current is None or (
            0 < ((peer.sequence - current.sequence) & 0xFFFFFFFF) < 0x80000000
        )
        if sequence_is_newer:
            peer.received_monotonic = monotonic()
            self.peers[peer.node_id] = peer

    def fresh(self, timeout_s: float) -> list[PeerState]:
        return [peer for peer in self.peers.values() if peer.fresh(timeout_s)]

    def get(self, node_id: int, timeout_s: float) -> PeerState | None:
        peer = self.peers.get(node_id)
        return peer if peer is not None and peer.fresh(timeout_s) else None


class SwarmLink:
    def __init__(self, config: SwarmConfig) -> None:
        self.config = config
        key_text = os.environ.get(config.hmac_key_env, "")
        self.codec = SwarmCodec(
            config.swarm_id, key_text.encode() if key_text else None
        )
        self.registry = PeerRegistry()
        self.sequence = 0
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(("", config.port))
        membership = socket.inet_aton(config.multicast_group) + socket.inet_aton(
            config.interface_ip
        )
        self.socket.setsockopt(
            socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership
        )
        self.socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        self.socket.setblocking(False)

    @property
    def authenticated(self) -> bool:
        return self.codec.authenticated

    def transmit(self, state: OdometryState) -> None:
        self.sequence = (self.sequence + 1) & 0xFFFFFFFF
        peer = PeerState(
            node_id=self.config.node_id,
            sequence=self.sequence,
            sent_unix_ms=round(time() * 1000),
            x_north_m=state.x_north_m,
            y_east_m=state.y_east_m,
            z_down_m=state.z_down_m,
            velocity_north_m_s=state.velocity_north_m_s,
            velocity_east_m_s=state.velocity_east_m_s,
            yaw_rad=state.yaw_rad,
            quality=state.quality,
            authenticated=self.authenticated,
        )
        self.socket.sendto(
            self.codec.encode(peer),
            (self.config.multicast_group, self.config.port),
        )

    def receive(self, maximum_packets: int = 32) -> list[PeerState]:
        received: list[PeerState] = []
        for _ in range(maximum_packets):
            try:
                datagram, _address = self.socket.recvfrom(MAXIMUM_DATAGRAM)
            except BlockingIOError:
                break
            try:
                peer = self.codec.decode(datagram)
            except SwarmPacketError as error:
                LOG.debug("discarding swarm packet: %s", error)
                continue
            if peer.node_id == self.config.node_id:
                continue
            if peer.authenticated and (
                abs(round(time() * 1000) - peer.sent_unix_ms)
                > self.config.maximum_clock_skew_ms
            ):
                LOG.debug("discarding stale/replayed packet from %u", peer.node_id)
                continue
            self.registry.update(peer)
            received.append(peer)
        return received

    def close(self) -> None:
        self.socket.close()


class NullSwarmLink:
    def __init__(self, config: SwarmConfig, authenticated: bool = False) -> None:
        self.config = config
        self.registry = PeerRegistry()
        self._authenticated = authenticated

    @property
    def authenticated(self) -> bool:
        return self._authenticated

    def transmit(self, state: OdometryState) -> None:
        del state

    def receive(self, maximum_packets: int = 32) -> list[PeerState]:
        del maximum_packets
        return []

    def close(self) -> None:
        pass
