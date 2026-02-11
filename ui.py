"""
User Interface Module for CC1101 RF Sniffer
Handles menus, user input, and display formatting
"""

import sys
import os
from cc1101_constants import CC1101Modulation


class UI:
    """Terminal-based user interface"""

    @staticmethod
    def print_header(title):
        """Print a formatted header"""
        print(f"\n=== {title} ===")
        
    @staticmethod
    def print_separator():
        """Print a separator line"""
        print("─" * 40)
        
    @staticmethod
    def get_input(prompt, default=None):
        """
        Get user input with optional default value
        
        Args:
            prompt: Prompt text
            default: Default value if user presses Enter
            
        Returns:
            str: User input or default value
        """
        if default is not None:
            prompt = f"{prompt} [{default}]: "
        else:
            prompt = f"{prompt}: "
            
        try:
            value = input(prompt).strip()
            if not value and default is not None:
                return str(default)
            return value
        except KeyboardInterrupt:
            return None
            
    @staticmethod
    def get_choice(prompt, valid_choices):
        """
        Get a validated choice from user
        
        Args:
            prompt: Prompt text
            valid_choices: List of valid choice strings/numbers
            
        Returns:
            str: Valid choice or None if cancelled
        """
        while True:
            try:
                choice = input(f"{prompt} > ").strip()
                if choice in [str(c) for c in valid_choices]:
                    return choice
                print("Invalid choice. Please try again.")
            except KeyboardInterrupt:
                return None
                
    @staticmethod
    def get_multiple_choices(prompt, valid_choices):
        """
        Get multiple validated choices from user (space-separated)
        
        Args:
            prompt: Prompt text
            valid_choices: List of valid choice strings/numbers
            
        Returns:
            list: List of valid choices or None if cancelled
        """
        try:
            choices = input(f"{prompt} > ").strip().split()
            valid = []
            for choice in choices:
                if choice in [str(c) for c in valid_choices]:
                    valid.append(choice)
            return valid if valid else None
        except KeyboardInterrupt:
            return None
                
    @staticmethod
    def modulation_to_string(mod):
        """Convert modulation constant to string"""
        if mod == CC1101Modulation.GFSK:
            return "GFSK"
        elif mod == CC1101Modulation.ASK:
            return "ASK/OOK"
        elif mod == CC1101Modulation.MSK:
            return "MSK"
        else:
            return f"Unknown ({mod})"

    @staticmethod
    def show_main_menu(config):
        """
        Display main menu
        
        Args:
            config: Configuration object
        """
        UI.print_header("CC1101 RF Sniffer")
        print(f"Current settings: {config.get_frequency_mhz()} MHz | {UI.modulation_to_string(config.modulation)}\n")
        print("1. Start Scanning")
        print("2. Configuration")
        print("3. Delete files")
        
    @staticmethod
    def show_config_menu(config):
        """
        Display configuration menu
        
        Args:
            config: Configuration object
        """
        UI.print_header("Configuration")
        print(f"1. Frequency    [{config.get_frequency_mhz()} MHz]")
        print(f"2. Modulation   [{UI.modulation_to_string(config.modulation)}]")
        print("3. Save & return")
        print("4. Cancel")
        
    @staticmethod
    def show_frequency_menu(config):
        """
        Display frequency selection menu
        
        Args:
            config: Configuration object
            
        Returns:
            bool: True if frequency was changed
        """
        UI.print_header("Choose Frequency")
        print(f"Current: {config.get_frequency_mhz()} MHz\n")
        print("1. 433.92 MHz")
        print("2. 868.3 MHz")
        print("3. 915 MHz")
        print("4. Custom")
        print("5. Back")
        
        choice = UI.get_choice("Select option", [1, 2, 3, 4, 5])
        
        if choice == '1':
            config.set_frequency_preset(1)
            return True
        elif choice == '2':
            config.set_frequency_preset(2)
            return True
        elif choice == '3':
            config.set_frequency_preset(3)
            return True
        elif choice == '4':
            freq_mhz = UI.get_input("Enter frequency in MHz (e.g., 433.92)")
            try:
                config.set_custom_frequency(float(freq_mhz))
                return True
            except (ValueError, TypeError):
                print("Invalid frequency")
                return False
        
        return False
        
    @staticmethod
    def show_modulation_menu(config):
        """
        Display modulation selection menu
        
        Args:
            config: Configuration object
            
        Returns:
            bool: True if modulation was changed
        """
        UI.print_header("Choose Modulation")
        print(f"Current: {UI.modulation_to_string(config.modulation)}\n")
        print("1. GFSK")
        print("2. ASK/OOK")
        print("3. MSK")
        print("4. Back")
        
        choice = UI.get_choice("Select option", [1, 2, 3, 4])
        
        if choice == '1':
            config.set_modulation(CC1101Modulation.GFSK)
            return True
        elif choice == '2':
            config.set_modulation(CC1101Modulation.ASK)
            return True
        elif choice == '3':
            config.set_modulation(CC1101Modulation.MSK)
            return True
            
        return False
        
    @staticmethod
    def get_next_capture_filename():
        """
        Get next available capture filename with auto-increment
        
        Returns:
            str: Filename like capture_1.pcap, capture_2.pcap, etc.
        """
        seq = 1
        while True:
            filename = f"capture_{seq}.pcap"
            try:
                # Check if file exists
                if filename not in os.listdir():
                    return filename
                seq += 1
            except:
                return filename
                
    @staticmethod
    def get_capture_params():
        """
        Get capture parameters from user
        
        Returns:
            tuple: (duration, filename) or (None, None) if cancelled
        """
        print()
        
        # Get duration
        duration_str = UI.get_input("Capture duration in seconds [until stopped]")
        if duration_str is None or duration_str.strip() == "":
            duration_str = "0"
        try:
            duration = int(duration_str)
        except ValueError:
            print("Invalid duration")
            return None, None
            
        # Get filename
        default_filename = UI.get_next_capture_filename()
        filename = UI.get_input("Filename", default_filename)
        if filename is None:
            return None, None
            
        if not filename.endswith('.pcap'):
            filename += '.pcap'
            
        return duration, filename
        
    @staticmethod
    def format_time(seconds):
        """
        Format seconds as HH:MM:SS
        
        Args:
            seconds: Number of seconds
            
        Returns:
            str: Formatted time string
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        
    @staticmethod
    def format_number(num):
        """
        Format number with thousand separators
        
        Args:
            num: Number to format
            
        Returns:
            str: Formatted number string
        """
        return f"{num:,}"

    @staticmethod
    def show_capture_complete(filename, stats):
        """
        Show capture complete message with file transfer tip
        
        Args:
            filename: Capture filename
            stats: Statistics dictionary
        """
        print()
        print(f"Capture saved: {filename} ({UI.format_number(stats['bytes'])} bytes, "
              f"{UI.format_number(stats['packets'])} packets)")
        print()
        print("Transfer with:")
        print(f"  mpremote connect auto fs cp :{filename} .")
        print("Or:")
        print(f"  mpremote connect auto fs cp :{filename} ./[new_filename].pcap")
        print()
        
    @staticmethod
    def show_delete_files_menu():
        """
        Display file deletion menu
        
        Returns:
            list: List of selected file indices to delete, None if cancelled, all files if 'all' selected
        """
        UI.print_header("Delete Capture Files")
        try:
            files = [f for f in os.listdir() if f.endswith(".pcap")]
            if not files:
                print("No capture files found.")
                input("\nPress Enter to continue...")
                return None
        except Exception as e:
            print(f"Error accessing files: {e}")
            input("\nPress Enter to continue...")
            return None
            
        for idx, filename in enumerate(files, 1):
            print(f"{idx}. {filename}")
        print("all - Delete all files")
        print("0 - Back")

        choice = UI.get_input("Select files to delete")
        if choice is None or choice == '0':
            return None
        elif choice.lower() == 'all':
            return files
        else:
            indices = choice.split()
            selected_files = []
            for idx in indices:
                try:
                    num = int(idx)
                    if 1 <= num <= len(files):
                        selected_files.append(files[num - 1])
                except ValueError:
                    pass
            return selected_files if selected_files else None