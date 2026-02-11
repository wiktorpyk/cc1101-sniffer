"""
MicroPython CC1101 Driver for RP2040 (Raspberry Pi Pico)
Refactored for clarity and simplicity – aligned with PEP 20 (Zen of Python)
"""

import machine
import time
from cc1101_constants import *

# ================ EXCEPTIONS ================
class CC1101Error(Exception):
    """Base exception for CC1101 driver errors."""


class CC1101InitializationError(CC1101Error):
    """Raised when CC1101 initialization fails."""


class CC1101CommunicationError(CC1101Error):
    """Raised when communication with CC1101 fails."""


class CC1101ParameterError(CC1101Error):
    """Raised when invalid parameters are provided."""


class CC1101TimeoutError(CC1101Error):
    """Raised when an operation times out."""


class CC1101:
    """CC1101 RF Transceiver Driver for MicroPython."""

    def __init__(
        self,
        spi_id=0,
        sck=2,
        mosi=3,
        miso=4,
        cs=5,
        gdo0=6,
        gdo2=7,
        baudrate=2000000,
    ):
        """
        Initialize CC1101 transceiver.

        Args:
            spi_id: SPI bus (0 or 1 for RP2040)
            sck: SCK pin
            mosi: MOSI pin
            miso: MISO pin
            cs: Chip Select pin
            gdo0: GDO0 pin
            gdo2: GDO2 pin
            baudrate: SPI speed (max 10 MHz)
        """
        self._spi = None
        self._cs = None
        self._gdo0 = None
        self._gdo2 = None

        self._setup_spi(spi_id, sck, mosi, miso, cs, baudrate)
        self._setup_gpio(gdo0, gdo2)

        # Operating state
        self._state = 0          # 0 = idle, 1 = TX, 2 = RX
        self._frequency_mhz = 433.92
        self._modulation = CC1101Modulation.ASK
        self._channel = 0
        self._power_dbm = 12
        self._ccmode = 0
        self._sync_word = (0xD3, 0x91)
        self._addr = 0x00

        # PA table (8 or 10 bytes)
        self._pa_table = [0] * 10

        # Last used band index (for calibration)
        self._last_band_index = 0

    # ------------------------------------------------------------------
    # Low-level SPI / GPIO
    # ------------------------------------------------------------------

    def _setup_spi(self, spi_id, sck, mosi, miso, cs, baudrate):
        """Configure SPI bus and chip select pin."""
        if spi_id not in (0, 1):
            raise ValueError("Invalid SPI ID: must be 0 or 1")

        self._cs = machine.Pin(cs, machine.Pin.OUT, value=1)
        self._spi = machine.SPI(
            spi_id,
            baudrate=baudrate,
            polarity=0,
            phase=0,
            bits=8,
            firstbit=machine.SPI.MSB,
            sck=machine.Pin(sck),
            mosi=machine.Pin(mosi),
            miso=machine.Pin(miso),
        )

    def _setup_gpio(self, gdo0, gdo2):
        """Configure GDO pins as inputs."""
        self._gdo0 = machine.Pin(gdo0, machine.Pin.IN)
        self._gdo2 = machine.Pin(gdo2, machine.Pin.IN)

    def _spi_transfer(self, tx_data, read_len=0):
        """
        Perform SPI transaction: assert CS, write tx_data, read read_len bytes.
        If read_len == 0, just write and return empty bytes.
        """
        self._cs.value(0)
        time.sleep_us(5)

        if read_len == 0:
            self._spi.write(tx_data)
            result = b''
        else:
            self._spi.write(tx_data)
            result = self._spi.read(read_len)

        time.sleep_us(5)
        self._cs.value(1)
        return result

    def _write_register(self, addr, value):
        """Write a single configuration register."""
        self._spi_transfer(bytes([addr, value]))

    def _read_register(self, addr):
        """Read a single configuration or status register."""
        data = self._spi_transfer(bytes([addr | CC1101SPI.READ_SINGLE]), 1)
        return data[0] if data else 0

    def _write_burst(self, addr, data):
        """Write multiple consecutive registers (burst)."""
        self._spi_transfer(bytes([addr | CC1101SPI.WRITE_BURST]) + bytes(data))

    def _read_burst(self, addr, length):
        """Read multiple consecutive registers (burst)."""
        return self._spi_transfer(bytes([addr | CC1101SPI.READ_BURST]), length)

    def _send_command(self, cmd):
        """Send a command strobe."""
        self._spi_transfer(bytes([cmd]))
        # Update internal state tracking
        if cmd == CC1101Registers.SRX:
            self._state = 2
        elif cmd == CC1101Registers.STX:
            self._state = 1
        elif cmd in (CC1101Registers.SIDLE, CC1101Registers.SPWD):
            self._state = 0

    # ------------------------------------------------------------------
    # Initialization and reset
    # ------------------------------------------------------------------

    def reset(self):
        """Perform hardware reset and wait for chip ready."""
        self._cs.value(0)
        time.sleep_ms(1)
        self._cs.value(1)
        time.sleep_ms(1)
        self._cs.value(0)

        # Wait for MISO (GDO2) to go low (chip ready)
        deadline = time.ticks_ms() + 100
        while self._gdo2.value() == 1 and time.ticks_diff(deadline, time.ticks_ms()) > 0:
            pass

        self._spi_transfer(bytes([CC1101Registers.SRES]))

        deadline = time.ticks_ms() + 100
        while self._gdo2.value() == 1 and time.ticks_diff(deadline, time.ticks_ms()) > 0:
            pass

        self._cs.value(1)
        time.sleep_ms(10)

    def initialize(
        self,
        frequency_mhz=433.92,
        modulation=CC1101Modulation.ASK,
        channel=0,
        power_dbm=12,
    ):
        """
        Fully initialize the CC1101.

        Args:
            frequency_mhz: Carrier frequency (300-928 MHz)
            modulation: Modulation type (MOD_* constants)
            channel: Channel number (0-255)
            power_dbm: Output power in dBm

        Raises:
            CC1101ParameterError: if parameters are out of range.
            CC1101InitializationError: if chip does not respond.
        """
        # Validate parameters
        if not 300 <= frequency_mhz <= 928:
            raise CC1101ParameterError("Frequency {} MHz out of range (300-928)".format(frequency_mhz))
        if modulation not in CC1101ModulationConfigs.CONFIGS:   # <-- FIXED
            raise CC1101ParameterError("Invalid modulation {}".format(modulation))
        if not 0 <= channel <= 255:
            raise CC1101ParameterError("Channel {} out of range (0-255)".format(channel))

        self.reset()

        # Verify chip communication
        partnum = self._read_register(CC1101Registers.PARTNUM)
        version = self._read_register(CC1101Registers.VERSION)
        if partnum != 0x00 or version != 0x14:
            raise CC1101InitializationError(
                "Chip ID mismatch: Part=0x{:02X}, Version=0x{:02X}".format(partnum, version)
            )

        # Store user settings
        self._frequency_mhz = frequency_mhz
        self._modulation = modulation
        self._channel = channel
        self._power_dbm = power_dbm

        # Apply default configuration (from C++ ELECHOUSE_CC1101)
        self._write_register(CC1101Registers.FSCTRL1, 0x06)
        self.set_ccmode(self._ccmode)
        self.set_frequency(frequency_mhz)      # includes calibration
        self._write_register(CC1101Registers.MDMCFG1, 0x02)
        self._write_register(CC1101Registers.MDMCFG0, 0xF8)
        self._write_register(CC1101Registers.CHANNR, channel)
        self._write_register(CC1101Registers.DEVIATN, 0x47)
        self._write_register(CC1101Registers.FREND1, 0x56)
        self._write_register(CC1101Registers.MCSM0, 0x18)
        self._write_register(CC1101Registers.FOCCFG, 0x16)
        self._write_register(CC1101Registers.BSCFG, 0x1C)
        self._write_register(CC1101Registers.AGCCTRL2, 0xC7)
        self._write_register(CC1101Registers.AGCCTRL1, 0x00)
        self._write_register(CC1101Registers.AGCCTRL0, 0xB2)
        self._write_register(CC1101Registers.FSCAL3, 0xE9)
        self._write_register(CC1101Registers.FSCAL2, 0x2A)
        self._write_register(CC1101Registers.FSCAL1, 0x00)
        self._write_register(CC1101Registers.FSCAL0, 0x1F)
        self._write_register(CC1101Registers.FSTEST, 0x59)
        self._write_register(CC1101Registers.TEST2, 0x81)
        self._write_register(CC1101Registers.TEST1, 0x35)
        self._write_register(CC1101Registers.TEST0, 0x09)
        self._write_register(CC1101Registers.PKTCTRL1, 0x04)
        self._write_register(CC1101Registers.ADDR, 0x00)
        self._write_register(CC1101Registers.PKTLEN, 0x00)

        # Apply modulation and power (restores MODFM, FREND0 and PA table)
        self.set_modulation(modulation)
        self.set_power(power_dbm)

    # ------------------------------------------------------------------
    # Frequency and calibration
    # ------------------------------------------------------------------

    def set_frequency(self, frequency_mhz):
        """
        Set the carrier frequency and recalibrate the synthesizer.

        Args:
            frequency_mhz: Frequency in MHz (300-928)

        Raises:
            CC1101ParameterError: if frequency out of range.
        """
        if not 300 <= frequency_mhz <= 928:
            raise CC1101ParameterError("Frequency {} MHz out of range".format(frequency_mhz))

        self._frequency_mhz = frequency_mhz

        # Convert MHz to 24-bit frequency word:
        #   carrier = (freq_word * 26e6) / 2^16   => freq_word = carrier / 396.75
        freq_word = int(round(frequency_mhz * 1_000_000 / 396.75))

        self._write_register(CC1101Registers.FREQ2, (freq_word >> 16) & 0xFF)
        self._write_register(CC1101Registers.FREQ1, (freq_word >> 8) & 0xFF)
        self._write_register(CC1101Registers.FREQ0, freq_word & 0xFF)

        self._calibrate_frequency()

    def _calibrate_frequency(self):
        """Apply band-specific calibration (FSCTRL0, TEST0, FSCAL2)."""
        # Find the band that contains the current frequency
        band_cfg = None
        for cfg in CC1101BandConfigs.CONFIGS:
            if cfg["min"] <= self._frequency_mhz <= cfg["max"]:
                band_cfg = cfg
                break

        if band_cfg is None:
            # Should never happen because we validated frequency earlier
            return

        cal_low, cal_high = band_cfg["cal_range"]
        # Linear interpolation for FSCTRL0
        fsctrl0 = int(
            cal_low
            + (cal_high - cal_low)
            * (self._frequency_mhz - band_cfg["min"])
            / (band_cfg["max"] - band_cfg["min"])
        )
        self._write_register(CC1101Registers.FSCTRL0, fsctrl0)

        # TEST0 selection (some bands have a low/high split)
        test0_val = band_cfg["test0_high"]
        if band_cfg["band_index"] in (1, 2, 3):
            # 300-348, 378-464, 779-899.99: use test0_low for low part of band
            split_freq = {
                1: 322.88,
                2: 430.5,
                3: 861.0,
            }.get(band_cfg["band_index"], None)
            if split_freq and self._frequency_mhz < split_freq:
                test0_val = band_cfg["test0_low"]
        self._write_register(CC1101Registers.TEST0, test0_val)

        # Adjust FSCAL2 for bands above threshold
        if band_cfg["band_index"] in (1, 2, 3, 4):
            fscal2 = self._read_register(CC1101Registers.FSCAL2)
            if fscal2 < 32:
                self._write_register(CC1101Registers.FSCAL2, fscal2 + 32)

        # If the band changed, reprogram PA table
        if self._last_band_index != band_cfg["band_index"]:
            self._last_band_index = band_cfg["band_index"]
            self.set_power(self._power_dbm)

    def set_clb(self, band, start, end):
        """
        Override calibration offset range for a frequency band.

        Args:
            band: Band number (1-4)
            start: New start calibration value
            end: New end calibration value

        Raises:
            CC1101ParameterError: if band is invalid.
        """
        for cfg in CC1101BandConfigs.CONFIGS:
            if cfg["band_index"] == band:
                cfg["cal_range"] = (start, end)
                break
        else:
            raise CC1101ParameterError("Invalid band {}".format(band))

        # Recalibrate if we are currently in this band
        self._calibrate_frequency()

    # ------------------------------------------------------------------
    # Modulation, data rate, deviation, etc.
    # ------------------------------------------------------------------

    def set_modulation(self, modulation):
        """
        Set the modulation format.

        Args:
            modulation: CC1101Modulation.FSK_2, CC1101Modulation.GFSK, CC1101Modulation.ASK, CC1101Modulation.FSK_4, CC1101Modulation.MSK
        """
        if modulation not in CC1101ModulationConfigs.CONFIGS:
            raise CC1101ParameterError("Invalid modulation {}".format(modulation))

        self._modulation = modulation
        cfg = CC1101ModulationConfigs.CONFIGS[modulation]

        # Update MDMCFG2: replace MODFM bits, keep others
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        mdmcfg2 = (mdmcfg2 & ~CC1101Masks.MODFM) | cfg["modfm"]
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

        # Update FREND0
        self._write_register(CC1101Registers.FREND0, cfg["frend0"])

        # Update PA table (ASK uses different PA entry)
        self.set_power(self._power_dbm)

    def set_dc_filter_off(self, disable):
        """
        Enable/disable the digital DC blocking filter.

        Args:
            disable: True to turn filter off, False to turn on.
        """
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        if disable:
            mdmcfg2 |= CC1101Masks.DCOFF
        else:
            mdmcfg2 &= ~CC1101Masks.DCOFF
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

    def set_manchester(self, enable):
        """
        Enable/disable Manchester encoding.

        Args:
            enable: True to enable, False to disable.
        """
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        if enable:
            mdmcfg2 |= CC1101Masks.MANCH
        else:
            mdmcfg2 &= ~CC1101Masks.MANCH
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

    def set_sync_mode(self, mode):
        """
        Set sync word qualifier mode.

        Args:
            mode: 0-7, see SYNC_* constants.
        """
        mode = min(max(mode, 0), 7)
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        mdmcfg2 = (mdmcfg2 & ~CC1101Masks.SYNCM) | mode
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

    def set_fec(self, enable):
        """
        Enable/disable Forward Error Correction.

        Args:
            enable: True to enable, False to disable.
        """
        mdmcfg1 = self._read_register(CC1101Registers.MDMCFG1)
        if enable:
            mdmcfg1 |= CC1101Masks.FEC_EN
        else:
            mdmcfg1 &= ~CC1101Masks.FEC_EN
        self._write_register(CC1101Registers.MDMCFG1, mdmcfg1)

    def set_preamble_len(self, length_code):
        """
        Set preamble length.

        Args:
            length_code: 0-7, actual bytes = 4^(length_code+1).
        """
        length_code = min(max(length_code, 0), 7) << 4
        mdmcfg1 = self._read_register(CC1101Registers.MDMCFG1)
        mdmcfg1 = (mdmcfg1 & ~CC1101Masks.PREAMBLE_LEN) | length_code
        self._write_register(CC1101Registers.MDMCFG1, mdmcfg1)

    def set_channel_spacing(self, spacing_khz):
        """
        Set channel spacing.

        Args:
            spacing_khz: Channel spacing in kHz (25.390625 - 405.456543)
        """
        spacing_khz = max(25.390625, min(spacing_khz, 405.456543))

        # Determine exponent (E)
        e = 0
        f = spacing_khz
        while f > 50.682068 and e < 15:
            f /= 2
            e += 1

        # Calculate mantissa (M) from remaining spacing
        m = int(round((f - 25.390625) / 0.0991825))
        m = min(max(m, 0), 255)

        self._write_register(CC1101Registers.MDMCFG1,
                             (self._read_register(CC1101Registers.MDMCFG1) & ~CC1101Masks.CHSP_E) | e)
        self._write_register(CC1101Registers.MDMCFG0, m)

    def set_rx_bandwidth(self, bw_khz):
        """
        Set receiver channel filter bandwidth.

        Args:
            bw_khz: Bandwidth in kHz (58.1 - 812.5 approx.)
        """
        bw_khz = max(58.1, min(bw_khz, 812.5))

        # Determine E and M (see CC1101 datasheet)
        e = 3
        f = bw_khz
        while f > 101.5625 and e > 0:
            f /= 2
            e -= 1

        m = 3
        while f > 58.1 and m > 0:
            f /= 1.25
            m -= 1

        rx_bw_code = (e << 6) | (m << 4)

        mdmcfg4 = self._read_register(CC1101Registers.MDMCFG4)
        mdmcfg4 = (mdmcfg4 & ~CC1101Masks.RX_BW) | rx_bw_code
        self._write_register(CC1101Registers.MDMCFG4, mdmcfg4)

    def set_data_rate(self, rate_kbps):
        """
        Set data rate.

        Args:
            rate_kbps: Data rate in kbps (0.0247955 - 1621.83)
        """
        rate_kbps = max(0.0247955, min(rate_kbps, 1621.83))

        # Determine exponent (E)
        e = 0
        f = rate_kbps
        while f > 0.0494942 and e < 20:
            f /= 2
            e += 1

        # Calculate mantissa (M)
        m = int(round((f - 0.0247955) / 0.00009685))
        m = min(max(m, 0), 255)

        mdmcfg4 = self._read_register(CC1101Registers.MDMCFG4)
        mdmcfg4 = (mdmcfg4 & ~CC1101Masks.DRATE_E) | e
        self._write_register(CC1101Registers.MDMCFG4, mdmcfg4)
        self._write_register(CC1101Registers.MDMCFG3, m)

    def set_deviation(self, deviation_khz):
        """
        Set frequency deviation for FSK modulations.

        Args:
            deviation_khz: Deviation in kHz (1.586914 - 380.859375)
        """
        deviation_khz = max(1.586914, min(deviation_khz, 380.859375))

        # Search table for the correct DEVIATN value
        f = 1.586914
        inc = 0.19836425
        c = 0
        for i in range(256):
            if f >= deviation_khz:
                c = i
                break
            f += inc
            if (i + 1) % 8 == 0:
                inc *= 2
        self._write_register(CC1101Registers.DEVIATN, c)

    # ------------------------------------------------------------------
    # Packet handling (sync word, address, CRC, etc.)
    # ------------------------------------------------------------------

    def set_sync_word(self, high, low=None):
        """
        Set the 16-bit sync word.

        Args:
            high: High byte or full 16-bit value.
            low: Low byte (if None, high is treated as 16-bit).
        """
        if low is None:
            low = high & 0xFF
            high = (high >> 8) & 0xFF

        self._sync_word = (high, low)
        self._write_register(CC1101Registers.SYNC1, high)
        self._write_register(CC1101Registers.SYNC0, low)

    def set_device_address(self, address):
        """
        Set the device address for address filtering.

        Args:
            address: 0-255.
        """
        if not 0 <= address <= 255:
            raise CC1101ParameterError("Address {} out of range".format(address))
        self._addr = address
        self._write_register(CC1101Registers.ADDR, address)

    def set_preamble_quality_threshold(self, pqt):
        """
        Set Preamble Quality Estimator threshold.

        Args:
            pqt: 0-7.
        """
        pqt = min(max(pqt, 0), 7) << 5
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        pktctrl1 = (pktctrl1 & ~CC1101Masks.PQT) | pqt
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_crc_autoflush(self, enable):
        """
        Enable/disable automatic RX FIFO flush when CRC is invalid.

        Args:
            enable: True to enable auto-flush.
        """
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        if enable:
            pktctrl1 |= CC1101Masks.CRC_AUTOFLUSH
        else:
            pktctrl1 &= ~CC1101Masks.CRC_AUTOFLUSH
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_append_status(self, enable):
        """
        Enable/disable appending RSSI and LQI status bytes to RX payload.

        Args:
            enable: True to append status.
        """
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        if enable:
            pktctrl1 |= CC1101Masks.APPEND_STATUS
        else:
            pktctrl1 &= ~CC1101Masks.APPEND_STATUS
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_address_check(self, mode):
        """
        Set address check mode.

        Args:
            mode: 0=no check, 1=check no broadcast,
                  2=check + 0x00 broadcast, 3=check + 0x00/0xFF broadcast.
        """
        mode = min(max(mode, 0), 3)
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        pktctrl1 = (pktctrl1 & ~CC1101Masks.ADR_CHK) | mode
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_white_data(self, enable):
        """
        Enable/disable data whitening.

        Args:
            enable: True to enable.
        """
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        if enable:
            pktctrl0 |= CC1101Masks.WHITE_DATA
        else:
            pktctrl0 &= ~CC1101Masks.WHITE_DATA
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_packet_format(self, fmt):
        """
        Set packet format.

        Args:
            fmt: 0=normal, 1=reserved, 2=random TX, 3=async serial.
        """
        fmt = min(max(fmt, 0), 3) << 4
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        pktctrl0 = (pktctrl0 & ~CC1101Masks.PKT_FORMAT) | fmt
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_crc(self, enable):
        """
        Enable/disable CRC calculation and verification.

        Args:
            enable: True to enable.
        """
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        if enable:
            pktctrl0 |= CC1101Masks.CRC_EN
        else:
            pktctrl0 &= ~CC1101Masks.CRC_EN
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_length_config(self, config):
        """
        Set packet length configuration.

        Args:
            config: 0=fixed, 1=variable, 2=infinite, 3=reserved.
        """
        config = min(max(config, 0), 3)
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        pktctrl0 = (pktctrl0 & ~CC1101Masks.LENGTH_CONFIG) | config
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_packet_length(self, length):
        """
        Set fixed packet length (used when length config = fixed).

        Args:
            length: 0-255.
        """
        self._write_register(CC1101Registers.PKTLEN, length & 0xFF)

    # ------------------------------------------------------------------
    # Output power and PA table
    # ------------------------------------------------------------------

    def set_power(self, power_dbm):
        """
        Set output power level.

        Args:
            power_dbm: Desired output power in dBm (depends on frequency band).
        """
        self._power_dbm = power_dbm

        # Find current band configuration
        band_cfg = None
        for cfg in CC1101BandConfigs.CONFIGS:
            if cfg["min"] <= self._frequency_mhz <= cfg["max"]:
                band_cfg = cfg
                break

        if band_cfg is None:
            return

        pa_table = band_cfg["pa_table"]

        # Map power level to index into PA table
        idx = 4  # default ~0 dBm
        for threshold, index in CC1101PowerLevels.LEVELS:
            if power_dbm <= threshold:
                idx = index
                break

        # Ensure index is within table bounds
        idx = min(idx, len(pa_table) - 1)
        pa_value = pa_table[idx]

        # Build PA table for current modulation
        # For ASK, PATABLE[0] = 0, PATABLE[1] = PA value
        # For others, PATABLE[0] = PA value, PATABLE[1] = 0
        new_patable = [0] * 8
        if self._modulation == CC1101Modulation.ASK:
            new_patable[0] = 0
            new_patable[1] = pa_value
        else:
            new_patable[0] = pa_value
            new_patable[1] = 0

        self._pa_table = new_patable
        self._write_burst(CC1101Registers.PATABLE, new_patable)

    # ------------------------------------------------------------------
    # Operating modes
    # ------------------------------------------------------------------

    def set_ccmode(self, mode):
        """
        Set CC mode (legacy / normal).

        Args:
            mode: 0 or 1.
        """
        self._ccmode = mode

        if mode == 1:
            self._write_register(CC1101Registers.IOCFG2, 0x0B)
            self._write_register(CC1101Registers.IOCFG0, 0x06)
            self._write_register(CC1101Registers.PKTCTRL0, 0x05)
            self._write_register(CC1101Registers.MDMCFG3, 0xF8)
            # Preserve RX BW bits in MDMCFG4
            mdmcfg4 = self._read_register(CC1101Registers.MDMCFG4)
            mdmcfg4 = (mdmcfg4 & ~CC1101Masks.RX_BW) | 11
            self._write_register(CC1101Registers.MDMCFG4, mdmcfg4)
        else:
            self._write_register(CC1101Registers.IOCFG2, 0x0D)
            self._write_register(CC1101Registers.IOCFG0, 0x0D)
            self._write_register(CC1101Registers.PKTCTRL0, 0x32)
            self._write_register(CC1101Registers.MDMCFG3, 0x93)
            mdmcfg4 = self._read_register(CC1101Registers.MDMCFG4)
            mdmcfg4 = (mdmcfg4 & ~CC1101Masks.RX_BW) | 7
            self._write_register(CC1101Registers.MDMCFG4, mdmcfg4)

        # Restore modulation settings (MODFM bits may have been lost)
        self.set_modulation(self._modulation)

    def set_idle_mode(self):
        """Switch to IDLE state."""
        self._send_command(CC1101Registers.SIDLE)

    def set_receive_mode(self, frequency_mhz=None):
        """
        Switch to RX mode.

        Args:
            frequency_mhz: If provided, change frequency first.
        """
        if frequency_mhz is not None:
            self.set_idle_mode()
            self.set_frequency(frequency_mhz)
        self._send_command(CC1101Registers.SRX)

    def set_transmit_mode(self, frequency_mhz=None):
        """
        Switch to TX mode.

        Args:
            frequency_mhz: If provided, change frequency first.
        """
        if frequency_mhz is not None:
            self.set_idle_mode()
            self.set_frequency(frequency_mhz)
        self._send_command(CC1101Registers.STX)

    def power_down(self):
        """Enter power-down (sleep) mode."""
        self.set_idle_mode()
        self._send_command(CC1101Registers.SPWD)

    # ------------------------------------------------------------------
    # Data transmission
    # ------------------------------------------------------------------

    def send_data(self, data, timeout_ms=1000):
        """
        Send a data packet using GDO0 to detect completion.

        Args:
            data: Bytes to send (max 61).
            timeout_ms: Maximum time to wait for sync and packet transmission.

        Raises:
            CC1101ParameterError: if data too long.
            CC1101TimeoutError: if transmission times out.
        """
        if len(data) > 61:
            raise CC1101ParameterError("Data length {} > 61".format(len(data)))

        # Write length + payload to TX FIFO
        self._write_register(CC1101Registers.TXFIFO, len(data))
        self._write_burst(CC1101Registers.TXFIFO, list(data))

        self.set_idle_mode()
        self.set_transmit_mode()

        # Wait for sync word sent (GDO0 high)
        deadline = time.ticks_ms() + timeout_ms
        while self._gdo0.value() == 0:
            if time.ticks_diff(deadline, time.ticks_ms()) < 0:
                raise CC1101TimeoutError("Sync word transmission timeout")
            time.sleep_ms(1)

        # Wait for packet end (GDO0 low)
        deadline = time.ticks_ms() + timeout_ms
        while self._gdo0.value() == 1:
            if time.ticks_diff(deadline, time.ticks_ms()) < 0:
                raise CC1101TimeoutError("Packet transmission timeout")
            time.sleep_ms(1)

        self._send_command(CC1101Registers.SFTX)  # flush TX FIFO
        self._state = 1

    def send_data_delay(self, data, delay_ms=10):
        """
        Send a data packet using a fixed delay instead of GDO0 polling.

        Args:
            data: Bytes to send (max 61).
            delay_ms: Delay after starting transmission.

        Raises:
            CC1101ParameterError: if data too long.
        """
        if len(data) > 61:
            raise CC1101ParameterError("Data length {} > 61".format(len(data)))

        self._write_register(CC1101Registers.TXFIFO, len(data))
        self._write_burst(CC1101Registers.TXFIFO, list(data))

        self.set_idle_mode()
        self.set_transmit_mode()
        time.sleep_ms(delay_ms)

        self._send_command(CC1101Registers.SFTX)
        self._state = 1

    def send_string(self, text, use_delay=False, **kwargs):
        """
        Send a string (UTF-8 encoded).

        Args:
            text: String to send.
            use_delay: If True, use send_data_delay().
            **kwargs: Passed to send_data() or send_data_delay().
        """
        if use_delay:
            self.send_data_delay(text.encode('utf-8'), **kwargs)
        else:
            self.send_data(text.encode('utf-8'), **kwargs)

    # ------------------------------------------------------------------
    # Data reception
    # ------------------------------------------------------------------

    def check_receive_ready(self):
        """
        Check if a packet is ready using GDO0.

        Returns:
            True if GDO0 is high (sync detected / packet received).
        """
        if self._state != 2:
            self.set_receive_mode()
        return self._gdo0.value() == 1

    def check_rx_fifo(self, delay_ms=0):
        """
        Check if data is present in RX FIFO.

        Args:
            delay_ms: Wait this many ms before checking.

        Returns:
            True if RX FIFO contains at least one byte.
        """
        if self._state != 2:
            self.set_receive_mode()
        if delay_ms > 0:
            time.sleep_ms(delay_ms)

        rxbytes = self._read_register(CC1101Registers.RXBYTES)
        return (rxbytes & 0x7F) != 0

    def receive_data(self):
        """
        Read a packet from the RX FIFO.

        Returns:
            Received payload as bytes, or empty bytes if FIFO empty.

        Raises:
            CC1101CommunicationError: if packet length is invalid.
        """
        rxbytes = self._read_register(CC1101Registers.RXBYTES)
        if (rxbytes & 0x7F) == 0:
            self._send_command(CC1101Registers.SFRX)
            self.set_receive_mode()
            return b''

        # First byte is packet length
        packet_len = self._read_register(CC1101Registers.RXFIFO)

        if not 0 < packet_len <= 61:
            self._send_command(CC1101Registers.SFRX)
            self.set_receive_mode()
            # Return empty bytes for invalid packets instead of raising exception
            # This handles common RF communication artifacts gracefully
            return b''

        # Read payload
        payload = self._read_burst(CC1101Registers.RXFIFO, packet_len)

        # Read and discard RSSI/LQI status bytes
        self._read_burst(CC1101Registers.RXFIFO, 2)

        self._send_command(CC1101Registers.SFRX)
        self.set_receive_mode()
        return bytes(payload)

    def receive_string(self):
        """
        Receive a packet and decode as UTF-8 string.

        Returns:
            Decoded string, or raw bytes representation if decoding fails.
        """
        data = self.receive_data()
        if not data:
            return ""
        try:
            return data.decode('utf-8')
        except UnicodeDecodeError:
            return str(data)

    # ------------------------------------------------------------------
    # Status information
    # ------------------------------------------------------------------

    def get_rssi(self):
        """
        Read current RSSI value.

        Returns:
            RSSI in dBm.
        """
        rssi = self._read_register(CC1101Registers.RSSI)
        if rssi >= 128:
            rssi -= 256
        return rssi / 2 - 74

    def get_lqi(self):
        """
        Read Link Quality Indicator (without CRC bit).

        Returns:
            LQI value (0-127).
        """
        return self._read_register(CC1101Registers.LQI) & 0x7F

    def check_crc(self):
        """
        Check if last received packet had valid CRC.

        Returns:
            True if CRC OK, False otherwise (and flushes RX FIFO).
        """
        lqi = self._read_register(CC1101Registers.LQI)
        crc_ok = (lqi >> 7) & 1
        if not crc_ok:
            self._send_command(CC1101Registers.SFRX)
            self.set_receive_mode()
        return bool(crc_ok)

    def get_cc1101(self):
        """
        Quick check if CC1101 is responding on SPI.

        Returns:
            True if chip responds with a non-zero version.
        """
        try:
            return self._read_register(CC1101Registers.VERSION) > 0
        except:
            return False

    # ------------------------------------------------------------------
    # Debugging
    # ------------------------------------------------------------------

    def dump_registers(self, start=0x00, end=0x2E):
        """Print a formatted dump of configuration registers."""
        print("\nCC1101 Register Dump:")
        print("=" * 40)
        for addr in range(start, end + 1):
            val = self._read_register(addr)
            print("  0x{:02X}: 0x{:02X} ({:3d})".format(addr, val, val))
        print("=" * 40)

    def self_test(self):
        """
        Run a simple self‑test.

        Returns:
            True if chip ID is as expected.
        """
        print("Running CC1101 self-test...")
        part = self._read_register(CC1101Registers.PARTNUM)
        ver = self._read_register(CC1101Registers.VERSION)
        print("  Chip ID: Part=0x{:02X}, Version=0x{:02X}".format(part, ver))
        chip_ok = (part == 0x00 and ver == 0x14)
        print("  RSSI: {:.1f} dBm".format(self.get_rssi()))
        print("  State: {}".format(self._state))
        return chip_ok

    # ------------------------------------------------------------------
    # Properties (read‑only access to current settings)
    # ------------------------------------------------------------------

    @property
    def mode(self):
        """Current mode: 0=idle, 1=TX, 2=RX."""
        return self._state

    @property
    def frequency(self):
        """Current frequency in MHz."""
        return self._frequency_mhz

    @property
    def modulation(self):
        """Current modulation type."""
        return self._modulation

    @property
    def channel(self):
        """Current channel number."""
        return self._channel

    @property
    def power(self):
        """Current output power in dBm."""
        return self._power_dbm

    @property
    def ccmode(self):
        """Current CC mode (0 or 1)."""
        return self._ccmode