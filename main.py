"""
CC1101 + RP2040 RF Packet Sniffer – Main Application.

Provides a menu‑driven interface for configuring the radio,
capturing packets, and saving them in PCAP format.
"""

import time
import sys
from cc1101 import CC1101, CC1101InitializationError
from pcap_writer import PCAPWriter
from config import config
from ui import UI


class RFSniffer:
    """Orchestrates hardware initialisation, user interaction, and capture."""

    def __init__(self):
        self.radio = None
        self.running = True

    def init_hardware(self):
        """Create CC1101 instance and apply persisted configuration."""
        self.radio = CC1101(
            spi_id=0,
            sck=2,    # GP2
            mosi=3,   # GP3
            miso=4,   # GP4
            cs=5,     # GP5
            gdo0=6,   # GP6 – used for packet ready detection
            gdo2=7,   # GP7 – used for chip ready after reset
        )

        freq_mhz = config.frequency / 1_000_000.0
        try:
            self.radio.initialize(
                frequency_mhz=freq_mhz,
                modulation=config.modulation,
                channel=0,
                power_dbm=12
            )
            print("CC1101 initialized successfully")
        except CC1101InitializationError as e:
            print(f"Warning: {e}")
            print("Continuing without CC1101 initialization...")
        time.sleep(1)

    def start_capture(self):
        """Run a packet capture session and write to a PCAP file."""
        duration, filename = UI.get_capture_params()
        if filename is None:
            return

        print(f"\nStarting capture to {filename}...")
        time.sleep(1)

        pcap = PCAPWriter(filename, flush_interval=10)
        pcap.open()

        try:
            self.radio.set_receive_mode()

            start_time = time.time()
            last_stats_update = time.time()

            print("─" * 20 + " Capturing " + "─" * 20)
            print(f" Frequency     : {config.get_frequency_mhz()} MHz")
            print(f" Modulation    : {UI.modulation_to_string(config.modulation)}")
            print(f" Packets       : 0")
            print(f" Packets/sec   : 0.00")
            print(f" Bytes captured: 0")
            print(f" Elapsed       : 00:00:00")
            print(f" File          : {filename}")
            print("─" * 51)
            print(" Press Ctrl+C to stop")

            while True:
                if duration > 0 and (time.time() - start_time) >= duration:
                    break

                if self.radio.check_rx_fifo():
                    packet = self.radio.receive_data()
                    if packet:
                        pcap.write_packet(packet)

                # Refresh statistics once per second
                current_time = time.time()
                if current_time - last_stats_update >= 1.0:
                    stats = pcap.get_stats()

                    # Move cursor up to overwrite the 9 stats lines
                    print("\033[9A", end="")

                    print(f" Frequency     : {config.get_frequency_mhz()} MHz")
                    print(f" Modulation    : {UI.modulation_to_string(config.modulation)}")
                    print(f" Packets       : {stats['packets']}")
                    print(f" Packets/sec   : {stats['pps']:.2f}")
                    print(f" Bytes captured: {stats['bytes']}")
                    print(f" Elapsed       : {UI.format_time(stats['elapsed'])}")
                    print(f" File          : {filename}")

                    # Move cursor back to the line after the prompt
                    print("\033[2B", end="")
                    print("\r", end="")

                    last_stats_update = current_time

                time.sleep_ms(10)

        except KeyboardInterrupt:
            print("\n\nStopping capture...")

        finally:
            self.radio.set_idle_mode()
            pcap.close()
            stats = pcap.get_stats()
            UI.show_capture_complete(filename, stats)

    def config_menu(self):
        """Handle the configuration sub‑menu (frequency, modulation, save)."""
        while True:
            UI.show_config_menu(config)
            choice = UI.get_choice("Select option", [1, 2, 3, 4])

            if choice == '1':
                if UI.show_frequency_menu(config):
                    print("Frequency updated")
                    time.sleep(0.5)

            elif choice == '2':
                if UI.show_modulation_menu(config):
                    print("Modulation updated")
                    time.sleep(0.5)

            elif choice == '3':
                config.save()
                # Apply new settings to the hardware immediately
                freq_mhz = config.frequency / 1_000_000.0
                self.radio.set_frequency(freq_mhz)
                self.radio.set_modulation(config.modulation)
                print("Settings saved and applied")
                time.sleep(1)
                break

            elif choice == '4' or choice is None:
                config.load()   # discard unsaved changes
                break

    def delete_files(self):
        """List existing .pcap files and allow deletion."""
        files_to_delete = UI.show_delete_files_menu()

        if files_to_delete:
            import os
            deleted_count = 0
            for filename in files_to_delete:
                try:
                    os.remove(filename)
                    print(f"Deleted: {filename}")
                    deleted_count += 1
                except Exception as e:
                    print(f"Error deleting {filename}: {e}")
            print(f"\n{deleted_count} file(s) deleted.")
            time.sleep(1.5)

    def main_loop(self):
        """Main menu loop until user exits."""
        while self.running:
            UI.show_main_menu(config)
            choice = UI.get_choice("Select option", [1, 2, 3])

            if choice == '1':
                self.start_capture()
            elif choice == '2':
                self.config_menu()
            elif choice == '3':
                self.delete_files()
            elif choice is None:
                self.running = False

        print("\nExiting...")

    def run(self):
        """Initialise hardware and enter main loop."""
        self.init_hardware()
        self.main_loop()


def main():
    """Entry point."""
    sniffer = RFSniffer()
    sniffer.run()


if __name__ == '__main__':
    main()