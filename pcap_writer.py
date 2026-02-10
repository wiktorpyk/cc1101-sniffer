"""
PCAP File Writer for Wireshark-Compatible Packet Captures
Supports DLT_USER0 (147) link layer type for raw RF packets
"""

import struct
import time


class PCAPWriter:
    """Write packets to a PCAP file format"""
    
    # PCAP Global Header constants
    MAGIC_NUMBER = 0xa1b2c3d4      # Microsecond precision
    VERSION_MAJOR = 2
    VERSION_MINOR = 4
    THISZONE = 0                   # GMT to local correction
    SIGFIGS = 0                    # Accuracy of timestamps
    SNAPLEN = 65535                # Max packet length
    NETWORK = 147                  # DLT_USER0 for custom protocol
    
    def __init__(self, filename, flush_interval=10):
        """
        Initialize PCAP writer
        
        Args:
            filename: Path to PCAP file
            flush_interval: Flush to disk every N packets (default: 10)
        """
        self.filename = filename
        self.file = None
        self.packet_count = 0
        self.byte_count = 0
        self.flush_interval = flush_interval
        self.start_time = None
        
    def open(self):
        """Open PCAP file and write global header"""
        self.file = open(self.filename, 'wb')
        self.start_time = time.time()
        self._write_global_header()
        
    def _write_global_header(self):
        """Write PCAP global header"""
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
        Write a packet to the PCAP file
        
        Args:
            packet_data: Raw packet bytes
        """
        if not self.file:
            raise RuntimeError("PCAP file not opened")
            
        # Get current timestamp
        now = time.time()
        ts_sec = int(now)
        ts_usec = int((now - ts_sec) * 1000000)
        
        # Packet length
        packet_len = len(packet_data)
        
        # Write packet header
        packet_header = struct.pack(
            "<IIII",
            ts_sec,      # Timestamp seconds
            ts_usec,     # Timestamp microseconds
            packet_len,  # Included length
            packet_len   # Original length
        )
        
        self.file.write(packet_header)
        self.file.write(packet_data)
        
        # Update statistics
        self.packet_count += 1
        self.byte_count += packet_len
        
        # Periodic flush
        if self.packet_count % self.flush_interval == 0:
            self.file.flush()
            
    def close(self):
        """Close the PCAP file"""
        if self.file:
            self.file.flush()
            self.file.close()
            self.file = None
            
    def get_stats(self):
        """
        Get capture statistics
        
        Returns:
            dict: Statistics including packet count, byte count, elapsed time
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
        """Context manager support"""
        self.open()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager support"""
        self.close()
        return False
