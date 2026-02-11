
# CC1101 + RP2040 RF Packet Sniffer

## Overview

This project is an RF packet sniffer for the CC1101 transceiver module, designed to run on the RP2040. It allows you to capture over-the-air RF packets and save them in PCAP format for analysis with tools like Wireshark.

**Key Features:**
- Interactive CLI for configuration and control
- Supports multiple frequencies and modulations (GFSK, ASK/OOK, MSK)
- Captures packets and writes to PCAP files with live statistics
- File management: auto-incremented capture filenames, easy deletion
- Designed for use with MicroPython and `mpremote` for file transfer

## Hardware Requirements

- Raspberry Pi Pico (RP2040) or compatible microcontroller
- CC1101 RF transceiver module
- SPI wiring between Pico and CC1101

## Software Requirements

- MicroPython firmware on the microcontroller
- `mpremote` for file transfer and device management

## File Structure

- `main.py`         – Main application entry point
- `cc1101.py`       – CC1101 radio driver
- `pcap_writer.py`  – PCAP file writer
- `config.py`       – Persistent configuration management
- `ui.py`           – Terminal user interface

## Usage

```sh
git clone https://github.com/wiktorpyk/cc1101-sniffer.git
cd cc1101-sniffer
mpremote connect auto reset
mpremote connect auto fs cp *.py :
mpremote a0
# Ctrl+D to soft reset
```