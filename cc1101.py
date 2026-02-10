"""
MicroPython CC1101 Driver for RP2040 (Raspberry Pi Pico)
Based on ELECHOUSE_CC1101.cpp library
Optimized for RP2040 with MicroPython
"""

import machine
import time
import struct
from micropython import const

# ================ CC1101 REGISTERS ================
# Command strobes
CC1101_SRES = const(0x30)      # Reset
CC1101_SFSTXON = const(0x31)   # Enable synthesizer
CC1101_SXOFF = const(0x32)     # Turn off crystal oscillator
CC1101_SCAL = const(0x33)      # Calibrate
CC1101_SRX = const(0x34)       # Enable RX
CC1101_STX = const(0x35)       # Enable TX
CC1101_SIDLE = const(0x36)     # Idle mode
CC1101_SWOR = const(0x38)      # Automatic RX polling
CC1101_SPWD = const(0x39)      # Power down
CC1101_SFRX = const(0x3A)      # Flush RX FIFO
CC1101_SFTX = const(0x3B)      # Flush TX FIFO
CC1101_SWORRST = const(0x3C)   # Reset real time clock
CC1101_SNOP = const(0x3D)      # No operation

# Configuration registers
CC1101_IOCFG2 = const(0x00)    # GDO2 config
CC1101_IOCFG1 = const(0x01)    # GDO1 config
CC1101_IOCFG0 = const(0x02)    # GDO0 config
CC1101_FIFOTHR = const(0x03)   # FIFO thresholds
CC1101_SYNC1 = const(0x04)     # Sync word high
CC1101_SYNC0 = const(0x05)     # Sync word low
CC1101_PKTLEN = const(0x06)    # Packet length
CC1101_PKTCTRL1 = const(0x07)  # Packet control 1
CC1101_PKTCTRL0 = const(0x08)  # Packet control 0
CC1101_ADDR = const(0x09)      # Device address
CC1101_CHANNR = const(0x0A)    # Channel number
CC1101_FSCTRL1 = const(0x0B)   # Frequency synth control 1
CC1101_FSCTRL0 = const(0x0C)   # Frequency synth control 0
CC1101_FREQ2 = const(0x0D)     # Frequency control 2
CC1101_FREQ1 = const(0x0E)     # Frequency control 1
CC1101_FREQ0 = const(0x0F)     # Frequency control 0
CC1101_MDMCFG4 = const(0x10)   # Modem config 4
CC1101_MDMCFG3 = const(0x11)   # Modem config 3
CC1101_MDMCFG2 = const(0x12)   # Modem config 2
CC1101_MDMCFG1 = const(0x13)   # Modem config 1
CC1101_MDMCFG0 = const(0x14)   # Modem config 0
CC1101_DEVIATN = const(0x15)   # Deviation
CC1101_MCSM2 = const(0x16)     # Main control state machine 2
CC1101_MCSM1 = const(0x17)     # Main control state machine 1
CC1101_MCSM0 = const(0x18)     # Main control state machine 0
CC1101_FOCCFG = const(0x19)    # Frequency offset comp
CC1101_BSCFG = const(0x1A)     # Bit synchronization
CC1101_AGCCTRL2 = const(0x1B)  # AGC control 2
CC1101_AGCCTRL1 = const(0x1C)  # AGC control 1
CC1101_AGCCTRL0 = const(0x1D)  # AGC control 0
CC1101_WOREVT1 = const(0x1E)   # WOR event 1
CC1101_WOREVT0 = const(0x1F)   # WOR event 0
CC1101_WORCTRL = const(0x20)   # WOR control
CC1101_FREND1 = const(0x21)    # Front end RX config
CC1101_FREND0 = const(0x22)    # Front end TX config
CC1101_FSCAL3 = const(0x23)    # Frequency synth cal 3
CC1101_FSCAL2 = const(0x24)    # Frequency synth cal 2
CC1101_FSCAL1 = const(0x25)    # Frequency synth cal 1
CC1101_FSCAL0 = const(0x26)    # Frequency synth cal 0
CC1101_RCCTRL1 = const(0x27)   # RC oscillator control 1
CC1101_RCCTRL0 = const(0x28)   # RC oscillator control 0
CC1101_FSTEST = const(0x29)    # Frequency synthesizer test
CC1101_PTEST = const(0x2A)     # Production test
CC1101_AGCTEST = const(0x2B)   # AGC test
CC1101_TEST2 = const(0x2C)     # Test 2
CC1101_TEST1 = const(0x2D)     # Test 1
CC1101_TEST0 = const(0x2E)     # Test 0

