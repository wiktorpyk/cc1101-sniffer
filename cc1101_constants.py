"""
CC1101 register addresses, SPI commands, modulation types, and configuration data.

All constants are organized into classes for logical grouping and maintainability.
"""

from micropython import const

class CC1101Registers:
    """Configuration, command, status, and FIFO register addresses."""

    # Command strobes – writing these addresses triggers chip actions
    SRES      = const(0x30)  # Reset chip
    SFSTXON   = const(0x31)  # Enable frequency synthesizer
    SXOFF     = const(0x32)  # Turn off crystal oscillator
    SCAL      = const(0x33)  # Calibrate frequency synthesizer
    SRX       = const(0x34)  # Enter receive mode
    STX       = const(0x35)  # Enter transmit mode
    SIDLE     = const(0x36)  # Enter idle state
    SWOR      = const(0x38)  # Enter WOR (Wake on Radio) mode
    SPWD      = const(0x39)  # Enter power‑down mode
    SFRX      = const(0x3A)  # Flush RX FIFO
    SFTX      = const(0x3B)  # Flush TX FIFO
    SWORRST   = const(0x3C)  # Reset WOR timer
    SNOP      = const(0x3D)  # No operation

    # Configuration registers (0x00..0x2E)
    IOCFG2    = const(0x00)  # GDO2 output pin configuration
    IOCFG1    = const(0x01)  # GDO1 output pin configuration
    IOCFG0    = const(0x02)  # GDO0 output pin configuration
    FIFOTHR   = const(0x03)  # RX/TX FIFO threshold
    SYNC1     = const(0x04)  # Sync word, high byte
    SYNC0     = const(0x05)  # Sync word, low byte
    PKTLEN    = const(0x06)  # Packet length (fixed mode)
    PKTCTRL1  = const(0x07)  # Packet control 1
    PKTCTRL0  = const(0x08)  # Packet control 0
    ADDR      = const(0x09)  # Device address
    CHANNR    = const(0x0A)  # Channel number
    FSCTRL1   = const(0x0B)  # Frequency synthesizer control 1
    FSCTRL0   = const(0x0C)  # Frequency synthesizer control 0
    FREQ2     = const(0x0D)  # Frequency word, high byte
    FREQ1     = const(0x0E)  # Frequency word, middle byte
    FREQ0     = const(0x0F)  # Frequency word, low byte
    MDMCFG4   = const(0x10)  # Modem configuration 4
    MDMCFG3   = const(0x11)  # Modem configuration 3
    MDMCFG2   = const(0x12)  # Modem configuration 2
    MDMCFG1   = const(0x13)  # Modem configuration 1
    MDMCFG0   = const(0x14)  # Modem configuration 0
    DEVIATN   = const(0x15)  # Frequency deviation
    MCSM2     = const(0x16)  # Main radio control state machine 2
    MCSM1     = const(0x17)  # Main radio control state machine 1
    MCSM0     = const(0x18)  # Main radio control state machine 0
    FOCCFG    = const(0x19)  # Frequency offset compensation config
    BSCFG     = const(0x1A)  # Bit synchronisation configuration
    AGCCTRL2  = const(0x1B)  # AGC control 2
    AGCCTRL1  = const(0x1C)  # AGC control 1
    AGCCTRL0  = const(0x1D)  # AGC control 0
    WOREVT1   = const(0x1E)  # WOR event, high byte
    WOREVT0   = const(0x1F)  # WOR event, low byte
    WORCTRL   = const(0x20)  # WOR control
    FREND1    = const(0x21)  # Front end RX configuration
    FREND0    = const(0x22)  # Front end TX configuration
    FSCAL3    = const(0x23)  # Frequency synthesizer calibration 3
    FSCAL2    = const(0x24)  # Frequency synthesizer calibration 2
    FSCAL1    = const(0x25)  # Frequency synthesizer calibration 1
    FSCAL0    = const(0x26)  # Frequency synthesizer calibration 0
    RCCTRL1   = const(0x27)  # RC oscillator configuration 1
    RCCTRL0   = const(0x28)  # RC oscillator configuration 0
    FSTEST    = const(0x29)  # Frequency synthesizer test
    PTEST     = const(0x2A)  # Production test
    AGCTEST   = const(0x2B)  # AGC test
    TEST2     = const(0x2C)  # Various test settings
    TEST1     = const(0x2D)  # Various test settings
    TEST0     = const(0x2E)  # Various test settings

    # Status registers (read‑only, accessed with burst or single read)
    PARTNUM   = const(0x30)  # Part number (0x00 for CC1101)
    VERSION   = const(0x31)  # Version number (0x14 for CC1101)
    FREQEST   = const(0x32)  # Frequency offset estimate
    LQI       = const(0x33)  # Link quality indicator + CRC OK
    RSSI      = const(0x34)  # Received signal strength indicator
    MARCSTATE = const(0x35)  # Main radio control state machine state
    WORTIME1  = const(0x36)  # WOR timer, high byte
    WORTIME0  = const(0x37)  # WOR timer, low byte
    PKTSTATUS = const(0x38)  # Current GDOx status and packet status
    VCO_VC_DAC= const(0x39)  # Current VCO calibration setting
    TXBYTES   = const(0x3A)  # Number of bytes in TX FIFO
    RXBYTES   = const(0x3B)  # Number of bytes in RX FIFO

    # FIFO and power amplifier table (burst access only)
    PATABLE   = const(0x3E)  # Power amplifier output power table (8 bytes)
    TXFIFO    = const(0x3F)  # Transmit FIFO
    RXFIFO    = const(0x3F)  # Receive FIFO (same address as TXFIFO)


