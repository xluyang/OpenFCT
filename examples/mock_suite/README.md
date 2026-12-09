# Hardware-free FCT mock suite

This example demonstrates common embedded manufacturing-test patterns without
requiring hardware, vendor data or private product information:

- power rails/current, RTC, thermal and fan
- SPI flash identification and SPI loopback
- CAN paired traffic and bus isolation
- digital I/O, LED and signal-edge detection
- UART/RS485 loopback and I2C EEPROM read/write
- Wi-Fi/Bluetooth scan facts judged by criteria
- accelerometer and gyroscope metrics
- audio play/record, Ethernet and USB enumeration

All device behavior comes from `SimulatedBench`, an in-memory `Channel`.
Every case ID, command, address, metric, register value and component
identifier is synthetic. The suite contains no vendor, product,
private network, serial port or credential data.

Run the full suite:

```bash
python -m examples.mock_suite.run
```

Run selected cases:

```bash
python -m examples.mock_suite.run --case MOCK-CAN-001
python -m examples.mock_suite.run --case wireless
```

Show the plan without executing:

```bash
python -m examples.mock_suite.run --plan
```

Run the grouped batch definition:

```bash
python -m examples.mock_suite.run --batch
```

The suite demonstrates both styles of verdict:

- direct `ctx.check()` for deterministic protocol/I/O behavior;
- device `MEASURE` facts plus host-side `criteria.cases` for telemetry,
  wireless, sensor and thermal thresholds.

To adapt this suite to real hardware, replace the simulated commands with a
real `Channel` implementation. The case structure and criteria configuration
can remain unchanged.
