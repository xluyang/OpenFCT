"""Deterministic in-memory device used by the mock FCT examples."""

from __future__ import annotations

import json

from openfct import Channel


def _measure(case_id: str, **metrics: object) -> str:
    record = {"schema": 1, "case": case_id, "metrics": metrics}
    return "MEASURE " + json.dumps(record, separators=(",", ":")) + "\n"


class SimulatedBench(Channel):
    """One synthetic device exposing common buses, I/O and telemetry."""

    PEERS = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}

    def __init__(self) -> None:
        self._open = False
        self._out = ""
        self._gpio: dict[int, int] = {}
        self._led: dict[int, int] = {}
        self._eeprom: dict[str, str] = {}
        self._can_rx: dict[int, tuple[str, str]] = {}
        self._signal_levels = (0, 1, 0, 1, 0, 1)
        self._signal_index = 0
        self._rtc = 1000

    def open(self) -> None:
        self._open = True
        self._reset()

    def send(self, data: str) -> None:
        if not self._open:
            raise RuntimeError("simulated bench is not open")
        for line in data.splitlines() or [data]:
            self._out += self._handle(line.strip())

    def recv(self, timeout: float = 1.0) -> str:
        del timeout
        data, self._out = self._out, ""
        return data

    def close(self) -> None:
        self._open = False
        self._out = ""

    def _reset(self) -> None:
        self._gpio = {index: 0 for index in range(8)}
        self._led = {index: 0 for index in range(4)}
        self._eeprom = {"0x00": "00", "0x01": "11"}
        self._can_rx = {}
        self._signal_index = 0
        self._rtc = 1000

    def _handle(self, line: str) -> str:
        if line == "SYS RESET":
            self._reset()
            return "OK RESET\n"
        if line == "POWER READ":
            return _measure(
                "MOCK-PWR-001",
                vcore=1.20,
                vdd=3.30,
                current_ma=185,
                temperature_c=42,
            )
        if line == "SPI FLASH ID":
            return "OK FLASH jedec=000001 size_mb=2\n"
        if line.startswith("SPI LOOP "):
            payload = line.removeprefix("SPI LOOP ")
            return f"OK LOOP={payload}\n"
        if line == "CAN CLEAR":
            self._can_rx.clear()
            return "OK CLEAR\n"
        if line.startswith("CAN TX "):
            _, _, bus_text, can_id, payload = line.split(maxsplit=4)
            bus = int(bus_text)
            peer = self.PEERS[bus]
            self._can_rx[peer] = (can_id, payload)
            return f"OK TX bus={bus} peer={peer}\n"
        if line.startswith("CAN RX "):
            bus = int(line.rsplit(" ", 1)[1])
            frame = self._can_rx.get(bus)
            if frame is None:
                return "EMPTY\n"
            can_id, payload = frame
            return f"OK RX id={can_id} data={payload}\n"
        if line.startswith("DIO WRITE "):
            _, _, pin_text, level_text = line.split()
            self._gpio[int(pin_text)] = int(level_text)
            return "OK DIO WRITE\n"
        if line.startswith("DIO READ "):
            pin = int(line.rsplit(" ", 1)[1])
            return f"OK DIO level={self._gpio.get(pin, 0)}\n"
        if line.startswith("LED WRITE "):
            _, _, led_text, level_text = line.split()
            self._led[int(led_text)] = int(level_text)
            return "OK LED WRITE\n"
        if line.startswith("LED READ "):
            led = int(line.rsplit(" ", 1)[1])
            return f"OK LED level={self._led.get(led, 0)}\n"
        if line.startswith("UART LOOP "):
            text = line.removeprefix("UART LOOP ")
            return f"OK UART echo={text}\n"
        if line.startswith("I2C WRITE "):
            _, _, register, value = line.split()
            self._eeprom[register] = value
            return "OK I2C WRITE\n"
        if line.startswith("I2C READ "):
            register = line.rsplit(" ", 1)[1]
            return f"OK I2C value={self._eeprom.get(register, '00')}\n"
        if line == "WIFI SCAN":
            return _measure("MOCK-WIFI-001", ap_count=4, rssi_dbm=-58)
        if line == "BLE SCAN":
            return _measure(
                "MOCK-BLE-001",
                hci_up=True,
                connected=1,
                found=3,
                rssi_dbm=-60,
            )
        if line == "IMU ACCEL":
            return _measure(
                "MOCK-IMU-001",
                sample_count=16,
                max_abs_accel_g=1.01,
                gravity_error_g=0.02,
            )
        if line == "IMU GYRO":
            return _measure(
                "MOCK-IMU-002",
                sample_count=16,
                max_abs_gyro_dps=0.15,
                bias_error_dps=0.03,
            )
        if line == "SIGNAL READ":
            level = self._signal_levels[self._signal_index % len(self._signal_levels)]
            self._signal_index += 1
            return f"OK SIGNAL level={level}\n"
        if line == "AUDIO PLAY":
            return "OK PLAY duration_s=1.0\n"
        if line == "AUDIO RECORD":
            return "OK RECORD frames=48000 nonzero_ratio=0.62 file=audio.wav\n"
        if line == "ETH LINK":
            return "OK LINK up=1 speed_mbps=1000\n"
        if line == "ETH PING":
            return "OK PING tx=4 rx=4 loss=0\n"
        if line == "USB SCAN":
            return (
                "OK USB port=1 speed=2.0 port=2 speed=3.0 "
                "port=3 speed=2.0 port=4 speed=3.0\n"
            )
        if line == "THERMAL READ":
            return _measure(
                "MOCK-THERMAL-001",
                temperature_c=43.5,
                fan_rpm=2200,
            )
        if line == "RTC READ":
            self._rtc += 1
            return f"OK RTC value={self._rtc}\n"
        return f"ERROR unknown command: {line}\n"


__all__ = ["SimulatedBench"]
