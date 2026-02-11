"""
MicroPython CC1101 driver for RP2040 (Raspberry Pi Pico).

Provides configuration and basic packet TX/RX. Designed for clarity and
maintainability; comments explain the intent behind each operation.
"""

import machine
import time
from cc1101_constants import *

# ================ EXCEPTIONS ================
class CC1101Error(Exception):
    """Base class for all driver‑specific exceptions."""


class CC1101InitializationError(CC1101Error):
    """Raised when the chip fails to respond or identify itself."""


class CC1101CommunicationError(CC1101Error):
    """Raised when an SPI transaction does not complete as expected."""


class CC1101ParameterError(CC1101Error):
    """Raised when an argument is out of range or invalid."""


class CC1101TimeoutError(CC1101Error):
    """Raised when an operation (e.g., packet transmission) times out."""


class CC1101:
    """Driver for the CC1101 sub‑GHz RF transceiver."""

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
        Initialise SPI, GPIO and internal state; does not touch chip registers.

        Args:
            spi_id: SPI bus number (0 or 1 on RP2040)
            sck, mosi, miso, cs: Pin numbers for SPI and chip select
            gdo0, gdo2: Pin numbers for GDO0 and GDO2 (used for status polling)
            baudrate: SPI clock speed (max 10 MHz recommended)
        """
        self._spi = None
        self._cs = None
        self._gdo0 = None
        self._gdo2 = None

        self._setup_spi(spi_id, sck, mosi, miso, cs, baudrate)
        self._setup_gpio(gdo0, gdo2)

        # Track internal state to avoid unnecessary commands
        self._state = 0          # 0 = idle, 1 = TX, 2 = RX
        self._frequency_mhz = 433.92
        self._modulation = CC1101Modulation.ASK
        self._channel = 0
        self._power_dbm = 12
        self._sync_word = (0xD3, 0x91)
        self._addr = 0x00

        self._pa_table = [0] * 8      # PATABLE cache
        self._last_band_index = 0     # For band‑change detection during calibration

    # ------------------------------------------------------------------
    # Low‑level SPI and GPIO
    # ------------------------------------------------------------------

    def _setup_spi(self, spi_id, sck, mosi, miso, cs, baudrate):
        """Configure SPI bus and chip‑select pin (active low)."""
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
        """GDO pins are used as inputs to detect packet events and chip ready."""
        self._gdo0 = machine.Pin(gdo0, machine.Pin.IN)
        self._gdo2 = machine.Pin(gdo2, machine.Pin.IN)

    def _spi_transfer(self, tx_data, read_len=0):
        """
        Perform an SPI transaction.

        Chip Select is asserted, the bytes in `tx_data` are clocked out,
        and if `read_len` > 0, that many bytes are read back.
        Returns the read bytes or an empty bytes object.
        """
        self._cs.value(0)
        time.sleep_us(5)          # t_CS_READY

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
        """Write multiple consecutive registers (burst mode)."""
        self._spi_transfer(bytes([addr | CC1101SPI.WRITE_BURST]) + bytes(data))

    def _read_burst(self, addr, length):
        """Read multiple consecutive registers (burst mode)."""
        return self._spi_transfer(bytes([addr | CC1101SPI.READ_BURST]), length)

    def _send_command(self, cmd):
        """Send a command strobe (e.g., SRX, STX, SIDLE)."""
        self._spi_transfer(bytes([cmd]))
        # Keep our state machine in sync
        if cmd == CC1101Registers.SRX:
            self._state = 2
        elif cmd == CC1101Registers.STX:
            self._state = 1
        elif cmd in (CC1101Registers.SIDLE, CC1101Registers.SPWD):
            self._state = 0

    # ------------------------------------------------------------------
    # Initialisation and reset
    # ------------------------------------------------------------------

    def reset(self):
        """Perform a hardware reset and wait for the chip to become ready."""
        self._cs.value(0)
        time.sleep_ms(1)
        self._cs.value(1)
        time.sleep_ms(1)
        self._cs.value(0)

        # GDO2 (MISO) is pulled low when the chip is ready after reset
        deadline = time.ticks_ms() + 100
        while self._gdo2.value() == 1 and time.ticks_diff(deadline, time.ticks_ms()) > 0:
            pass

        self._spi_transfer(bytes([CC1101Registers.SRES]))  # Reset command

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
        Fully configure the CC1101 for operation.

        Resets the chip, verifies communication, then writes a complete
        register configuration suitable for packet‑oriented communication.

        Raises:
            CC1101ParameterError: if a parameter is out of range
            CC1101InitializationError: if the chip does not identify itself
        """
        # Validate user parameters before touching hardware
        if not 300 <= frequency_mhz <= 928:
            raise CC1101ParameterError(f"Frequency {frequency_mhz} MHz out of range (300-928)")
        if modulation not in CC1101ModulationConfigs.CONFIGS:
            raise CC1101ParameterError(f"Invalid modulation {modulation}")
        if not 0 <= channel <= 255:
            raise CC1101ParameterError(f"Channel {channel} out of range (0-255)")

        self.reset()

        # Confirm that the chip is alive and is a CC1101
        partnum = self._read_register(CC1101Registers.PARTNUM)
        version = self._read_register(CC1101Registers.VERSION)
        if partnum != 0x00 or version != 0x14:
            raise CC1101InitializationError(
                f"Chip ID mismatch: Part=0x{partnum:02X}, Version=0x{version:02X}"
            )

        # Store current settings
        self._frequency_mhz = frequency_mhz
        self._modulation = modulation
        self._channel = channel
        self._power_dbm = power_dbm

        # Apply a proven default configuration (derived from ELECHOUSE_CC1101)
        self._write_register(CC1101Registers.FSCTRL1, 0x06)
        self.set_frequency(frequency_mhz)          # includes calibration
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
        self._write_register(CC1101Registers.PKTCTRL1, 0x04)   # Append status, no address check
        self._write_register(CC1101Registers.ADDR, 0x00)
        self._write_register(CC1101Registers.PKTLEN, 0x00)

        # --- Packet mode setup ---
        # Use variable length packets, enable CRC, normal packet format
        self._write_register(CC1101Registers.PKTCTRL0, 0x05)   # 0b00000101
        # GDO0 signals sync word detect / packet end; GDO2 indicates chip ready
        self._write_register(CC1101Registers.IOCFG2, 0x0D)     # CHIP_RDYn
        self._write_register(CC1101Registers.IOCFG0, 0x0D)     # SYNC / packet end

        # Apply modulation and output power (restores MODFM, FREND0, PATABLE)
        self.set_modulation(modulation)
        self.set_power(power_dbm)

    # ------------------------------------------------------------------
    # Frequency and calibration
    # ------------------------------------------------------------------

    def set_frequency(self, frequency_mhz):
        """
        Set the carrier frequency and recalibrate the synthesizer.

        The 24‑bit frequency word is calculated from the desired frequency
        and the 26 MHz crystal reference.
        """
        if not 300 <= frequency_mhz <= 928:
            raise CC1101ParameterError(f"Frequency {frequency_mhz} MHz out of range")

        self._frequency_mhz = frequency_mhz

        # FREQ = (f_carrier * 2^16) / 26e6
        freq_word = int(round(frequency_mhz * 1_000_000 * 65536 / 26_000_000))

        self._write_register(CC1101Registers.FREQ2, (freq_word >> 16) & 0xFF)
        self._write_register(CC1101Registers.FREQ1, (freq_word >> 8) & 0xFF)
        self._write_register(CC1101Registers.FREQ0, freq_word & 0xFF)

        self._calibrate_frequency()

    def _calibrate_frequency(self):
        """
        Perform band‑specific calibration tweaks.

        Adjust FSCTRL0 (VCO calibration offset) linearly across the band,
        select the appropriate TEST0 value for the VCO current, and fix
        FSCAL2 if necessary. Re‑apply the PA table if the frequency band changed.
        """
        # Determine which frequency band we are in
        band_cfg = None
        for cfg in CC1101BandConfigs.CONFIGS:
            if cfg["min"] <= self._frequency_mhz <= cfg["max"]:
                band_cfg = cfg
                break

        if band_cfg is None:
            return  # Should never happen due to earlier validation

        cal_low, cal_high = band_cfg["cal_range"]
        # Linear interpolation for FSCTRL0 between the calibrated endpoints
        fsctrl0 = int(
            cal_low
            + (cal_high - cal_low)
            * (self._frequency_mhz - band_cfg["min"])
            / (band_cfg["max"] - band_cfg["min"])
        )
        self._write_register(CC1101Registers.FSCTRL0, fsctrl0)

        # VCO current calibration: use low or high setting based on frequency
        test0_val = band_cfg["test0_high"]
        if band_cfg["band_index"] in (1, 2, 3):
            split_freq = {
                1: 322.88,
                2: 430.5,
                3: 861.0,
            }[band_cfg["band_index"]]
            if self._frequency_mhz < split_freq:
                test0_val = band_cfg["test0_low"]
        self._write_register(CC1101Registers.TEST0, test0_val)

        # For bands 1‑4, increase FSCAL2 if it is below 32 (improves VCO gain)
        if band_cfg["band_index"] in (1, 2, 3, 4):
            fscal2 = self._read_register(CC1101Registers.FSCAL2)
            if fscal2 < 32:
                self._write_register(CC1101Registers.FSCAL2, fscal2 + 32)

        # If we switched bands, the PA table must be reloaded
        if self._last_band_index != band_cfg["band_index"]:
            self._last_band_index = band_cfg["band_index"]
            self.set_power(self._power_dbm)

    def set_clb(self, band, start, end):
        """
        Override the calibration offset range for a given frequency band.

        This is useful if the default calibration values are not optimal
        for your particular crystal or layout.
        """
        for cfg in CC1101BandConfigs.CONFIGS:
            if cfg["band_index"] == band:
                cfg["cal_range"] = (start, end)
                break
        else:
            raise CC1101ParameterError(f"Invalid band {band}")

        # Re‑calibrate if we are currently in the modified band
        self._calibrate_frequency()

    # ------------------------------------------------------------------
    # Modulation, data rate, deviation, etc.
    # ------------------------------------------------------------------

    def set_modulation(self, modulation):
        """
        Change the modulation format (2‑FSK, GFSK, ASK, 4‑FSK, MSK).

        Updates MDMCFG2.MODFM, FREND0, and reloads the PA table because
        ASK requires a different PATABLE layout.
        """
        if modulation not in CC1101ModulationConfigs.CONFIGS:
            raise CC1101ParameterError(f"Invalid modulation {modulation}")

        self._modulation = modulation
        cfg = CC1101ModulationConfigs.CONFIGS[modulation]

        # Replace the MODFM field, preserve other bits
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        mdmcfg2 = (mdmcfg2 & ~CC1101Masks.MODFM) | cfg["modfm"]
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

        self._write_register(CC1101Registers.FREND0, cfg["frend0"])

        # ASK uses a different PATABLE entry; reload current power setting
        self.set_power(self._power_dbm)

    def set_dc_filter_off(self, disable):
        """
        Control the digital DC blocking filter.

        Disabling the filter may improve reception of very short packets
        or certain modulation types.
        """
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        if disable:
            mdmcfg2 |= CC1101Masks.DCOFF
        else:
            mdmcfg2 &= ~CC1101Masks.DCOFF
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

    def set_manchester(self, enable):
        """Enable or disable Manchester encoding (self‑clocking)."""
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        if enable:
            mdmcfg2 |= CC1101Masks.MANCH
        else:
            mdmcfg2 &= ~CC1101Masks.MANCH
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

    def set_sync_mode(self, mode):
        """
        Set the sync word qualifier mode (see CC1101Sync).

        Controls how many bits of the sync word must match and whether
        carrier sense is required.
        """
        mode = min(max(mode, 0), 7)
        mdmcfg2 = self._read_register(CC1101Registers.MDMCFG2)
        mdmcfg2 = (mdmcfg2 & ~CC1101Masks.SYNCM) | mode
        self._write_register(CC1101Registers.MDMCFG2, mdmcfg2)

    def set_fec(self, enable):
        """Enable/disable Forward Error Correction (convolutional coding)."""
        mdmcfg1 = self._read_register(CC1101Registers.MDMCFG1)
        if enable:
            mdmcfg1 |= CC1101Masks.FEC_EN
        else:
            mdmcfg1 &= ~CC1101Masks.FEC_EN
        self._write_register(CC1101Registers.MDMCFG1, mdmcfg1)

    def set_preamble_len(self, length_code):
        """
        Set preamble length.

        The actual length = 4^(length_code+1) bytes.
        Acceptable values: 0..7.
        """
        length_code = min(max(length_code, 0), 7) << 4
        mdmcfg1 = self._read_register(CC1101Registers.MDMCFG1)
        mdmcfg1 = (mdmcfg1 & ~CC1101Masks.PREAMBLE_LEN) | length_code
        self._write_register(CC1101Registers.MDMCFG1, mdmcfg1)

    def set_channel_spacing(self, spacing_khz):
        """
        Set channel spacing for multi‑channel operation.

        Formula: f_chsp = (256 + MDMCFG0) * 2^(MDMCFG1.CHSP_E) * (XTAL / 2^18).
        This routine finds suitable exponent and mantissa.
        """
        spacing_khz = max(25.390625, min(spacing_khz, 405.456543))

        e = 0
        f = spacing_khz
        while f > 50.682068 and e < 15:
            f /= 2
            e += 1

        m = int(round((f - 25.390625) / 0.0991825))
        m = min(max(m, 0), 255)

        self._write_register(CC1101Registers.MDMCFG1,
                             (self._read_register(CC1101Registers.MDMCFG1) & ~CC1101Masks.CHSP_E) | e)
        self._write_register(CC1101Registers.MDMCFG0, m)

    def set_rx_bandwidth(self, bw_khz):
        """
        Configure the receiver channel filter bandwidth.

        Trade‑off: narrower bandwidth improves selectivity but may distort
        the signal for high data rates.
        """
        bw_khz = max(58.1, min(bw_khz, 812.5))

        # Determine exponent (E) and mantissa (M) according to datasheet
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
        Set the data rate (0.0248 – 1621.83 kbps).

        The mantissa (MDMCFG3) and exponent (MDMCFG4.DRATE_E) are computed
        to achieve the requested rate as closely as possible.
        """
        rate_kbps = max(0.0247955, min(rate_kbps, 1621.83))

        e = 0
        f = rate_kbps
        while f > 0.0494942 and e < 20:
            f /= 2
            e += 1

        m = int(round((f - 0.0247955) / 0.00009685))
        m = min(max(m, 0), 255)

        mdmcfg4 = self._read_register(CC1101Registers.MDMCFG4)
        mdmcfg4 = (mdmcfg4 & ~CC1101Masks.DRATE_E) | e
        self._write_register(CC1101Registers.MDMCFG4, mdmcfg4)
        self._write_register(CC1101Registers.MDMCFG3, m)

    def set_deviation(self, deviation_khz):
        """
        Set frequency deviation for FSK modulations.

        The register DEVIATN encodes deviation with a mantissa‑exponent scheme.
        This function performs a table walk to find the best value.
        """
        deviation_khz = max(1.586914, min(deviation_khz, 380.859375))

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
        Set the 16‑bit sync word.

        The sync word is used to identify the start of a packet.
        Both bytes must match the transmitted sync word exactly.
        """
        if low is None:
            low = high & 0xFF
            high = (high >> 8) & 0xFF

        self._sync_word = (high, low)
        self._write_register(CC1101Registers.SYNC1, high)
        self._write_register(CC1101Registers.SYNC0, low)

    def set_device_address(self, address):
        """
        Set the device address for hardware address filtering.

        When address check is enabled, packets with a mismatching address
        are automatically discarded.
        """
        if not 0 <= address <= 255:
            raise CC1101ParameterError(f"Address {address} out of range")
        self._addr = address
        self._write_register(CC1101Registers.ADDR, address)

    def set_preamble_quality_threshold(self, pqt):
        """
        Set the preamble quality estimator threshold.

        Higher values require a longer stable preamble before sync is accepted.
        """
        pqt = min(max(pqt, 0), 7) << 5
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        pktctrl1 = (pktctrl1 & ~CC1101Masks.PQT) | pqt
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_crc_autoflush(self, enable):
        """
        Enable automatic flushing of the RX FIFO when a CRC error occurs.

        Useful for reducing MCU overhead when only error‑free packets are wanted.
        """
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        if enable:
            pktctrl1 |= CC1101Masks.CRC_AUTOFLUSH
        else:
            pktctrl1 &= ~CC1101Masks.CRC_AUTOFLUSH
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_append_status(self, enable):
        """
        Enable appending RSSI and LQI bytes to the received payload.

        This adds two extra bytes at the end of each packet, which can be
        used for link quality analysis.
        """
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        if enable:
            pktctrl1 |= CC1101Masks.APPEND_STATUS
        else:
            pktctrl1 &= ~CC1101Masks.APPEND_STATUS
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_address_check(self, mode):
        """
        Configure address check mode.

        0: no check, 1: check no broadcast,
        2: check + broadcast address 0x00, 3: check + broadcast 0x00 and 0xFF.
        """
        mode = min(max(mode, 0), 3)
        pktctrl1 = self._read_register(CC1101Registers.PKTCTRL1)
        pktctrl1 = (pktctrl1 & ~CC1101Masks.ADR_CHK) | mode
        self._write_register(CC1101Registers.PKTCTRL1, pktctrl1)

    def set_white_data(self, enable):
        """Enable/disable data whitening (scrambling to avoid long runs of zeros)."""
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        if enable:
            pktctrl0 |= CC1101Masks.WHITE_DATA
        else:
            pktctrl0 &= ~CC1101Masks.WHITE_DATA
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_packet_format(self, fmt):
        """
        Select packet format.

        0: normal, 1: reserved, 2: random TX, 3: asynchronous serial.
        For normal packet mode use 0.
        """
        fmt = min(max(fmt, 0), 3) << 4
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        pktctrl0 = (pktctrl0 & ~CC1101Masks.PKT_FORMAT) | fmt
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_crc(self, enable):
        """Enable/disable automatic CRC calculation and verification."""
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        if enable:
            pktctrl0 |= CC1101Masks.CRC_EN
        else:
            pktctrl0 &= ~CC1101Masks.CRC_EN
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_length_config(self, config):
        """
        Set packet length configuration.

        0: fixed length (PKTLEN), 1: variable (first byte = length),
        2: infinite, 3: reserved.
        """
        config = min(max(config, 0), 3)
        pktctrl0 = self._read_register(CC1101Registers.PKTCTRL0)
        pktctrl0 = (pktctrl0 & ~CC1101Masks.LENGTH_CONFIG) | config
        self._write_register(CC1101Registers.PKTCTRL0, pktctrl0)

    def set_packet_length(self, length):
        """
        Set fixed packet length (used when length_config = fixed).

        Length is the payload size in bytes.
        """
        self._write_register(CC1101Registers.PKTLEN, length & 0xFF)

    # ------------------------------------------------------------------
    # Output power and PA table
    # ------------------------------------------------------------------

    def set_power(self, power_dbm):
        """
        Set output power level.

        The actual output power depends on the frequency band and the
        modulation (ASK vs. others). The driver selects the closest
        available PA setting.
        """
        self._power_dbm = power_dbm

        # Identify current frequency band to get the correct PA table
        band_cfg = None
        for cfg in CC1101BandConfigs.CONFIGS:
            if cfg["min"] <= self._frequency_mhz <= cfg["max"]:
                band_cfg = cfg
                break

        if band_cfg is None:
            return

        pa_table = band_cfg["pa_table"]   # 8 entries

        # Map desired power (dBm) to an index into the band's PA table
        idx = 4  # default ~0 dBm
        for threshold, index in CC1101PowerLevels.LEVELS:
            if power_dbm <= threshold:
                idx = index
                break

        idx = min(idx, len(pa_table) - 1)
        pa_value = pa_table[idx]

        # ASK modulation uses a different PATABLE layout:
        #   entry 0 = 0, entry 1 = PA value
        # Non‑ASK: entry 0 = PA value, entry 1 = 0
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

    def set_idle_mode(self):
        """Switch to IDLE state (synthesizer off, crystal running)."""
        self._send_command(CC1101Registers.SIDLE)

    def set_receive_mode(self, frequency_mhz=None):
        """
        Enter RX mode. If a frequency is supplied, change frequency first
        while staying in IDLE, then enter RX.
        """
        if frequency_mhz is not None:
            self.set_idle_mode()
            self.set_frequency(frequency_mhz)
        self._send_command(CC1101Registers.SRX)

    def set_transmit_mode(self, frequency_mhz=None):
        """
        Enter TX mode. If a frequency is supplied, change frequency first
        while staying in IDLE, then enter TX.
        """
        if frequency_mhz is not None:
            self.set_idle_mode()
            self.set_frequency(frequency_mhz)
        self._send_command(CC1101Registers.STX)

    def power_down(self):
        """Enter power‑down mode (sleep)."""
        self.set_idle_mode()
        self._send_command(CC1101Registers.SPWD)

    # ------------------------------------------------------------------
    # Data transmission (for completeness, not used in sniffer)
    # ------------------------------------------------------------------

    def send_data(self, data, timeout_ms=1000):
        """
        Send a packet using GDO0 to detect completion.

        Waits for sync word transmission (GDO0 high) and then packet end
        (GDO0 low). Raises CC1101TimeoutError if either phase times out.
        """
        if len(data) > 61:
            raise CC1101ParameterError(f"Data length {len(data)} > 61")

        # Write length byte + payload to TX FIFO
        self._write_register(CC1101Registers.TXFIFO, len(data))
        self._write_burst(CC1101Registers.TXFIFO, list(data))

        self.set_idle_mode()
        self.set_transmit_mode()

        # GDO0 goes high when sync word transmission starts
        deadline = time.ticks_ms() + timeout_ms
        while self._gdo0.value() == 0:
            if time.ticks_diff(deadline, time.ticks_ms()) < 0:
                raise CC1101TimeoutError("Sync word transmission timeout")
            time.sleep_ms(1)

        # GDO0 goes low when packet transmission completes
        deadline = time.ticks_ms() + timeout_ms
        while self._gdo0.value() == 1:
            if time.ticks_diff(deadline, time.ticks_ms()) < 0:
                raise CC1101TimeoutError("Packet transmission timeout")
            time.sleep_ms(1)

        self._send_command(CC1101Registers.SFTX)   # flush TX FIFO
        self._state = 1

    def send_data_delay(self, data, delay_ms=10):
        """
        Send a packet using a fixed delay instead of polling GDO0.

        Useful if the GDO0 connection is not available or for simple testing.
        """
        if len(data) > 61:
            raise CC1101ParameterError(f"Data length {len(data)} > 61")

        self._write_register(CC1101Registers.TXFIFO, len(data))
        self._write_burst(CC1101Registers.TXFIFO, list(data))

        self.set_idle_mode()
        self.set_transmit_mode()
        time.sleep_ms(delay_ms)

        self._send_command(CC1101Registers.SFTX)
        self._state = 1

    def send_string(self, text, use_delay=False, **kwargs):
        """
        Convenience method: send a UTF‑8 string as a packet.

        If `use_delay` is True, `send_data_delay` is called with the given
        arguments; otherwise `send_data` is used.
        """
        if use_delay:
            self.send_data_delay(text.encode('utf-8'), **kwargs)
        else:
            self.send_data(text.encode('utf-8'), **kwargs)

    # ------------------------------------------------------------------
    # Data reception (used by sniffer)
    # ------------------------------------------------------------------

    def check_receive_ready(self):
        """
        Poll GDO0 to see if a packet has been received.

        Returns True if GDO0 is high (sync word detected or packet ready).
        """
        if self._state != 2:
            self.set_receive_mode()
        return self._gdo0.value() == 1

    def check_rx_fifo(self, delay_ms=0):
        """
        Check whether the RX FIFO contains any bytes.

        If `delay_ms` > 0, wait that many milliseconds before reading RXBYTES.
        """
        if self._state != 2:
            self.set_receive_mode()
        if delay_ms > 0:
            time.sleep_ms(delay_ms)

        rxbytes = self._read_register(CC1101Registers.RXBYTES)
        return (rxbytes & 0x7F) != 0

    def receive_data(self):
        """
        Read one packet from the RX FIFO.

        Assumes variable packet length mode and that status bytes (RSSI, LQI)
        are appended. Returns the payload as bytes, or an empty bytes object
        if the FIFO is empty or the packet length is invalid.
        """
        rxbytes = self._read_register(CC1101Registers.RXBYTES)
        if (rxbytes & 0x7F) == 0:
            self._send_command(CC1101Registers.SFRX)
            self.set_receive_mode()
            return b''

        # First byte in FIFO is the packet length (excluding status bytes)
        packet_len = self._read_register(CC1101Registers.RXFIFO)

        if not 0 < packet_len <= 61:
            self._send_command(CC1101Registers.SFRX)
            self.set_receive_mode()
            return b''

        payload = self._read_burst(CC1101Registers.RXFIFO, packet_len)

        # Discard the two appended status bytes (RSSI, LQI)
        self._read_burst(CC1101Registers.RXFIFO, 2)

        self._send_command(CC1101Registers.SFRX)
        self.set_receive_mode()
        return bytes(payload)

    def receive_string(self):
        """
        Receive a packet and attempt to decode it as UTF‑8.

        If decoding fails, returns the raw bytes representation.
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
        Read the current RSSI value and convert it to dBm.

        Formula: RSSI[dBm] = (RSSI_dec - 256) / 2 - 74  for signed values.
        """
        rssi = self._read_register(CC1101Registers.RSSI)
        if rssi >= 128:
            rssi -= 256
        return rssi / 2 - 74

    def get_lqi(self):
        """Read the Link Quality Indicator (lower is better)."""
        return self._read_register(CC1101Registers.LQI) & 0x7F

    def check_crc(self):
        """
        Check the CRC status of the last received packet.

        If CRC failed, the RX FIFO is flushed automatically.
        Returns True if the CRC was valid.
        """
        lqi = self._read_register(CC1101Registers.LQI)
        crc_ok = (lqi >> 7) & 1
        if not crc_ok:
            self._send_command(CC1101Registers.SFRX)
            self.set_receive_mode()
        return bool(crc_ok)

    def get_cc1101(self):
        """
        Quick health check: read the version register.

        Returns True if a valid (non‑zero) version is read.
        """
        try:
            return self._read_register(CC1101Registers.VERSION) > 0
        except:
            return False

    # ------------------------------------------------------------------
    # Debugging
    # ------------------------------------------------------------------

    def dump_registers(self, start=0x00, end=0x2E):
        """Print a formatted table of configuration registers for inspection."""
        print("\nCC1101 Register Dump:")
        print("=" * 40)
        for addr in range(start, end + 1):
            val = self._read_register(addr)
            print(f"  0x{addr:02X}: 0x{val:02X} ({val:3d})")
        print("=" * 40)

    def self_test(self):
        """
        Perform a basic self‑test: verify chip ID and read RSSI.

        Returns True if the chip responds with the expected part/version.
        """
        print("Running CC1101 self-test...")
        part = self._read_register(CC1101Registers.PARTNUM)
        ver = self._read_register(CC1101Registers.VERSION)
        print(f"  Chip ID: Part=0x{part:02X}, Version=0x{ver:02X}")
        chip_ok = (part == 0x00 and ver == 0x14)
        print(f"  RSSI: {self.get_rssi():.1f} dBm")
        print(f"  State: {self._state}")
        return chip_ok

    # ------------------------------------------------------------------
    # Properties – read‑only access to current settings
    # ------------------------------------------------------------------

    @property
    def mode(self):
        """Current operating state: 0=idle, 1=TX, 2=RX."""
        return self._state

    @property
    def frequency(self):
        """Current carrier frequency in MHz."""
        return self._frequency_mhz

    @property
    def modulation(self):
        """Current modulation format."""
        return self._modulation

    @property
    def channel(self):
        """Current channel number."""
        return self._channel

    @property
    def power(self):
        """Current output power in dBm."""
        return self._power_dbm