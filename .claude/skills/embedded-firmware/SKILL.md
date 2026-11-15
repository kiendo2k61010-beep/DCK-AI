---
name: embedded-firmware
description: Microcontroller firmware and hardware bring-up — STM32, ESP32, RP2040, nRF, AVR/Arduino; GPIO, UART, I2C, SPI, ADC/DAC, timers/PWM, DMA, interrupts, FreeRTOS, low power, bootloaders/OTA, peripheral drivers from datasheets, debugging with SWD/JTAG, logic analyzer and oscilloscope, and TinyML / edge AI on MCUs. Use for "lập trình nhúng", "vi điều khiển", "firmware", "STM32", "ESP32", "Arduino", "bring-up board", "driver cảm biến", "FreeRTOS", "ngắt", "giao tiếp I2C/SPI/UART".
---

# Embedded firmware

## Board bring-up order

Do these in order and do not move on until each step works — most "firmware bugs" on a new board are hardware.

1. **Power**: current-limited supply, measure every rail, check for hot parts.
2. **Debug probe**: connect SWD/JTAG (ST-Link, J-Link, CMSIS-DAP / picoprobe, ESP USB-JTAG); read the chip ID. If it fails: check NRST, BOOT pins, VDDA/VREF connected, SWD pull-ups, probe target voltage.
3. **Clock**: start on the internal oscillator; then switch to the crystal/PLL and verify (MCO pin output on STM32, or timer-based blink timing).
4. **Blinky** → **UART log** (printf retargeting / RTT / ESP-IDF logging) — every later step relies on a working log.
5. **Peripherals one at a time**, each with a minimal test: GPIO → I2C/SPI device ID read → ADC against a known voltage → timers/PWM on a scope → DMA → wireless.
6. Then integrate, RTOS, low-power and production features (watchdog, bootloader, OTA, secure boot).

## Toolchains

| Family | Build / flash / debug |
|---|---|
| STM32 | STM32CubeIDE / CubeMX + `arm-none-eabi-gcc`, CMake; flash with `st-flash`, `STM32_Programmer_CLI` or OpenOCD; debug with GDB/OpenOCD |
| ESP32 | ESP-IDF (`idf.py build flash monitor`), Arduino-ESP32, PlatformIO |
| RP2040 / RP2350 | Pico SDK (CMake), `picotool`, OpenOCD with a debug probe |
| nRF52/53 | nRF Connect SDK (Zephyr, `west build/flash`) |
| AVR / Arduino | `avr-gcc` + `avrdude`, Arduino CLI |
| Cross-vendor | PlatformIO (`pio run -t upload`), Zephyr RTOS |

## Writing a peripheral driver from a datasheet

1. Read: electrical characteristics (voltage, timing), interface (I2C 7-bit address and R/W bit, SPI mode CPOL/CPHA, max clock), register map, power-up sequence and start-up delay.
2. First code: read the **WHO_AM_I / device ID** register — proves wiring, address and bus settings.
3. Wrap the bus in a small HAL layer (`bus_write_reg`, `bus_read_regs`) so the driver is testable on the host with a fake bus.
4. Every bus call returns an error code; handle NACKs, timeouts and bus-busy (I2C bus recovery: toggle SCL 9 times).
5. Convert raw values with the datasheet formula and units in the function name (`read_temperature_mdegC`).

```c
typedef int (*bus_xfer_fn)(uint8_t addr, const uint8_t *tx, size_t ntx, uint8_t *rx, size_t nrx);

int sensor_read_regs(bus_xfer_fn xfer, uint8_t addr7, uint8_t reg, uint8_t *buf, size_t n)
{
    return xfer(addr7, &reg, 1, buf, n);   /* write register pointer, repeated start, read n bytes */
}
```

## Interrupts and concurrency rules

