"""
Terminal user interface for the CC1101 RF sniffer.

Provides formatted menus, input validation, and helper functions
for displaying configuration and capture progress.
"""

import sys
import os
from cc1101_constants import CC1101Modulation


class UI:
    """Static methods for all user interaction."""

    @staticmethod
    def print_header(title):
        """Print a section header to clearly separate menu sections."""
        print(f"\n=== {title} ===")

    @staticmethod
    def print_separator():
        print("─" * 40)

    @staticmethod
    def get_input(prompt, default=None):
        """
        Request user input with an optional default value.

        If the user presses Enter without typing, the default is returned.
        Returns None if the user presses Ctrl+C.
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
        Prompt for a single choice; repeat until a valid choice is entered.

        Args:
            prompt: The question string.
            valid_choices: List of acceptable strings (e.g. ['1','2','3']).

        Returns:
            The chosen value as a string, or None on Ctrl+C.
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
        Prompt for space‑separated multiple choices; only valid ones are kept.

        Returns a list of valid choices or None on cancellation.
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
        """Convert a modulation constant to a human‑readable name."""
        if mod == CC1101Modulation.FSK_2:
            return "2-FSK"
        elif mod == CC1101Modulation.GFSK:
            return "GFSK"
        elif mod == CC1101Modulation.ASK:
            return "ASK/OOK"
        elif mod == CC1101Modulation.FSK_4:
            return "4-FSK"
        elif mod == CC1101Modulation.MSK:
            return "MSK"
        else:
            return f"Unknown ({mod})"

    @staticmethod
    def show_main_menu(config):
        """Print the main menu with current settings."""
        UI.print_header("CC1101 RF Sniffer")
        print(f"Current settings: {config.get_frequency_mhz()} MHz | {UI.modulation_to_string(config.modulation)}\n")
        print("1. Start Scanning")
        print("2. Configuration")
        print("3. Delete files")

    @staticmethod
    def show_config_menu(config):
        """Print the configuration menu."""
        UI.print_header("Configuration")
        print(f"1. Frequency    [{config.get_frequency_mhz()} MHz]")
        print(f"2. Modulation   [{UI.modulation_to_string(config.modulation)}]")
        print("3. Save & return")
        print("4. Cancel")

    @staticmethod
    def show_frequency_menu(config):
        """
        Display frequency selection options and apply the user's choice.

        Returns True if the frequency was changed, False otherwise.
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
        """Display modulation selection and apply the user's choice."""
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
        Generate a non‑clobbering filename: capture_1.pcap, capture_2.pcap, …
        """
        seq = 1
        while True:
            filename = f"capture_{seq}.pcap"
            try:
                if filename not in os.listdir():
                    return filename
                seq += 1
            except:
                return filename

    @staticmethod
    def get_capture_params():
        """
        Ask the user for capture duration and output filename.

        Returns:
            tuple (duration_seconds, filename) or (None, None) if cancelled.
        """
        print()

        duration_str = UI.get_input("Capture duration in seconds [until stopped]")
        if duration_str is None or duration_str.strip() == "":
            duration_str = "0"
        try:
            duration = int(duration_str)
        except ValueError:
            print("Invalid duration")
            return None, None

        default_filename = UI.get_next_capture_filename()
        filename = UI.get_input("Filename", default_filename)
        if filename is None:
            return None, None

        if not filename.endswith('.pcap'):
            filename += '.pcap'

        return duration, filename

    @staticmethod
    def format_time(seconds):
        """Convert seconds to HH:MM:SS format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    @staticmethod
    def format_number(num):
        """Add thousand separators for readability."""
        return f"{num:,}"

    @staticmethod
    def show_capture_complete(filename, stats):
        """
        Print summary after a capture session and provide mpremote copy command.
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
        List .pcap files and allow the user to select which to delete.

        Returns:
            list of filenames to delete, None if cancelled,
            or all filenames if 'all' was entered.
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