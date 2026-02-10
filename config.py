"""
Configuration Management for CC1101 Sniffer
Handles loading and saving settings to settings.toml
"""

import os
from cc1101 import MOD_GFSK, MOD_ASK, MOD_MSK


class Config:
    """Manage persistent configuration settings"""
    
    SETTINGS_FILE = "settings.toml"
    
    # Default settings
    DEFAULT_FREQUENCY = 433920000  # 433.92 MHz
    DEFAULT_MODULATION = MOD_ASK
    
    # Preset frequencies (in Hz)
    FREQ_433_92 = 433920000
    FREQ_868_3 = 868300000
    FREQ_915_0 = 915000000
    
    def __init__(self):
        self.frequency = self.DEFAULT_FREQUENCY
        self.modulation = self.DEFAULT_MODULATION
        self.load()
        
    def load(self):
        """Load settings from settings.toml file"""
        try:
            if self.SETTINGS_FILE not in os.listdir():
                # File doesn't exist, use defaults
                return
                
            with open(self.SETTINGS_FILE, 'r') as f:
                for line in f:
                    line = line.strip()
                    
                    # Skip empty lines and comments
                    if not line or line.startswith('#'):
                        continue
                        
                    # Parse key = value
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
                            # Map old constant names to new ones
                            if value == 'MOD_ASK_OOK':
                                value = 'MOD_ASK'
                            try:
                                # Convert string to integer value
                                if value == 'MOD_GFSK' or value == '1':
                                    self.modulation = MOD_GFSK
                                elif value == 'MOD_ASK' or value == '2':
                                    self.modulation = MOD_ASK
                                elif value == 'MOD_MSK' or value == '4':
                                    self.modulation = MOD_MSK
                                else:
                                    self.modulation = int(value)
                            except (ValueError, TypeError):
                                pass
                                
        except Exception as e:
            print(f"Error loading settings: {e}")
            # Use defaults on error
            
    def save(self):
        """Save current settings to settings.toml file"""
        try:
            with open(self.SETTINGS_FILE, 'w') as f:
                f.write("# CC1101 RF Sniffer Configuration\n")
                f.write(f'frequency = {self.frequency}\n')
                f.write(f'modulation = "{self.modulation}"\n')
                
        except Exception as e:
            print(f"Error saving settings: {e}")
            
    def get_frequency_mhz(self):
        """Get frequency in MHz as a formatted string"""
        return f"{self.frequency / 1000000:.2f}"
    
    def set_frequency_preset(self, preset_num):
        """
        Set frequency from preset
        
        Args:
            preset_num: 1 = 433.92 MHz, 2 = 868.3 MHz, 3 = 915 MHz
        """
        if preset_num == 1:
            self.frequency = self.FREQ_433_92
        elif preset_num == 2:
            self.frequency = self.FREQ_868_3
        elif preset_num == 3:
            self.frequency = self.FREQ_915_0
            
    def set_custom_frequency(self, freq_mhz):
        """
        Set custom frequency in MHz
        
        Args:
            freq_mhz: Frequency in MHz (e.g., 433.92)
        """
        self.frequency = int(freq_mhz * 1000000)
    
    def set_modulation(self, modulation):
        """
        Set modulation type
        
        Args:
            modulation: Modulation constant (MOD_GFSK, MOD_ASK, MOD_MSK, etc.)
        """
        self.modulation = modulation
        
    def set_modulation(self, modulation):
        """
        Set modulation type
        
        Args:
            modulation: One of MOD_GFSK, MOD_ASK_OOK, MOD_MSK
        """
        if modulation in [MOD_GFSK, MOD_ASK_OOK, MOD_MSK]:
            self.modulation = modulation


# Global configuration instance
config = Config()