- ISRs are short: capture data, clear the flag, signal the main loop/task (flag, ring buffer, `xQueueSendFromISR`, task notification). No blocking calls, no `printf`, no `malloc`, no long loops in an ISR.
- Variables shared between ISR and main code are `volatile`, and multi-byte read-modify-write sequences are protected (critical section, atomic, or single-writer design).
- For byte streams (UART RX etc.) use the lock-free single-producer/single-consumer buffer in `templates/ring_buffer.h` (host test: `templates/ring_buffer_test.c`).
- Clear the interrupt flag at the right moment (some peripherals need a read of the data register); a flag that is never cleared hangs the CPU in the ISR.
- Set interrupt priorities deliberately; with FreeRTOS on Cortex-M only call `...FromISR` APIs from ISRs at or below `configMAX_SYSCALL_INTERRUPT_PRIORITY`.
- Use DMA for continuous transfers (ADC streams, UART at high baud, SPI displays); mind cache coherency on Cortex-M7 (clean/invalidate D-cache or use non-cacheable buffers).

## RTOS patterns (FreeRTOS / Zephyr)

- One task per independent activity; communicate with queues / message buffers, not shared globals.
- Size stacks from measurements (`uxTaskGetStackHighWaterMark`), enable stack-overflow checking and `configASSERT` during development.
- Avoid priority inversion (mutexes with priority inheritance, not binary semaphores, for shared resources).
- Never busy-wait; use `vTaskDelayUntil` for periodic work.

## Reliability and production

- Watchdog enabled in release builds, kicked from the main supervision loop only when all tasks report healthy.
- Brown-out reset configured; record the reset cause at boot and log it.
- Bootloader with A/B or fallback image for OTA; verify image signature/CRC before switching.
- Secure boot / flash read-out protection for products; never ship debug ports unlocked unless intended.
- Keep configuration and calibration in a versioned structure with CRC in flash/EEPROM.
- Low power: measure with a power analyser; turn off unused peripherals and clocks, configure unused pins as analog / pulled, use stop/sleep modes with wake-up sources.

## Debugging guide

| Symptom | Check |
|---|---|
| HardFault (Cortex-M) | Read CFSR/HFSR/BFAR/MMFAR and the stacked PC; common causes: null/unaligned pointer, stack overflow, executing from invalid address, divide by zero trap |
| I2C NACK on address | Wrong 7-bit vs 8-bit address, missing pull-ups, device not powered / in reset, SDA/SCL swapped |
| SPI reads 0xFF or 0x00 | Wrong mode (CPOL/CPHA), CS not toggling, MISO not connected, clock too fast |
| UART garbage | Baud mismatch from wrong clock configuration, TX/RX swapped, wrong voltage level, no common ground |
| ADC readings noisy / wrong | Reference voltage, sampling time too short for the source impedance, missing filter cap, digital noise on AGND |
| Works with debugger, fails standalone | Uninitialized variables, timing (debugger halts), missing pull-up on BOOT pin, power-up sequencing |
| Random resets | Brown-out (check rail with scope during radio TX/motor start), watchdog, stack overflow |

Instruments: logic analyzer with protocol decoders (sigrok/PulseView, Saleae) for buses; oscilloscope for analog/power/timing; SWO/RTT for high-speed logging without UART.

## Edge AI on MCUs (TinyML)

- Train and quantize the model (int8) as described in the `ml-model-training` skill; convert to TensorFlow Lite for Microcontrollers, ESP-DL, STM32Cube.AI or Edge Impulse.
- Budget: model size in flash, tensor arena in RAM, inference time per frame, energy per inference — measure on the target, not on the PC.
- Use the same preprocessing (scaling, windowing, FFT/MFCC parameters) on the device as during training; verify with a test vector whose expected output was computed on the PC.

Related skills: `pcb-design` (hardware), `ml-model-training` (models for edge AI), `verilog-rtl` (FPGA/soft-core).
For ESP32-specific pin validation and Waveshare board references, the "ESP32-AI-Agent-Skill" plugin from the plugin directory complements this skill.
