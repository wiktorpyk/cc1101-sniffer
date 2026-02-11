"""
PCAP file writer for Wireshark‑compatible packet captures.

Uses DLT_USER0 (147) link layer type, allowing arbitrary raw RF packets
to be displayed in Wireshark with a suitable dissector.
"""

import struct
import time


class PCAPWriter:
    """
    Writes packets in the standard PCAP (microsecond) format.

    Each packet is stored with a timestamp and its raw bytes.
    Periodic flushing reduces data loss risk.
    """

    # PCAP global header fields
    MAGIC_NUMBER  = 0xa1b2c3d4      # μs timestamp, little‑endian
    VERSION_MAJOR = 2
    VERSION_MINOR = 4
    THISZONE      = 0               # GMT offset (not used)
    SIGFIGS       = 0               # accuracy of timestamps
    SNAPLEN       = 65535          # max captured length
    NETWORK       = 147            # DLT_USER0 – user defined link type

    def __init__(self, filename, flush_interval=10):
        """
        Args:
            filename: Path to the .pcap file.
            flush_interval: Write data to disk after every N packets.
        """
        self.filename = filename
        self.file = None
        self.packet_count = 0
        self.byte_count = 0
        self.flush_interval = flush_interval
        self.start_time = None

    def open(self):
        """Create the file and write the PCAP global header."""
        self.file = open(self.filename, 'wb')
        self.start_time = time.time()
        self._write_global_header()

    def _write_global_header(self):
        """Write the 24‑byte PCAP global header."""
        header = struct.pack(
            "<IHHiIII",
            self.MAGIC_NUMBER,
            self.VERSION_MAJOR,
            self.VERSION_MINOR,
            self.THISZONE,
            self.SIGFIGS,
            self.SNAPLEN,
            self.NETWORK
        )
        self.file.write(header)

    def write_packet(self, packet_data):
        """
        Append one packet to the file.

        A PCAP packet header (16 bytes) is written, followed by the raw
        packet bytes. The timestamps are taken from the system clock.
        """
        if not self.file:
            raise RuntimeError("PCAP file not opened")

        now = time.time()
        ts_sec = int(now)
        ts_usec = int((now - ts_sec) * 1_000_000)

        packet_len = len(packet_data)

        packet_header = struct.pack(
            "<IIII",
            ts_sec,
            ts_usec,
            packet_len,   # number of bytes actually stored
            packet_len    # original length on the wire (same)
        )

        self.file.write(packet_header)
        self.file.write(packet_data)

        self.packet_count += 1
        self.byte_count += packet_len

        if self.packet_count % self.flush_interval == 0:
            self.file.flush()

    def close(self):
        """Flush and close the file."""
        if self.file:
            self.file.flush()
            self.file.close()
            self.file = None

    def get_stats(self):
        """
        Return capture statistics.

        Returns:
            dict: keys 'packets', 'bytes', 'elapsed' (seconds), 'pps'.
        """
        elapsed = 0
        if self.start_time:
            elapsed = time.time() - self.start_time

        return {
            'packets': self.packet_count,
            'bytes': self.byte_count,
            'elapsed': elapsed,
            'pps': self.packet_count / elapsed if elapsed > 0 else 0
        }

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False