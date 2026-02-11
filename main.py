"""
CC1101 + RP2040 RF Packet Sniffer
Main Application Entry Point

Captures over-the-air packets and writes them to PCAP files.
"""

import time
import sys
from cc1101 import CC1101, CC1101InitializationError
from pcap_writer import PCAPWriter
from config import config
from ui import UI


class RFSniffer:
    """RF Packet Sniffer Application"""
    
    def __init__(self):
        """Initialize the sniffer application"""
        self.radio = None
        self.running = True
        
    def init_hardware(self):
        """Initialize CC1101 hardware"""
        self.radio = CC1101(
            spi_id=0,
            sck=2,    # GP2
            mosi=3,   # GP3
            miso=4,   # GP4
            cs=5,     # GP5
            gdo0=6,   # GP6
            gdo2=7    # GP7
        )
        
        # Initialize and configure the radio with current settings
        freq_mhz = config.frequency / 1000000.0  # Convert Hz to MHz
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
        """Start packet capture"""
        # Get capture parameters
        duration, filename = UI.get_capture_params()
        
        if filename is None:
            return  # User cancelled
            
        print(f"\nStarting capture to {filename}...")
        time.sleep(1)
        
        # Open PCAP file
        pcap = PCAPWriter(filename, flush_interval=10)
        pcap.open()
        
        try:
            # Enter RX mode (updated method name)
            self.radio.set_receive_mode()
            
            start_time = time.time()
            last_stats_update = time.time()
            
            print("─" * 20 + " Capturing " + "─" * 20)
            print(f" Frequency     : {config.get_frequency_mhz()} MHz")
            print(f" Modulation    : {config.modulation}")
            print(f" Packets       : 0")
            print(f" Packets/sec   : 0.00")
            print(f" Bytes captured: 0")
            print(f" Elapsed       : 00:00:00")
            print(f" File          : {filename}")
            print("─" * 51)
            print(" Press Ctrl+C to stop")

            while True:
                # Check duration limit
                if duration > 0 and (time.time() - start_time) >= duration:
                    break
                    
                # Check for packet
                if self.radio.check_rx_fifo():
                    packet = self.radio.receive_data()
                    
                    if packet:
                        # Write to PCAP
                        pcap.write_packet(packet)
                        
                # Update stats display every second
                current_time = time.time()
                if current_time - last_stats_update >= 1.0:
                    stats = pcap.get_stats()
                    
                    # Move cursor up 9 lines to reach first stats line
                    print("\033[9A", end="")
                    
                    # Reprint stats lines
                    print(f" Frequency     : {config.get_frequency_mhz()} MHz")
                    print(f" Modulation    : {config.modulation}")
                    print(f" Packets       : {stats['packets']}")
                    print(f" Packets/sec   : {stats['pps']:.2f}")
                    print(f" Bytes captured: {stats['bytes']}")
                    print(f" Elapsed       : {UI.format_time(stats['elapsed'])}")
                    print(f" File          : {filename}")
                    
                    # Move cursor back to where it was (just after the prompt)
                    print("\033[2B", end="")
                    print("\r", end="")
                    
                    last_stats_update = current_time
                    
                # Small delay to prevent busy-waiting
                time.sleep_ms(10)
                
        except KeyboardInterrupt:
            print("\n\nStopping capture...")
            
        finally:
            # Exit RX mode and return to idle (updated method name)
            self.radio.set_idle_mode()
            
            # Close PCAP file
            pcap.close()
            
            # Show completion message
            stats = pcap.get_stats()
            UI.show_capture_complete(filename, stats)
            
    def config_menu(self):
        """Configuration menu"""
        while True:
            UI.show_config_menu(config)
            choice = UI.get_choice("Select option", [1, 2, 3, 4])
            
            if choice == '1':
                # Frequency configuration
                if UI.show_frequency_menu(config):
                    print("Frequency updated")
                    time.sleep(0.5)
                    
            elif choice == '2':
                # Modulation configuration
                if UI.show_modulation_menu(config):
                    print("Modulation updated")
                    time.sleep(0.5)
                    
            elif choice == '3':
                # Save and return
                config.save()
                
                # Apply new settings to radio
                freq_mhz = config.frequency / 1000000.0  # Convert Hz to MHz
                self.radio.set_frequency(freq_mhz)
                self.radio.set_modulation(config.modulation)
                
                print("Settings saved and applied")
                time.sleep(1)
                break
                
            elif choice == '4' or choice is None:
                # Cancel - reload settings
                config.load()
                break
                
    def delete_files(self):
        """Handle file deletion"""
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
        """Main application loop"""
        while self.running:
            UI.show_main_menu(config)
            choice = UI.get_choice("Select option", [1, 2, 3])
            
            if choice == '1':
                # Start scanning
                self.start_capture()
                
            elif choice == '2':
                # Configuration
                self.config_menu()
                
            elif choice == '3':
                # Delete files
                self.delete_files()
                
            elif choice is None:
                # Ctrl+C pressed
                self.running = False
                
        print("\nExiting...")
        
    def run(self):
        """Run the sniffer application"""
        self.init_hardware()
        self.main_loop()


def main():
    """Application entry point"""
    sniffer = RFSniffer()
    sniffer.run()


if __name__ == '__main__':
    main()