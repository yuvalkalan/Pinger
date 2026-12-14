import select
import socket
import struct
import threading
import time
from .constants import *


_id_lock = threading.Lock()
_active_ids = set()
_next_id = 1


def _allocate_identifier():
    """Allocate a unique 16-bit ICMP echo identifier across active sockets."""
    global _next_id
    with _id_lock:
        for _ in range(65535):
            candidate = _next_id
            _next_id = (_next_id % 65535) + 1
            if candidate not in _active_ids:
                _active_ids.add(candidate)
                return candidate
        candidate = _next_id
        _next_id = (_next_id % 65535) + 1
        return candidate


def _release_identifier(identifier):
    """Release an allocated 16-bit ICMP echo identifier."""
    with _id_lock:
        _active_ids.discard(identifier)


class PingSocket:
    def __init__(self, ip, identifier=None):
        self._owns_identifier = identifier is None
        self._identifier = _allocate_identifier() if identifier is None else (identifier & 0xFFFF)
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
        checksum = 0
        num_words = len(data) // 2
        for i in range(num_words):
            word = (data[i * 2] << 8) + data[i * 2 + 1]
            checksum += word
        if len(data) % 2:
            checksum += data[-1] << 8
        checksum = (checksum >> 16) + (checksum & 0xffff)
        checksum += checksum >> 16
        return ~checksum & 0xffff

    def _get_header(self, checksum=0):
        return struct.pack('!BBHHH', ICMP_ECHO_REQUEST, 0, checksum, self._identifier, self._sequence)

    def _get_packet(self, count):
        self._sequence = (self._sequence + 1) % 2 ** 16
        header = self._get_header()
        payload = bytes(i % 256 for i in range(count))
        checksum = self.cal_checksum(header + payload)
        header = self._get_header(checksum)
        return header + payload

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
