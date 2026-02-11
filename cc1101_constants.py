"""
CC1101 Register and Configuration Constants
Organized in logical classes for better organization and maintainability.
"""

from micropython import const

class CC1101Registers:
    """CC1101 Register Addresses"""
    
    # Command strobes
    SRES = const(0x30)
    SFSTXON = const(0x31)
    SXOFF = const(0x32)
    SCAL = const(0x33)
    SRX = const(0x34)
    STX = const(0x35)
    SIDLE = const(0x36)
    SWOR = const(0x38)
    SPWD = const(0x39)
    SFRX = const(0x3A)
    SFTX = const(0x3B)
    SWORRST = const(0x3C)
    SNOP = const(0x3D)

    # Configuration registers
    IOCFG2 = const(0x00)
    IOCFG1 = const(0x01)
    IOCFG0 = const(0x02)
    FIFOTHR = const(0x03)
    SYNC1 = const(0x04)
    SYNC0 = const(0x05)
    PKTLEN = const(0x06)
    PKTCTRL1 = const(0x07)
    PKTCTRL0 = const(0x08)
    ADDR = const(0x09)
    CHANNR = const(0x0A)
    FSCTRL1 = const(0x0B)
    FSCTRL0 = const(0x0C)
    FREQ2 = const(0x0D)
    FREQ1 = const(0x0E)
    FREQ0 = const(0x0F)
    MDMCFG4 = const(0x10)
    MDMCFG3 = const(0x11)
    MDMCFG2 = const(0x12)
    MDMCFG1 = const(0x13)
    MDMCFG0 = const(0x14)
    DEVIATN = const(0x15)
    MCSM2 = const(0x16)
    MCSM1 = const(0x17)
    MCSM0 = const(0x18)
    FOCCFG = const(0x19)
    BSCFG = const(0x1A)
    AGCCTRL2 = const(0x1B)
    AGCCTRL1 = const(0x1C)
    AGCCTRL0 = const(0x1D)
    WOREVT1 = const(0x1E)
    WOREVT0 = const(0x1F)
    WORCTRL = const(0x20)
    FREND1 = const(0x21)
    FREND0 = const(0x22)
    FSCAL3 = const(0x23)
    FSCAL2 = const(0x24)
    FSCAL1 = const(0x25)
    FSCAL0 = const(0x26)
    RCCTRL1 = const(0x27)
    RCCTRL0 = const(0x28)
    FSTEST = const(0x29)
    PTEST = const(0x2A)
    AGCTEST = const(0x2B)
    TEST2 = const(0x2C)
    TEST1 = const(0x2D)
    TEST0 = const(0x2E)

    # Status registers
    PARTNUM = const(0x30)
    VERSION = const(0x31)
    FREQEST = const(0x32)
    LQI = const(0x33)
    RSSI = const(0x34)
    MARCSTATE = const(0x35)
    WORTIME1 = const(0x36)
    WORTIME0 = const(0x37)
    PKTSTATUS = const(0x38)
    VCO_VC_DAC = const(0x39)
    TXBYTES = const(0x3A)
    RXBYTES = const(0x3B)

    # FIFO and PATABLE
    PATABLE = const(0x3E)
    TXFIFO = const(0x3F)
    RXFIFO = const(0x3F)


class CC1101SPI:
    """SPI Access Mode Constants"""
    
    WRITE_BURST = const(0x40)
    READ_SINGLE = const(0x80)
    READ_BURST = const(0xC0)


class CC1101Modulation:
    """Modulation Type Constants"""
    
    FSK_2 = const(0)
    GFSK = const(1)
    ASK = const(2)
    FSK_4 = const(3)
    MSK = const(4)


class CC1101Sync:
    """Sync Mode Constants"""
    
    NONE = const(0)
    SYNC_15_16 = const(1)
    SYNC_16_16 = const(2)
    SYNC_30_32 = const(3)
    CARRIER = const(4)
    SYNC_15_16_CARRIER = const(5)
    SYNC_16_16_CARRIER = const(6)
    SYNC_30_32_CARRIER = const(7)