# Status registers
CC1101_PARTNUM = const(0x30)   # Part number
CC1101_VERSION = const(0x31)   # Version
CC1101_FREQEST = const(0x32)   # Frequency offset
CC1101_LQI = const(0x33)       # Link quality
CC1101_RSSI = const(0x34)      # RSSI
CC1101_MARCSTATE = const(0x35) # State machine state
CC1101_WORTIME1 = const(0x36)  # WOR time 1
CC1101_WORTIME0 = const(0x37)  # WOR time 0
CC1101_PKTSTATUS = const(0x38) # Packet status
CC1101_VCO_VC_DAC = const(0x39)# VCO calibration
CC1101_TXBYTES = const(0x3A)   # TX FIFO bytes
CC1101_RXBYTES = const(0x3B)   # RX FIFO bytes

# FIFO registers
CC1101_PATABLE = const(0x3E)   # PA table
CC1101_TXFIFO = const(0x3F)    # TX FIFO
CC1101_RXFIFO = const(0x3F)    # RX FIFO (same address, different access)

# ================ CONSTANTS ================
WRITE_BURST = const(0x40)
READ_SINGLE = const(0x80)
READ_BURST = const(0xC0)
BYTES_IN_RXFIFO = const(0x7F)
CRC_OK_BIT = const(7)

# ================ MODULATION TYPES ================
MOD_2FSK = const(0)
MOD_GFSK = const(1)
MOD_ASK = const(2)
MOD_4FSK = const(3)
MOD_MSK = const(4)