class CC1101SPI:
    """SPI access mode bits for register addressing."""

    WRITE_BURST = const(0x40)  # Write multiple registers starting at address
    READ_SINGLE = const(0x80)  # Read one register
    READ_BURST  = const(0xC0)  # Read multiple registers starting at address


class CC1101Modulation:
    """Modulation format identifiers used in MDMCFG2.MODFM."""

    FSK_2 = const(0)
    GFSK  = const(1)
    ASK   = const(2)
    FSK_4 = const(3)
    MSK   = const(4)


class CC1101Sync:
    """Sync word qualifier modes (SYNC_MODE in MDMCFG2[2:0])."""

    NONE                    = const(0)  # No preamble/sync
    SYNC_15_16              = const(1)  # 15/16 sync word bits
    SYNC_16_16              = const(2)  # 16/16 sync word bits
    SYNC_30_32              = const(3)  # 30/32 sync word bits
    CARRIER                 = const(4)  # Carrier sense above threshold
    SYNC_15_16_CARRIER      = const(5)  # 15/16 + carrier sense
    SYNC_16_16_CARRIER      = const(6)  # 16/16 + carrier sense
    SYNC_30_32_CARRIER      = const(7)  # 30/32 + carrier sense


class CC1101Masks:
    """Bit masks for commonly manipulated register fields."""

    # MDMCFG2
    DCOFF   = const(0x80)  # Digital DC blocking filter off
    MODFM   = const(0x70)  # Modulation format [6:4]
    MANCH   = const(0x08)  # Manchester encoding enable
    SYNCM   = const(0x07)  # Sync word qualifier mode [2:0]

    # PKTCTRL1
    PQT            = const(0xE0)  # Preamble quality threshold [7:5]
    CRC_AUTOFLUSH  = const(0x08)  # Flush RX FIFO on CRC error
    APPEND_STATUS  = const(0x04)  # Append RSSI and LQI to payload
    ADR_CHK        = const(0x03)  # Address check configuration [1:0]

    # PKTCTRL0
    WHITE_DATA    = const(0x40)  # Data whitening enable
    PKT_FORMAT    = const(0x30)  # Packet format [5:4]
    CRC_EN        = const(0x04)  # CRC enable
    LENGTH_CONFIG = const(0x03)  # Length configuration [1:0]

    # MDMCFG1
    FEC_EN       = const(0x80)  # Forward error correction enable
    PREAMBLE_LEN = const(0x70)  # Preamble length [6:4]
    CHSP_E       = const(0x0F)  # Channel spacing exponent [3:0]

    # MDMCFG4
    RX_BW   = const(0xF0)  # Rx channel filter bandwidth [7:4]
    DRATE_E = const(0x0F)  # Data rate exponent [3:0]


class CC1101ModulationConfigs:
    """Modulation‑dependent register settings."""

    # Each entry maps a modulation to the required MODFM bits (MDMCFG2)
    # and the FREND0 register value.
    CONFIGS = {
        CC1101Modulation.FSK_2: {"modfm": 0x00, "frend0": 0x10},
        CC1101Modulation.GFSK:  {"modfm": 0x10, "frend0": 0x10},
        CC1101Modulation.ASK:   {"modfm": 0x30, "frend0": 0x11},  # PA ramping disabled
        CC1101Modulation.FSK_4: {"modfm": 0x40, "frend0": 0x10},
        CC1101Modulation.MSK:   {"modfm": 0x70, "frend0": 0x10},
    }


class CC1101BandConfigs:
    """Frequency‑band dependent calibration and power table data."""

    # Pre‑computed values for the four frequency bands (300‑348, 378‑464,
    # 779‑899.99, 900‑928 MHz).
    CONFIGS = [
        {
            "min": 300,
            "max": 348,
            "cal_range": (24, 28),          # FSCTRL0 min/max
            "pa_table": [0x12, 0x0D, 0x1C, 0x34, 0x51, 0x85, 0xCB, 0xC2],
            "test0_low": 0x0B,              # Below 322.88 MHz
            "test0_high": 0x09,             # Above 322.88 MHz
            "band_index": 1,
        },
        {
            "min": 378,
            "max": 464,
            "cal_range": (31, 38),
            "pa_table": [0x12, 0x0E, 0x1D, 0x34, 0x60, 0x84, 0xC8, 0xC0],
            "test0_low": 0x0B,              # Below 430.5 MHz
            "test0_high": 0x09,             # Above 430.5 MHz
            "band_index": 2,
        },
        {
            "min": 779,
            "max": 899.99,
            "cal_range": (65, 76),
            "pa_table": [0x03, 0x17, 0x1D, 0x26, 0x37, 0x50, 0x86, 0xCD],
            "test0_low": 0x0B,              # Below 861 MHz
            "test0_high": 0x09,             # Above 861 MHz
            "band_index": 3,
        },
        {
            "min": 900,
            "max": 928,
            "cal_range": (77, 79),
            "pa_table": [0x03, 0x0E, 0x1E, 0x27, 0x38, 0x8E, 0x84, 0xCC],
            "test0_low": 0x09,              # Entire band uses test0_high
            "test0_high": 0x09,
            "band_index": 4,
        },
    ]


class CC1101PowerLevels:
    """Mapping from desired output power (dBm) to PATABLE index."""

    # The PA table contains several levels; the following thresholds select
    # the appropriate index (0‑7). Values above 12 dBm are clamped to index 7.
    LEVELS = [
        (-30, 0),
        (-20, 1),
        (-15, 2),
        (-10, 3),
        (0,   4),
        (5,   5),
        (7,   6),
        (10,  7),
        (12,  7),
        (float('inf'), 7)
    ]