class CC1101Masks:
    """Bit Mask Constants for Register Configuration"""
    
    # MDMCFG2
    DCOFF = const(0x80)
    MODFM = const(0x70)  # bits 6-4
    MANCH = const(0x08)
    SYNCM = const(0x07)

    # PKTCTRL1
    PQT = const(0xE0)      # bits 7-5
    CRC_AUTOFLUSH = const(0x08)
    APPEND_STATUS = const(0x04)
    ADR_CHK = const(0x03)

    # PKTCTRL0
    WHITE_DATA = const(0x40)
    PKT_FORMAT = const(0x30)
    CRC_EN = const(0x04)
    LENGTH_CONFIG = const(0x03)

    # MDMCFG1
    FEC_EN = const(0x80)
    PREAMBLE_LEN = const(0x70)  # bits 6-4
    CHSP_E = const(0x0F)

    # MDMCFG4
    RX_BW = const(0xF0)   # bits 7-4
    DRATE_E = const(0x0F)  # bits 3-0


class CC1101ModulationConfigs:
    """Modulation Configuration Mapping"""
    
    # Modulation -> MODFM bits, FREND0 value
    CONFIGS = {
        CC1101Modulation.FSK_2: {"modfm": 0x00, "frend0": 0x10},
        CC1101Modulation.GFSK:  {"modfm": 0x10, "frend0": 0x10},
        CC1101Modulation.ASK:   {"modfm": 0x30, "frend0": 0x11},
        CC1101Modulation.FSK_4: {"modfm": 0x40, "frend0": 0x10},
        CC1101Modulation.MSK:   {"modfm": 0x70, "frend0": 0x10},
    }


class CC1101BandConfigs:
    """Frequency Band Configuration Data"""
    
    # Frequency band configuration (min MHz, max MHz) -> cal range, PA table, TEST0 values, band index
    CONFIGS = [
        {
            "min": 300,
            "max": 348,
            "cal_range": (24, 28),
            "pa_table": [0x12, 0x0D, 0x1C, 0x34, 0x51, 0x85, 0xCB, 0xC2],
            "test0_low": 0x0B,
            "test0_high": 0x09,
            "band_index": 1,
        },
        {
            "min": 378,
            "max": 464,
            "cal_range": (31, 38),
            "pa_table": [0x12, 0x0E, 0x1D, 0x34, 0x60, 0x84, 0xC8, 0xC0],
            "test0_low": 0x0B,
            "test0_high": 0x09,
            "band_index": 2,
        },
        {
            "min": 779,
            "max": 899.99,
            "cal_range": (65, 76),
            "pa_table": [0x03, 0x17, 0x1D, 0x26, 0x37, 0x50, 0x86, 0xCD, 0xC5, 0xC0],
            "test0_low": 0x0B,
            "test0_high": 0x09,
            "band_index": 3,
        },
        {
            "min": 900,
            "max": 928,
            "cal_range": (77, 79),
            "pa_table": [0x03, 0x0E, 0x1E, 0x27, 0x38, 0x8E, 0x84, 0xCC, 0xC3, 0xC0],
            "test0_low": 0x09,
            "test0_high": 0x09,
            "band_index": 4,
        },
    ]


class CC1101PowerLevels:
    """Power Level Configuration"""
    
    # Power levels and corresponding index in PA table
    LEVELS = [
        (-30, 0),   # <= -30 dBm
        (-20, 1),   # -30 < dBm <= -20
        (-15, 2),   # -20 < dBm <= -15
        (-10, 3),   # -15 < dBm <= -10
        (0,   4),   # -10 < dBm <= 0
        (5,   5),   # 0 < dBm <= 5
        (7,   6),   # 5 < dBm <= 7
        (10,  7),   # 7 < dBm <= 10
        (12,  8),   # 10 < dBm <= 12
        (float('inf'), 9)  # > 12 dBm
    ]