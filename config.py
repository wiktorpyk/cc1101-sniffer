"""
Persistent configuration management for the CC1101 RF sniffer.

Settings are stored in a TOML‑like file (settings.toml) and can be
loaded, modified, and saved. Defaults are provided for frequency and
modulation.
"""

import os
from cc1101_constants import CC1101Modulation


class Config:
    """Stores and persists user settings (frequency, modulation)."""

    SETTINGS_FILE = "settings.toml"

    # Defaults
    DEFAULT_FREQUENCY = 433920000  # 433.92 MHz
    DEFAULT_MODULATION = CC1101Modulation.ASK

    # Preset frequencies (in Hz)
    FREQ_433_92 = 433920000
    FREQ_868_3  = 868300000
    FREQ_915_0  = 915000000

    def __init__(self):
        self.frequency = self.DEFAULT_FREQUENCY
        self.modulation = self.DEFAULT_MODULATION
        self.load()

    def load(self):
        """Read settings from SETTINGS_FILE; use defaults if file missing or corrupt."""
        try:
            if self.SETTINGS_FILE not in os.listdir():
                return

            with open(self.SETTINGS_FILE, 'r') as f:
                for line in f:
                    line = line.strip()

                    if not line or line.startswith('#'):
                        continue

                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"\'')

                        if key == 'frequency':
                            try:
                                self.frequency = int(value)
                            except ValueError:
                                pass

                        elif key == 'modulation':
                            # Maintain compatibility with older constant names
                            if value == 'MOD_ASK_OOK':
                                value = 'MOD_ASK'
                            try:
                                if value == 'MOD_GFSK' or value == '1':
                                    self.modulation = CC1101Modulation.GFSK
                                elif value == 'MOD_ASK' or value == '2':
                                    self.modulation = CC1101Modulation.ASK
                                elif value == 'MOD_MSK' or value == '4':
                                    self.modulation = CC1101Modulation.MSK
                                else:
                                    self.modulation = int(value)
                            except (ValueError, TypeError):
                                pass

        except Exception as e:
            print(f"Error loading settings: {e}")

    def save(self):
        """Write current settings to SETTINGS_FILE."""
        try:
            with open(self.SETTINGS_FILE, 'w') as f:
                f.write("# CC1101 RF Sniffer Configuration\n")
                f.write(f'frequency = {self.frequency}\n')
                f.write(f'modulation = "{self.modulation}"\n')
        except Exception as e:
            print(f"Error saving settings: {e}")

    def get_frequency_mhz(self):
        """Return the frequency as a formatted MHz string (e.g. '433.92')."""
        return f"{self.frequency / 1000000:.2f}"

    def set_frequency_preset(self, preset_num):
        """
        Select one of the three predefined frequencies.

        Args:
            preset_num: 1 = 433.92 MHz, 2 = 868.3 MHz, 3 = 915 MHz
        """
        if preset_num == 1:
            self.frequency = self.FREQ_433_92
        elif preset_num == 2:
            self.frequency = self.FREQ_868_3
        elif preset_num == 3:
            self.frequency = self.FREQ_915_0

    def set_custom_frequency(self, freq_mhz):
        """
        Set an arbitrary frequency (in MHz, e.g. 433.92).

        The value is stored as integer Hz.
        """
        self.frequency = int(freq_mhz * 1_000_000)

    def set_modulation(self, modulation):
        """
        Change the modulation format.

        Args:
            modulation: One of CC1101Modulation.GFSK, .ASK, .MSK, etc.
        """
        self.modulation = modulation


# Global singleton instance for easy import
config = Config()