from collections import deque
import functools
import heapq
import select
import socket
import struct
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from .constants import *


_id_lock = threading.Lock()
_active_ids = set()
_next_id = 1
_BASE_256 = bytes(range(256))


def _allocate_identifier_owned() -> Tuple[int, bool]:
    """Allocate a 16-bit ICMP echo identifier, returning (identifier, owns_id)."""
    global _next_id
    with _id_lock:
        if len(_active_ids) < 65535:
            for _ in range(65535):
                candidate = _next_id
                _next_id = (_next_id % 65535) + 1
                if candidate not in _active_ids:
                    _active_ids.add(candidate)
                    return candidate, True
        candidate = _next_id
        _next_id = (_next_id % 65535) + 1
        return candidate, False


def _allocate_identifier() -> int:
    """Allocate a unique 16-bit ICMP echo identifier across active sockets."""
    return _allocate_identifier_owned()[0]


def _release_identifier(identifier: int) -> None:
    """Release an allocated 16-bit ICMP echo identifier."""
    with _id_lock:
        _active_ids.discard(identifier)


@functools.lru_cache(maxsize=8)
def _get_payload_and_sum(count: int) -> Tuple[bytes, int]:
    """Return cached ICMP payload bytes and precomputed 16-bit big-endian word sum."""
    if count <= 0:
        return b'', 0
    payload = (_BASE_256 * ((count // 256) + 1))[:count]
    even = count & ~1
    word_sum = sum(struct.unpack(f'!{even // 2}H', payload[:even])) if even else 0
    if count & 1:
        word_sum += payload[-1] << 8
    return payload, word_sum


def build_echo_packet(identifier: int, sequence: int, buffer_size: int) -> bytes:
    """Build an ICMP Echo Request packet in O(1) time for cached buffer sizes."""
    payload, payload_sum = _get_payload_and_sum(buffer_size)
    ident = identifier & 0xFFFF
    seq = sequence & 0xFFFF
    total = (ICMP_ECHO_REQUEST << 8) + ident + seq + payload_sum
    while total >> 16:
        total = (total >> 16) + (total & 0xFFFF)
    checksum = (~total) & 0xFFFF
    return struct.pack('!BBHHH', ICMP_ECHO_REQUEST, 0, checksum, ident, seq) + payload


class PingSocket:
    def __init__(self, ip, identifier=None):
        if identifier is None:
            self._identifier, self._owns_identifier = _allocate_identifier_owned()
        else:
            self._owns_identifier = False
            self._identifier = identifier & 0xFFFF
        self._closed = False
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
        except OSError:
            if self._owns_identifier:
                _release_identifier(self._identifier)
            raise
        self._ip = ip
        self._sequence = 0
        self._timeout = 4.0
        self._start_time = time.monotonic()
        self._packet = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    @property
    def ip(self):
        return self._ip

    @ip.setter
    def ip(self, ip):
        if ip != self._ip:
            self._ip = ip

    @property
    def is_timeout(self):
        return (time.monotonic() - self._start_time) >= self._timeout

    @staticmethod
    def cal_checksum(data):
        even = len(data) & ~1
        checksum = sum(struct.unpack(f'!{even // 2}H', memoryview(data)[:even])) if even else 0
        if len(data) & 1:
            checksum += data[-1] << 8
        while checksum >> 16:
            checksum = (checksum >> 16) + (checksum & 0xFFFF)
        return (~checksum) & 0xFFFF

    def _get_header(self, checksum=0):
        return struct.pack('!BBHHH', ICMP_ECHO_REQUEST, 0, checksum, self._identifier, self._sequence)

    def _get_packet(self, count):
        self._sequence = (self._sequence + 1) & 0xFFFF
        return build_echo_packet(self._identifier, self._sequence, count)

    def _drain_socket(self):
        for _ in range(64):
            try:
                r, _, _ = select.select([self._socket], [], [], 0)
                if not r:
                    break
                self._socket.recvfrom(65536)
            except OSError:
                break

    def send(self, buffer_size=32, ttl=128, timeout=4000):
        self._timeout = max(timeout / 1000.0, 0.001)
        self._socket.settimeout(self._timeout)
        self._socket.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
        self._drain_socket()
        self._packet = self._get_packet(buffer_size)
        self._socket.sendto(self._packet, (self._ip, 0))
        self._start_time = time.monotonic()

    def receive(self, stop_check=None):
        while True:
            if stop_check and stop_check():
                return None, None
            remaining = self._timeout - (time.monotonic() - self._start_time)
            if remaining <= 0:
                return 'Request timed out.', None
            try:
                r, _, _ = select.select([self._socket], [], [], min(0.05, remaining))
                if not r:
                    continue
                response, src_ip = self._socket.recvfrom(65536)
            except OSError as e:
                return f'Socket error: {e}', None

            if len(response) < 20:
                continue
            ihl = (response[0] & 0x0F) * 4
            if ihl < 20 or len(response) < ihl + 8:
                continue

            response_type = response[ihl]
            ttl = response[8]

            if response_type == ICMP_ECHO_REQUEST:
                continue

            if response_type == ICMP_ECHO_REPLY:
                if self._ip != '255.255.255.255' and src_ip[0] != self._ip:
                    continue
                resp_id, resp_seq = struct.unpack('!HH', response[ihl + 4:ihl + 8])
                if resp_id != self._identifier or resp_seq != self._sequence:
                    continue
                rtt_ms = (time.monotonic() - self._start_time) * 1000.0
                time_display = '<1ms' if rtt_ms < 1 else f'={round(rtt_ms)}ms'
                payload_bytes = max(0, len(response) - ihl - 8)
                return f'Reply from {src_ip[0]}: bytes={payload_bytes} time{time_display} TTL={ttl}', rtt_ms

            if response_type in (ICMP_DEST_UNREACHABLE, ICMP_TIME_EXCEEDED):
                orig_ip_start = ihl + 8
                if len(response) < orig_ip_start + 20:
                    continue
                orig_ihl = (response[orig_ip_start] & 0x0F) * 4
                if orig_ihl < 20 or len(response) < orig_ip_start + orig_ihl + 8:
                    continue
                if response[orig_ip_start + 9] != socket.IPPROTO_ICMP:
                    continue
                orig_dst = socket.inet_ntoa(response[orig_ip_start + 16:orig_ip_start + 20])
                if self._ip != '255.255.255.255' and orig_dst != self._ip:
                    continue
                orig_icmp_start = orig_ip_start + orig_ihl
                orig_type, _, _, orig_id, orig_seq = struct.unpack(
                    '!BBHHH', response[orig_icmp_start:orig_icmp_start + 8]
                )
                if orig_type != ICMP_ECHO_REQUEST or orig_id != self._identifier or orig_seq != self._sequence:
                    continue
                if response_type == ICMP_DEST_UNREACHABLE:
                    return f'Reply from {src_ip[0]}: Destination host unreachable.', None
                return f'Reply from {src_ip[0]}: TTL expired in transit.', None

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                self._socket.close()
            finally:
                if self._owns_identifier:
                    _release_identifier(self._identifier)


class _HostState:
    __slots__ = (
        'host_id',
        'target',
        'identifier',
        'owns_identifier',
        'sequence',
        'state',
        'generation',
        'cycle_start',
        'next_deadline',
        'sent_ip',
        'in_flight_key',
    )

    def __init__(self, host_id: int, target: Any, identifier: int, owns_identifier: bool):
        self.host_id = host_id
        self.target = target
        self.identifier = identifier
        self.owns_identifier = owns_identifier
        self.sequence = 0
        self.state = 'idle'
        self.generation = 0
        self.cycle_start = 0.0
        self.next_deadline = 0.0
        self.sent_ip = ''
        self.in_flight_key: Optional[Tuple[int, int]] = None


class PingMultiplexer:
    """Single-socket, single-thread ICMP multiplexer for scalable concurrent pinging."""

    def __init__(
        self,
        get_config: Callable[[], Tuple[int, int, int, int]],
        on_result: Callable[[Any, str, Optional[float]], None],
        is_running: Optional[Callable[[], bool]] = None,
    ):
        self._get_config = get_config
        self._on_result = on_result
        self._is_running = is_running or (lambda: True)

        self._lock = threading.Lock()
        self._pending_ops: deque = deque()
        self._wake_pending = False
        self._stopping = False
        self._thread: Optional[threading.Thread] = None

        self._socket: Optional[socket.socket] = None
        self._socket_error: Optional[str] = None
        self._wake_r: Optional[socket.socket] = None
        self._wake_w: Optional[socket.socket] = None
        self._current_ttl: Optional[int] = None

        self._next_host_id = 1
        self._by_target: Dict[Any, _HostState] = {}
        self._in_flight: Dict[Tuple[int, int], _HostState] = {}
        self._heap: List[Tuple[float, int, int, _HostState]] = []

    def _enqueue(self, op: Tuple[Any, ...], ensure_started: bool = False) -> None:
        wake_sock = None
        thread_to_start = None
        with self._lock:
            if ensure_started and (self._thread is None or not self._thread.is_alive()):
                self._stopping = False
                self._open_resources_locked()
                self._thread = threading.Thread(target=self._run_loop, daemon=True)
                thread_to_start = self._thread
            self._pending_ops.append(op)
            if self._wake_w is not None and not self._wake_pending:
                self._wake_pending = True
                wake_sock = self._wake_w
        if thread_to_start is not None:
            thread_to_start.start()
        if wake_sock is not None:
            try:
                wake_sock.send(b'\x00')
            except OSError:
                pass

    def _open_resources_locked(self) -> None:
        if self._wake_r is None or self._wake_w is None:
            r_sock, w_sock = socket.socketpair()
            r_sock.setblocking(False)
            w_sock.setblocking(False)
            self._wake_r = r_sock
            self._wake_w = w_sock

        if self._socket is None:
            self._socket_error = None
            self._current_ttl = None
            try:
                raw_sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
                raw_sock.bind(('0.0.0.0', 0))
                raw_sock.setblocking(False)
                for opt, val in (
                    ((socket.SOL_SOCKET, socket.SO_BROADCAST), 1),
                    ((socket.SOL_SOCKET, socket.SO_RCVBUF), 4 * 1024 * 1024),
                    ((socket.SOL_SOCKET, socket.SO_SNDBUF), 4 * 1024 * 1024),
                ):
                    try:
                        raw_sock.setsockopt(opt[0], opt[1], val)
                    except OSError:
                        pass
                self._socket = raw_sock
            except OSError as exc:
                self._socket = None
                self._socket_error = str(exc)

    def _close_resources(self) -> None:
        with self._lock:
            raw_sock, self._socket = self._socket, None
            wake_r, self._wake_r = self._wake_r, None
            wake_w, self._wake_w = self._wake_w, None
            self._wake_pending = False
            self._current_ttl = None
        for sock in (raw_sock, wake_r, wake_w):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass

    def register_many(self, targets: Iterable[Any], stagger: bool = True) -> None:
        batch = list(targets)
        if batch:
            self._enqueue(('register', batch, stagger), ensure_started=True)

    def register(self, target: Any) -> None:
        self.register_many([target], stagger=False)

    def unregister_many(self, targets: Iterable[Any]) -> None:
        batch = list(targets)
        if batch:
            self._enqueue(('unregister', batch))

    def unregister(self, target: Any) -> None:
        self.unregister_many([target])

    def set_paused_many(self, targets: Iterable[Any], paused: bool) -> None:
        batch = list(targets)
        if batch:
            self._enqueue(('pause', batch, bool(paused)))

    def set_paused(self, target: Any, paused: bool) -> None:
        self.set_paused_many([target], paused)

    def reschedule(self, target: Any) -> None:
        self._enqueue(('reschedule', target))

    def notify_settings_changed(self) -> None:
        self._enqueue(('settings',))

    def stop(self) -> None:
        with self._lock:
            self._stopping = True
            thread = self._thread
            wake_sock = self._wake_w
        if wake_sock is not None:
            try:
                wake_sock.send(b'\x00')
            except OSError:
                pass
        if thread is not None and thread.is_alive() and threading.current_thread() is not thread:
            thread.join(timeout=2.0)
        with self._lock:
            if self._thread is thread:
                self._thread = None
            self._pending_ops.clear()
        self._close_resources()
        self._release_all_hosts()

    def _release_all_hosts(self) -> None:
        for hs in list(self._by_target.values()):
            hs.state = 'removed'
            hs.generation += 1
            if hs.owns_identifier:
                _release_identifier(hs.identifier)
        self._by_target.clear()
        self._in_flight.clear()
        self._heap.clear()

    def _push_heap(self, hs: _HostState, deadline: float) -> None:
        hs.next_deadline = deadline
        hs.generation += 1
        heapq.heappush(self._heap, (deadline, hs.generation, hs.host_id, hs))

    def _remove_host(self, target: Any) -> None:
        hs = self._by_target.pop(target, None)
        if hs is None:
            return
        if hs.in_flight_key is not None:
            self._in_flight.pop(hs.in_flight_key, None)
            hs.in_flight_key = None
        hs.state = 'removed'
        hs.generation += 1
        if hs.owns_identifier:
            _release_identifier(hs.identifier)

    def _handle_register(self, targets: List[Any], stagger: bool, sleep_sec: float) -> None:
        if self._socket is None:
            err = self._socket_error or 'ICMP socket unavailable'
            msg = f'Socket error: {err}'
            for target in targets:
                if target.is_alive:
                    self._on_result(target, msg, None)
            return

        now = time.monotonic()
        active_new: List[_HostState] = []
        for target in targets:
            if target in self._by_target or not target.is_alive:
                continue
            ident, owns_id = _allocate_identifier_owned()
            hs = _HostState(self._next_host_id, target, ident, owns_id)
            self._next_host_id += 1
            self._by_target[target] = hs
            if target.pause:
                hs.state = 'paused'
            else:
                hs.state = 'idle'
                active_new.append(hs)

        count = len(active_new)
        if count == 1:
            self._push_heap(active_new[0], now)
        elif count > 1:
            spread = min(sleep_sec, min(1.0, (count - 1) * 0.002)) if stagger else 0.0
            denom = count - 1
            for idx, hs in enumerate(active_new):
                offset = (spread * idx / denom) if spread > 0 else 0.0
                self._push_heap(hs, now + offset)

    def _handle_pause(self, targets: List[Any], paused: bool, sleep_sec: float) -> None:
        now = time.monotonic()
        if paused:
            for target in targets:
                hs = self._by_target.get(target)
                if hs is None:
                    continue
                if hs.in_flight_key is not None:
                    self._in_flight.pop(hs.in_flight_key, None)
                    hs.in_flight_key = None
                hs.state = 'paused'
                hs.generation += 1
            return

        resumed: List[_HostState] = []
        for target in targets:
            hs = self._by_target.get(target)
            if hs is None or not target.is_alive or target.pause:
                continue
            if hs.state == 'paused':
                hs.state = 'idle'
                resumed.append(hs)
        count = len(resumed)
        if count == 1:
            self._push_heap(resumed[0], now)
        elif count > 1:
            spread = min(sleep_sec, min(1.0, (count - 1) * 0.002))
            denom = count - 1
            for idx, hs in enumerate(resumed):
                self._push_heap(hs, now + (spread * idx / denom))

    def _handle_reschedule(self, target: Any) -> None:
        hs = self._by_target.get(target)
        if hs is None:
            return
        if hs.in_flight_key is not None:
            self._in_flight.pop(hs.in_flight_key, None)
            hs.in_flight_key = None
        if not target.is_alive:
            self._remove_host(target)
            return
        if target.pause:
            hs.state = 'paused'
            hs.generation += 1
            return
        hs.state = 'idle'
        hs.cycle_start = 0.0
        self._push_heap(hs, time.monotonic())

    def _handle_settings_changed(self, timeout_sec: float, sleep_sec: float) -> None:
        now = time.monotonic()
        for hs in self._by_target.values():
            if hs.state == 'idle' and hs.cycle_start > 0.0:
                new_deadline = max(now, hs.cycle_start + sleep_sec)
                if new_deadline < hs.next_deadline:
                    self._push_heap(hs, new_deadline)
            elif hs.state == 'in_flight':
                new_deadline = hs.cycle_start + timeout_sec
                if new_deadline < hs.next_deadline:
                    self._push_heap(hs, new_deadline)

    def _drain_pending_ops(self, timeout_sec: float, sleep_sec: float) -> None:
        with self._lock:
            self._wake_pending = False
            if not self._pending_ops:
                return
            ops = list(self._pending_ops)
            self._pending_ops.clear()

        for op in ops:
            kind = op[0]
            if kind == 'register':
                self._handle_register(op[1], op[2], sleep_sec)
            elif kind == 'unregister':
                for target in op[1]:
                    self._remove_host(target)
            elif kind == 'pause':
                self._handle_pause(op[1], op[2], sleep_sec)
            elif kind == 'reschedule':
                self._handle_reschedule(op[1])
            elif kind == 'settings':
                _, _, timeout_ms, sleep_ms = self._get_config()
                timeout_sec = max(timeout_ms / 1000.0, 0.001)
                sleep_sec = max(sleep_ms / 1000.0, 0.0)
                self._handle_settings_changed(timeout_sec, sleep_sec)

    def _drain_wake_socket(self) -> None:
        wake_r = self._wake_r
        if wake_r is None:
            return
        while True:
            try:
                data = wake_r.recv(4096)
                if not data:
                    break
            except BlockingIOError:
                break
            except OSError:
                break

    def _schedule_next_cycle(self, hs: _HostState, now: float, sleep_sec: float) -> None:
        if not hs.target.is_alive:
            self._remove_host(hs.target)
            return
        if hs.target.pause:
            hs.state = 'paused'
            hs.generation += 1
            return
        hs.state = 'idle'
        self._push_heap(hs, max(now, hs.cycle_start + sleep_sec))

    def _drain_incoming(self, sleep_sec: float) -> None:
        raw_sock = self._socket
        if raw_sock is None:
            return
        while True:
            try:
                packet, addr = raw_sock.recvfrom(65536)
            except BlockingIOError:
                break
            except (ConnectionResetError, InterruptedError):
                continue
            except OSError as exc:
                if getattr(exc, 'winerror', None) == 10040:
                    continue
                break

            recv_time = time.monotonic()
            if len(packet) < 28:
                continue
            ihl = (packet[0] & 0x0F) * 4
            if ihl < 20 or len(packet) < ihl + 8:
                continue

            resp_type = packet[ihl]
            if resp_type == ICMP_ECHO_REQUEST:
                continue

            if resp_type == ICMP_ECHO_REPLY:
                resp_id, resp_seq = struct.unpack_from('!HH', packet, ihl + 4)
                key = (resp_id, resp_seq)
                hs = self._in_flight.get(key)
                if hs is None:
                    continue
                src_ip = addr[0]
                if hs.sent_ip != '255.255.255.255' and src_ip != hs.sent_ip:
                    continue
                self._in_flight.pop(key, None)
                hs.in_flight_key = None
                if not hs.target.is_alive:
                    self._remove_host(hs.target)
                    continue
                if hs.target.pause:
                    hs.state = 'paused'
                    hs.generation += 1
                    continue
                rtt_ms = max(0.0, (recv_time - hs.cycle_start) * 1000.0)
                time_display = '<1ms' if rtt_ms < 1 else f'={round(rtt_ms)}ms'
                payload_bytes = max(0, len(packet) - ihl - 8)
                ttl_val = packet[8]
                msg = f'Reply from {src_ip}: bytes={payload_bytes} time{time_display} TTL={ttl_val}'
                self._schedule_next_cycle(hs, recv_time, sleep_sec)
                self._on_result(hs.target, msg, rtt_ms)
                continue

            if resp_type in (ICMP_DEST_UNREACHABLE, ICMP_TIME_EXCEEDED):
                orig_ip_start = ihl + 8
                if len(packet) < orig_ip_start + 20:
                    continue
                orig_ihl = (packet[orig_ip_start] & 0x0F) * 4
                if orig_ihl < 20 or len(packet) < orig_ip_start + orig_ihl + 8:
                    continue
                if packet[orig_ip_start + 9] != socket.IPPROTO_ICMP:
                    continue
                orig_icmp_start = orig_ip_start + orig_ihl
                orig_type, _, _, orig_id, orig_seq = struct.unpack_from('!BBHHH', packet, orig_icmp_start)
                if orig_type != ICMP_ECHO_REQUEST:
                    continue
                key = (orig_id, orig_seq)
                hs = self._in_flight.get(key)
                if hs is None:
                    continue
                orig_dst = socket.inet_ntoa(packet[orig_ip_start + 16:orig_ip_start + 20])
                if hs.sent_ip != '255.255.255.255' and orig_dst != hs.sent_ip:
                    continue
                self._in_flight.pop(key, None)
                hs.in_flight_key = None
                if not hs.target.is_alive:
                    self._remove_host(hs.target)
                    continue
                if hs.target.pause:
                    hs.state = 'paused'
                    hs.generation += 1
                    continue
                if resp_type == ICMP_DEST_UNREACHABLE:
                    msg = f'Reply from {addr[0]}: Destination host unreachable.'
                else:
                    msg = f'Reply from {addr[0]}: TTL expired in transit.'
                self._schedule_next_cycle(hs, recv_time, sleep_sec)
                self._on_result(hs.target, msg, None)

    def _process_due_events(self, buffer_size: int, ttl: int, timeout_sec: float, sleep_sec: float) -> None:
        raw_sock = self._socket
        now = time.monotonic()
        sends_in_tick = 0

        while self._heap and self._heap[0][0] <= now:
            _, gen, _, hs = heapq.heappop(self._heap)
            if gen != hs.generation or hs.state in ('removed', 'paused'):
                continue
            if not hs.target.is_alive:
                self._remove_host(hs.target)
                continue
            if hs.target.pause:
                if hs.in_flight_key is not None:
                    self._in_flight.pop(hs.in_flight_key, None)
                    hs.in_flight_key = None
                hs.state = 'paused'
                hs.generation += 1
                continue

            if hs.state == 'in_flight':
                if hs.in_flight_key is not None:
                    self._in_flight.pop(hs.in_flight_key, None)
                    hs.in_flight_key = None
                self._schedule_next_cycle(hs, now, sleep_sec)
                self._on_result(hs.target, 'Request timed out.', None)
                continue

            if raw_sock is None:
                continue

            ip = hs.target.ip_address
            for _ in range(65536):
                hs.sequence = (hs.sequence + 1) & 0xFFFF
                key = (hs.identifier, hs.sequence)
                if key not in self._in_flight:
                    break
            else:
                self._push_heap(hs, now + 0.005)
                break

            packet = build_echo_packet(hs.identifier, hs.sequence, buffer_size)
            try:
                if ttl != self._current_ttl:
                    raw_sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
                    self._current_ttl = ttl
                raw_sock.sendto(packet, (ip, 0))
            except BlockingIOError:
                self._push_heap(hs, now + 0.002)
                break
            except OSError as exc:
                hs.cycle_start = now
                self._schedule_next_cycle(hs, now, sleep_sec)
                self._on_result(hs.target, f'Socket error: {exc}', None)
                continue

            send_time = time.monotonic()
            hs.cycle_start = send_time
            hs.sent_ip = ip
            hs.in_flight_key = key
            self._in_flight[key] = hs
            hs.state = 'in_flight'
            self._push_heap(hs, send_time + timeout_sec)

            sends_in_tick += 1
            if sends_in_tick % 64 == 0:
                self._drain_incoming(sleep_sec)
                now = time.monotonic()

    def _run_loop(self) -> None:
        try:
            while not self._stopping and self._is_running():
                buffer_size, ttl, timeout_ms, sleep_ms = self._get_config()
                timeout_sec = max(timeout_ms / 1000.0, 0.001)
                sleep_sec = max(sleep_ms / 1000.0, 0.0)

                self._drain_pending_ops(timeout_sec, sleep_sec)
                if self._stopping or not self._is_running():
                    break

                self._drain_incoming(sleep_sec)
                self._process_due_events(buffer_size, ttl, timeout_sec, sleep_sec)

                if self._stopping or not self._is_running():
                    break

                if not self._heap:
                    wait_sec = 0.5
                else:
                    wait_sec = max(0.0, min(0.5, self._heap[0][0] - time.monotonic()))

                select_fds = []
                if self._socket is not None:
                    select_fds.append(self._socket)
                if self._wake_r is not None:
                    select_fds.append(self._wake_r)

                if not select_fds:
                    time.sleep(min(0.05, wait_sec))
                    continue

                try:
                    rlist, _, _ = select.select(select_fds, [], [], wait_sec)
                except (OSError, ValueError):
                    break

                if self._wake_r is not None and self._wake_r in rlist:
                    self._drain_wake_socket()
        finally:
            self._close_resources()
            self._release_all_hosts()


def main():
    p1 = PingSocket('223.255.135.120', 90)
    # p2 = PingSocket('223.255.135.8', 1)
    p3 = PingSocket('223.255.135.17', 2)
    while True:
        # p3.send()
        # p2.send()
        p1.send()
        print(p1.receive())
        # print(p2.receive())
        # print(p3.receive())


if __name__ == '__main__':
    main()