class CC1101:
    """CC1101 RF Transceiver Driver for MicroPython"""
    
    def __init__(self, spi_id=0, sck=2, mosi=3, miso=4, cs=5, gdo0=6, gdo2=7, baudrate=2000000):
        """
        Initialize CC1101 transceiver for RP2040
        
        Args:
            spi_id: SPI bus (0 or 1 for RP2040)
            sck: SCK pin (default GP2 for SPI0)
            mosi: MOSI pin (default GP3 for SPI0)
            miso: MISO pin (default GP4 for SPI0)
            cs: Chip Select pin (default GP5)
            gdo0: GDO0 pin (default GP6)
            gdo2: GDO2 pin (default GP7)
            baudrate: SPI speed (max 10MHz for CC1101)
        """
        # Store configuration
        self.spi_id = spi_id
        self.baudrate = baudrate
        
        # Setup chip select pin
        self.cs = machine.Pin(cs, machine.Pin.OUT, value=1)
        
        # Setup GDO pins
        self.gdo0 = machine.Pin(gdo0, machine.Pin.IN)
        self.gdo2 = machine.Pin(gdo2, machine.Pin.IN)
        
        # Initialize SPI
        self.spi = machine.SPI(
            spi_id,
            baudrate=baudrate,
            polarity=0,
            phase=0,
            bits=8,
            firstbit=machine.SPI.MSB,
            sck=machine.Pin(sck),
            mosi=machine.Pin(mosi),
            miso=machine.Pin(miso)
        )
        
        # Configuration state
        self.frequency = 433.92
        self.modulation = MOD_ASK
        self.channel = 0
        self.power = 12
        self.state = 0  # 0=idle, 1=TX, 2=RX
        self.sync_word = (0xD3, 0x91)  # Default sync word
        self.addr = 0x00
        self.ccmode = 0  # Format of RX and TX data
        self.packet_length = 0xFF  # Infinite packet length
        
        # Calibration bands (C++: clb1, clb2, clb3, clb4)
        self.cal_bands = {
            (300, 348): (24, 28),
            (378, 464): (31, 38),
            (779, 899.99): (65, 76),
            (900, 928): (77, 79)
        }
        
        # PA Tables for different frequency bands
        self.PA_TABLE_315 = [0x12, 0x0D, 0x1C, 0x34, 0x51, 0x85, 0xCB, 0xC2]   # 300-348 MHz
        self.PA_TABLE_433 = [0x12, 0x0E, 0x1D, 0x34, 0x60, 0x84, 0xC8, 0xC0]   # 387-464 MHz
        self.PA_TABLE_868 = [0x03, 0x17, 0x1D, 0x26, 0x37, 0x50, 0x86, 0xCD, 0xC5, 0xC0]  # 779-899.99 MHz
        self.PA_TABLE_915 = [0x03, 0x0E, 0x1E, 0x27, 0x38, 0x8E, 0x84, 0xCC, 0xC3, 0xC0]  # 900-928 MHz
        
        # Default PA table
        self.PA_TABLE = [0x00, 0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
        self.last_pa = 0
        
        # Register cache
        self.reg_cache = {}
        
        # Variables from C++ code
        self.m4RxBw = 0
        self.m4DaRa = 0
        self.m2DCOFF = 0
        self.m2MODFM = 0x30  # Default ASK
        self.m2MANCH = 0
        self.m2SYNCM = 0
        self.m1FEC = 0
        self.m1PRE = 0
        self.m1CHSP = 0
        self.pc1PQT = 0
        self.pc1CRC_AF = 0
        self.pc1APP_ST = 0
        self.pc1ADRCHK = 0
        self.pc0WDATA = 0
        self.pc0PktForm = 0
        self.pc0CRC_EN = 0
        self.pc0LenConf = 0
        
    # ================ SPI COMMUNICATION ================
    
    def _spi_transfer(self, data):
        """Write and read data from SPI"""
        self.cs.value(0)
        time.sleep_us(5)
        result = self.spi.read(len(data), data)
        time.sleep_us(5)
        self.cs.value(1)
        return result
    
    def _spi_write(self, data):
        """Write data to SPI"""
        self.cs.value(0)
        time.sleep_us(5)
        self.spi.write(data)
        time.sleep_us(5)
        self.cs.value(1)
    
    def _write_reg(self, addr, value):
        """Write single register"""
        self._spi_write(bytes([addr, value]))
        self.reg_cache[addr] = value
    
    def _read_reg(self, addr):
        """Read single register"""
        self.cs.value(0)
        time.sleep_us(5)
        self.spi.write(bytes([addr | READ_SINGLE]))
        result = self.spi.read(1)
        time.sleep_us(5)
        self.cs.value(1)
        return result[0]
    
    def _write_burst(self, addr, data):
        """Write multiple registers"""
        self._spi_write(bytes([addr | WRITE_BURST]) + bytes(data))
        for i, value in enumerate(data):
            self.reg_cache[addr + i] = value
    
    def _read_burst(self, addr, length):
        """Read multiple registers"""
        self.cs.value(0)
        time.sleep_us(5)
        self.spi.write(bytes([addr | READ_BURST]))
        result = self.spi.read(length)
        time.sleep_us(5)
        self.cs.value(1)
        return result
    
    def _strobe(self, command):
        """Send command strobe"""
        self._spi_write(bytes([command]))
        
        # Update state based on command (simplified from C++ code)
        if command == CC1101_SRX:
            self.state = 2  # RX mode
        elif command == CC1101_STX:
            self.state = 1  # TX mode
        elif command == CC1101_SIDLE:
            self.state = 0  # Idle mode
        elif command == CC1101_SPWD:
            self.state = 0  # Power down
    
    # ================ INITIALIZATION ================
    
    def reset(self):
        """Reset CC1101 to power-on state"""
        # Hardware reset sequence (C++: Reset() function)
        self.cs.value(0)
        time.sleep_ms(1)
        self.cs.value(1)
        time.sleep_ms(1)
        self.cs.value(0)
        
        # Wait for MISO to go low
        timeout = time.ticks_ms() + 100
        while self.gdo2.value() == 1 and time.ticks_diff(timeout, time.ticks_ms()) > 0:
            pass
        
        # Send reset command
        self._spi_write(bytes([CC1101_SRES]))
        
        # Wait for reset to complete
        timeout = time.ticks_ms() + 100
        while self.gdo2.value() == 1 and time.ticks_diff(timeout, time.ticks_ms()) > 0:
            pass
        
        self.cs.value(1)
        time.sleep_ms(10)
    
    def init(self, frequency=433.92, modulation=MOD_ASK, channel=0, power=12):
        """
        Initialize CC1101 with specified parameters
        
        Args:
            frequency: Frequency in MHz (300-928)
            modulation: Modulation type (0-4)
            channel: Channel number (0-255)
            power: Output power in dBm
        
        Returns:
            bool: True if successful
        """
        print("Initializing CC1101...")
        
        # Reset chip
        self.reset()
        
        # Check if chip is responding
        partnum = self._read_reg(CC1101_PARTNUM)
        version = self._read_reg(CC1101_VERSION)
        
        if partnum != 0x00 or version != 0x14:
            print(f"Warning: Unexpected chip ID - Part: 0x{partnum:02X}, Version: 0x{version:02X}")
            print("Continuing anyway...")
        
        # Store configuration
        self.frequency = frequency
        self.modulation = modulation
        self.channel = channel
        self.power = power
        
        # Configure basic settings
        self._reg_config_settings()
        
        # Apply specific settings
        self.set_frequency(frequency)
        self.set_modulation(modulation)
        self.set_channel(channel)
        self.set_power(power)
        return True
    
    def _reg_config_settings(self):
        """Apply default register configuration (C++: RegConfigSettings())"""
        # Basic configuration similar to C++ version
        self._write_reg(CC1101_FSCTRL1, 0x06)
        
        # Apply CC mode settings
        self.set_ccmode(self.ccmode)
        
        # Set frequency
        self.set_frequency(self.frequency)
        
        # Modem configuration
        self._write_reg(CC1101_MDMCFG1, 0x02)
        self._write_reg(CC1101_MDMCFG0, 0xF8)
        self._write_reg(CC1101_CHANNR, self.channel)
        self._write_reg(CC1101_DEVIATN, 0x47)
        self._write_reg(CC1101_FREND1, 0x56)
        self._write_reg(CC1101_MCSM0, 0x18)
        self._write_reg(CC1101_FOCCFG, 0x16)
        self._write_reg(CC1101_BSCFG, 0x1C)
        self._write_reg(CC1101_AGCCTRL2, 0xC7)
        self._write_reg(CC1101_AGCCTRL1, 0x00)
        self._write_reg(CC1101_AGCCTRL0, 0xB2)
        self._write_reg(CC1101_FSCAL3, 0xE9)
        self._write_reg(CC1101_FSCAL2, 0x2A)
        self._write_reg(CC1101_FSCAL1, 0x00)
        self._write_reg(CC1101_FSCAL0, 0x1F)
        self._write_reg(CC1101_FSTEST, 0x59)
        self._write_reg(CC1101_TEST2, 0x81)
        self._write_reg(CC1101_TEST1, 0x35)
        self._write_reg(CC1101_TEST0, 0x09)
        self._write_reg(CC1101_PKTCTRL1, 0x04)
        self._write_reg(CC1101_ADDR, 0x00)
        self._write_reg(CC1101_PKTLEN, 0x00)
    
    # ================ FREQUENCY CONTROL ================
    
    def set_frequency(self, mhz):
        """
        Set operating frequency (C++: setMHZ())
        
        Args:
            mhz: Frequency in MHz (300-928)
        """
        if not 300 <= mhz <= 928:
            raise ValueError("Frequency must be between 300-928 MHz")
        
        self.frequency = mhz
        
        # Calculate frequency register values
        # CC1101 frequency step: 0.00039675 MHz (396.75 Hz)
        freq_val = int(mhz / 0.00039675)
        
        freq2 = (freq_val >> 16) & 0xFF
        freq1 = (freq_val >> 8) & 0xFF
        freq0 = freq_val & 0xFF
        
        self._write_reg(CC1101_FREQ2, freq2)
        self._write_reg(CC1101_FREQ1, freq1)
        self._write_reg(CC1101_FREQ0, freq0)
        
        # Calibrate for the frequency band
        self._calibrate()
        
        return True
    
    def _calibrate(self):
        """Calibrate frequency synthesizer for current band (C++: Calibrate())"""
        mhz = self.frequency
        
        # Find calibration band
        for (low, high), (cal_start, cal_end) in self.cal_bands.items():
            if low <= mhz <= high:
                # Calculate FSCTRL0 value using linear interpolation
                if high - low > 0:
                    fsctrl0 = int(cal_start + (cal_end - cal_start) * (mhz - low) / (high - low))
                else:
                    fsctrl0 = cal_start
                
                self._write_reg(CC1101_FSCTRL0, fsctrl0)
                
                # Band-specific calibration (simplified from C++ code)
                if low <= 348:  # 300-348 MHz band
                    if mhz < 322.88:
                        self._write_reg(CC1101_TEST0, 0x0B)
                    else:
                        self._write_reg(CC1101_TEST0, 0x09)
                        fscal2 = self._read_reg(CC1101_FSCAL2)
                        if fscal2 < 32:
                            self._write_reg(CC1101_FSCAL2, fscal2 + 32)
                        if self.last_pa != 1:
                            self.set_power(self.power)
                
                elif low <= 464:  # 378-464 MHz band
                    if mhz < 430.5:
                        self._write_reg(CC1101_TEST0, 0x0B)
                    else:
                        self._write_reg(CC1101_TEST0, 0x09)
                        fscal2 = self._read_reg(CC1101_FSCAL2)
                        if fscal2 < 32:
                            self._write_reg(CC1101_FSCAL2, fscal2 + 32)
                        if self.last_pa != 2:
                            self.set_power(self.power)
                
                elif low <= 899.99:  # 779-899.99 MHz band
                    if mhz < 861:
                        self._write_reg(CC1101_TEST0, 0x0B)
                    else:
                        self._write_reg(CC1101_TEST0, 0x09)
                        fscal2 = self._read_reg(CC1101_FSCAL2)
                        if fscal2 < 32:
                            self._write_reg(CC1101_FSCAL2, fscal2 + 32)
                        if self.last_pa != 3:
                            self.set_power(self.power)
                
                else:  # 900-928 MHz band
                    self._write_reg(CC1101_TEST0, 0x09)
                    fscal2 = self._read_reg(CC1101_FSCAL2)
                    if fscal2 < 32:
                        self._write_reg(CC1101_FSCAL2, fscal2 + 32)
                    if self.last_pa != 4:
                        self.set_power(self.power)
                
                break
    
    # ================ MODULATION AND POWER ================
    
    def set_modulation(self, modulation):
        """
        Set modulation type (C++: setModulation())
        
        Args:
            modulation: 0=2-FSK, 1=GFSK, 2=ASK, 3=4-FSK, 4=MSK
        """
        if modulation > 4:
            modulation = 4
        
        self.modulation = modulation
        
        # Split MDMCFG2 to get current settings
        self._split_mdmcfg2()
        
        # Set modulation-specific values (from C++ code)
        if modulation == MOD_2FSK:
            self.m2MODFM = 0x00
            frend0 = 0x10
        elif modulation == MOD_GFSK:
            self.m2MODFM = 0x10
            frend0 = 0x10
        elif modulation == MOD_ASK:
            self.m2MODFM = 0x30
            frend0 = 0x11
        elif modulation == MOD_4FSK:
            self.m2MODFM = 0x40
            frend0 = 0x10
        elif modulation == MOD_MSK:
            self.m2MODFM = 0x70
            frend0 = 0x10
        
        self._write_reg(CC1101_MDMCFG2, self.m2DCOFF + self.m2MODFM + self.m2MANCH + self.m2SYNCM)
        self._write_reg(CC1101_FREND0, frend0)
        
        # Update power setting for new modulation
        self.set_power(self.power)
        
        return True
    
    def set_power(self, power_dbm):
        """
        Set output power (C++: setPA())
        
        Args:
            power_dbm: Output power in dBm
        """
        self.power = power_dbm
        
        # Select appropriate PA table based on frequency (from C++ code)
        if 300 <= self.frequency <= 348:
            pa_table = self.PA_TABLE_315
            pa_index = 1
        elif 378 <= self.frequency <= 464:
            pa_table = self.PA_TABLE_433
            pa_index = 2
        elif 779 <= self.frequency <= 899.99:
            pa_table = self.PA_TABLE_868
            pa_index = 3
        elif 900 <= self.frequency <= 928:
            pa_table = self.PA_TABLE_915
            pa_index = 4
        else:
            pa_table = self.PA_TABLE_433
            pa_index = 2
        
        # Map power level to PA table value (from C++ code)
        pa_value = 0xC0  # Default maximum power
        
        if pa_index == 1 or pa_index == 2:  # 315/433 MHz bands
            if power_dbm <= -30:
                pa_value = pa_table[0]
            elif -30 < power_dbm <= -20:
                pa_value = pa_table[1]
            elif -20 < power_dbm <= -15:
                pa_value = pa_table[2]
            elif -15 < power_dbm <= -10:
                pa_value = pa_table[3]
            elif -10 < power_dbm <= 0:
                pa_value = pa_table[4]
            elif 0 < power_dbm <= 5:
                pa_value = pa_table[5]
            elif 5 < power_dbm <= 7:
                pa_value = pa_table[6]
            elif power_dbm > 7:
                pa_value = pa_table[7]
                
        elif pa_index == 3:  # 868 MHz band
            if power_dbm <= -30:
                pa_value = pa_table[0]
            elif -30 < power_dbm <= -20:
                pa_value = pa_table[1]
            elif -20 < power_dbm <= -15:
                pa_value = pa_table[2]
            elif -15 < power_dbm <= -10:
                pa_value = pa_table[3]
            elif -10 < power_dbm <= -6:
                pa_value = pa_table[4]
            elif -6 < power_dbm <= 0:
                pa_value = pa_table[5]
            elif 0 < power_dbm <= 5:
                pa_value = pa_table[6]
            elif 5 < power_dbm <= 7:
                pa_value = pa_table[7]
            elif 7 < power_dbm <= 10:
                pa_value = pa_table[8]
            elif power_dbm > 10:
                pa_value = pa_table[9]
                
        elif pa_index == 4:  # 915 MHz band
            if power_dbm <= -30:
                pa_value = pa_table[0]
            elif -30 < power_dbm <= -20:
                pa_value = pa_table[1]
            elif -20 < power_dbm <= -15:
                pa_value = pa_table[2]
            elif -15 < power_dbm <= -10:
                pa_value = pa_table[3]
            elif -10 < power_dbm <= -6:
                pa_value = pa_table[4]
            elif -6 < power_dbm <= 0:
                pa_value = pa_table[5]
            elif 0 < power_dbm <= 5:
                pa_value = pa_table[6]
            elif 5 < power_dbm <= 7:
                pa_value = pa_table[7]
            elif 7 < power_dbm <= 10:
                pa_value = pa_table[8]
            elif power_dbm > 10:
                pa_value = pa_table[9]
        
        # Configure PA table based on modulation (from C++ code)
        if self.modulation == MOD_ASK:
            self.PA_TABLE[0] = 0
            self.PA_TABLE[1] = pa_value
        else:
            self.PA_TABLE[0] = pa_value
            self.PA_TABLE[1] = 0
        
        # Write PA table
        self._write_burst(CC1101_PATABLE, self.PA_TABLE)
        self.last_pa = pa_index
        
        return True
    
    # ================ CHANNEL AND SYNC WORD ================
    
    def set_channel(self, channel):
        """
        Set channel number (C++: setChannel())
        
        Args:
            channel: Channel number (0-255)
        """
        self.channel = channel & 0xFF
        self._write_reg(CC1101_CHANNR, self.channel)
        return True
    
    def set_sync_word(self, sync_high, sync_low=None):
        """
        Set sync word (C++: setSyncWord())
        
        Args:
            sync_high: High byte or 16-bit sync word
            sync_low: Low byte (if None, sync_high is 16-bit)
        """
        if sync_low is None:
            # sync_high is a 16-bit value
            sync_high_val = sync_high
            sync_high = (sync_high_val >> 8) & 0xFF
            sync_low = sync_high_val & 0xFF
        
        self.sync_word = (sync_high & 0xFF, sync_low & 0xFF)
        self._write_reg(CC1101_SYNC1, self.sync_word[0])
        self._write_reg(CC1101_SYNC0, self.sync_word[1])
        return True
    
    def set_addr(self, addr):
        """
        Set device address (C++: setAddr())
        
        Args:
            addr: Device address (0-255)
        """
        self.addr = addr & 0xFF
        self._write_reg(CC1101_ADDR, self.addr)
        return True
    
    # ================ DATA RATE AND FILTERS ================
    
    def set_data_rate(self, data_rate):
        """
        Set data rate (simplified version)
        
        Args:
            data_rate: Data rate in baud
        """
        # This is a simplified version. For full implementation,
        # you would need to port the setDRate() function from C++
        if data_rate < 1200:
            data_rate = 1200
        elif data_rate > 500000:
            data_rate = 500000
        
        # Simple mapping - for precise control, port the full setDRate() function
        if data_rate <= 4800:
            mdmcfg4 = 0x8C  # ~2.4 kBaud
            mdmcfg3 = 0x22
        elif data_rate <= 9600:
            mdmcfg4 = 0x8B  # ~9.6 kBaud
            mdmcfg3 = 0x02
        elif data_rate <= 19200:
            mdmcfg4 = 0x8A  # ~19.2 kBaud
            mdmcfg3 = 0x41
        elif data_rate <= 38400:
            mdmcfg4 = 0x89  # ~38.4 kBaud
            mdmcfg3 = 0x7B
        elif data_rate <= 76800:
            mdmcfg4 = 0x88  # ~76.8 kBaud
            mdmcfg3 = 0x9C
        elif data_rate <= 153600:
            mdmcfg4 = 0x87  # ~153.6 kBaud
            mdmcfg3 = 0xCD
        else:
            mdmcfg4 = 0x86  # ~250 kBaud
            mdmcfg3 = 0x07
        
        self._write_reg(CC1101_MDMCFG4, mdmcfg4)
        self._write_reg(CC1101_MDMCFG3, mdmcfg3)
        
        return True
    
    # ================ CC MODE SETTINGS ================
    
    def set_ccmode(self, ccmode):
        """
        Set CC mode (C++: setCCMode())
        
        Args:
            ccmode: 0 or 1
        """
        self.ccmode = ccmode
        
        if ccmode == 1:
            self._write_reg(CC1101_IOCFG2, 0x0B)
            self._write_reg(CC1101_IOCFG0, 0x06)
            self._write_reg(CC1101_PKTCTRL0, 0x05)
            self._write_reg(CC1101_MDMCFG3, 0xF8)
            self._write_reg(CC1101_MDMCFG4, 11 + self.m4RxBw)
        else:
            self._write_reg(CC1101_IOCFG2, 0x0D)
            self._write_reg(CC1101_IOCFG0, 0x0D)
            self._write_reg(CC1101_PKTCTRL0, 0x32)
            self._write_reg(CC1101_MDMCFG3, 0x93)
            self._write_reg(CC1101_MDMCFG4, 7 + self.m4RxBw)
        
        self.set_modulation(self.modulation)
        return True
    
    # ================ TRANSMISSION ================
    
    def set_tx(self, mhz=None):
        """
        Set CC1101 to transmit mode (C++: SetTx())
        
        Args:
            mhz: Optional frequency to set before transmitting
        """
        if mhz is not None:
            self._strobe(CC1101_SIDLE)
            self.set_frequency(mhz)
        
        self._strobe(CC1101_STX)
        self.state = 1
        return True
    
    def set_rx(self, mhz=None):
        """
        Set CC1101 to receive mode (C++: SetRx())
        
        Args:
            mhz: Optional frequency to set before receiving
        """
        if mhz is not None:
            self._strobe(CC1101_SIDLE)
            self.set_frequency(mhz)
        
        self._strobe(CC1101_SRX)
        self.state = 2
        return True
    
    def set_idle(self):
        """Set CC1101 to idle mode (C++: setSidle())"""
        self._strobe(CC1101_SIDLE)
        self.state = 0
        return True
    
    def send_data(self, data, wait_time=None):
        """
        Send data packet (C++: SendData())
        
        Args:
            data: Bytes to send (max 61 bytes)
            wait_time: If provided, use delay instead of GDO0 wait
        
        Returns:
            bool: True if successful
        """
        if len(data) > 61:
            data = data[:61]
        
        # Write packet length and data to TX FIFO
        self._write_reg(CC1101_TXFIFO, len(data))
        self._write_burst(CC1101_TXFIFO, data)
        
        # Enter idle then transmit
        self._strobe(CC1101_SIDLE)
        self._strobe(CC1101_STX)
        
        if wait_time is None:
            # Wait for GDO0 to go high (sync transmitted)
            timeout = time.ticks_ms() + 1000
            while self.gdo0.value() == 0:
                if time.ticks_diff(time.ticks_ms(), timeout) >= 0:
                    return False
            
            # Wait for GDO0 to go low (packet complete)
            timeout = time.ticks_ms() + 1000
            while self.gdo0.value() == 1:
                if time.ticks_diff(time.ticks_ms(), timeout) >= 0:
                    return False
        else:
            # Use delay instead of GDO0 wait
            time.sleep_ms(wait_time)
        
        # Flush TX FIFO
        self._strobe(CC1101_SFTX)
        self.state = 1
        
        return True
    
    def send_string(self, text, **kwargs):
        """
        Send string as data
        
        Args:
            text: String to send
            **kwargs: Additional arguments for send_data()
        """
        return self.send_data(text.encode('utf-8'), **kwargs)
    
    # ================ RECEPTION ================
    
    def check_receive_flag(self):
        """
        Check if data is received (C++: CheckReceiveFlag())
        
        Returns:
            bool: True if data is received
        """
        if self.state != 2:
            self.set_rx()
        
        if self.gdo0.value() == 1:  # Data received
            # Wait for GDO0 to go low (end of packet)
            while self.gdo0.value() == 1:
                pass
            return True
        else:
            return False
    
    def check_rx_fifo(self, delay_ms=0):
        """
        Check RX FIFO for data (C++: CheckRxFifo())
        
        Args:
            delay_ms: Delay before checking
            
        Returns:
            bool: True if data is in FIFO
        """
        if self.state != 2:
            self.set_rx()
        
        if delay_ms > 0:
            time.sleep_ms(delay_ms)
        
        rxbytes = self._read_reg(CC1101_RXBYTES)
        return (rxbytes & BYTES_IN_RXFIFO) != 0
    
    def receive_data(self):
        """
        Receive data packet (C++: ReceiveData())
        
        Returns:
            bytes: Received data or empty bytes if no data
        """
        if self._read_reg(CC1101_RXBYTES) & BYTES_IN_RXFIFO:
            # Get packet length
            size = self._read_reg(CC1101_RXFIFO)
            
            if size > 0 and size <= 61:
                # Read data
                data = self._read_burst(CC1101_RXFIFO, size)
                
                # Read status bytes (RSSI and LQI)
                status = self._read_burst(CC1101_RXFIFO, 2)
                
                # Flush RX FIFO
                self._strobe(CC1101_SFRX)
                self.set_rx()
                
                return bytes(data)
        
        # No data or error
        self._strobe(CC1101_SFRX)
        self.set_rx()
        return b''
    
    def receive_string(self):
        """
        Receive string data
        
        Returns:
            str: Received string or empty string if no data
        """
        data = self.receive_data()
        if data:
            try:
                return data.decode('utf-8')
            except:
                return str(data)
        return ""
    
    # ================ STATUS AND METRICS ================
    
    def get_rssi(self):
        """
        Get Received Signal Strength Indicator (C++: getRssi())
        
        Returns:
            float: RSSI in dBm
        """
        rssi_raw = self._read_reg(CC1101_RSSI)
        
        if rssi_raw >= 128:
            return (rssi_raw - 256) / 2 - 74
        else:
            return rssi_raw / 2 - 74
    
    def get_lqi(self):
        """
        Get Link Quality Indicator (C++: getLqi())
        
        Returns:
            int: LQI value (0-255, higher is better)
        """
        lqi_raw = self._read_reg(CC1101_LQI)
        return lqi_raw & 0x7F  # Mask CRC bit
    
    def check_crc(self):
        """
        Check CRC of received packet (C++: CheckCRC())
        
        Returns:
            bool: True if CRC is OK
        """
        lqi_raw = self._read_reg(CC1101_LQI)
        crc_ok = (lqi_raw >> 7) & 0x01
        
        if crc_ok == 1:
            return True
        else:
            # Flush RX FIFO and restart RX
            self._strobe(CC1101_SFRX)
            self.set_rx()
            return False
    
    def get_mode(self):
        """
        Get current mode (C++: getMode())
        
        Returns:
            int: 0=idle, 1=TX, 2=RX
        """
        return self.state
    
    # ================ HELPER FUNCTIONS ================
    
    def _split_mdmcfg2(self):
        """Split MDMCFG2 register (C++: Split_MDMCFG2())"""
        calc = self._read_reg(CC1101_MDMCFG2)
        
        self.m2DCOFF = 0
        self.m2MODFM = 0
        self.m2MANCH = 0
        self.m2SYNCM = 0
        
        if calc >= 128:
            calc -= 128
            self.m2DCOFF = 128
        if calc >= 16:
            calc -= 16
            self.m2MODFM = 16
        if calc >= 8:
            calc -= 8
            self.m2MANCH = 8
        
        self.m2SYNCM = calc
    
    def go_sleep(self):
        """Enter power down mode (C++: goSleep())"""
        self.state = 0
        self._strobe(0x36)  # Exit RX/TX
        self._strobe(0x39)  # Power down
        return True
    
    def dump_registers(self, start=0x00, end=0x2E):
        """Dump register values for debugging"""
        print("\nCC1101 Register Dump:")
        print("=" * 40)
        for addr in range(start, end + 1):
            value = self._read_reg(addr)
            print(f"  0x{addr:02X}: 0x{value:02X} ({value:3d})")
        print("=" * 40)
    
    def test(self):
        """Run basic self-test"""
        print("Running CC1101 self-test...")
        
        # Check chip ID
        partnum = self._read_reg(CC1101_PARTNUM)
        version = self._read_reg(CC1101_VERSION)
        
        print(f"  Chip ID: Part=0x{partnum:02X}, Version=0x{version:02X}")
        
        if partnum == 0x00 and version == 0x14:
            print("  ✓ Chip ID matches CC1101")
        else:
            print("  ⚠ Unexpected chip ID")
        
        # Check RSSI (should be in reasonable range)
        rssi = self.get_rssi()
        print(f"  RSSI: {rssi:.1f} dBm")
        
        # Check state
        print(f"  State: {self.state}")
        
        return True
