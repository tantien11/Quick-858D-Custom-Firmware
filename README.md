# Quick 858D Custom Firmware (APM32F103CBT6) — V1.0

![Version](https://img.shields.io/badge/version-V1.0-blue)
![MCU](https://img.shields.io/badge/MCU-APM32F103CBT6-orange)
![Python](https://img.shields.io/badge/tuner-Python%203.7%2B-green)

Enhanced firmware for **Quick 858D** hot air rework stations based on the **APM32F103CBT6** (ARM Cortex-M3, 72 MHz, 128 KB Flash), paired with a zero-dependency Python parameter tuner (`858d_tuner.py`).

> [!CAUTION]
> **Read Before Flashing or Powering On**
> - **Chip & PCB Matching:** This firmware is built specifically for **APM32F103CBT6** (128 KB Flash) Quick 858D boards matching the exact pinout listed below. Flashing it onto a different MCU or PCB revision can permanently damage the board or cause uncontrolled heating.
> - **Firmware Corruption:** Always back up your existing firmware before flashing, enable **Verify after programming** in your SWD tool, and only modify parameters via `858d_tuner.py` (never edit bytes outside the `0x00002700` table). A corrupted flash can cause unpredictable heater/fan behavior.
> - **High Voltage (AC Mains):** The Quick 858D PCB carries lethal AC mains voltage on the heater/TRIAC/MOC3041 stage. **Always unplug AC power** before connecting an SWD programmer or touching the board.
> - **High Temperature & Fire Hazard:** The hot-air nozzle operates up to **450 °C**. Bench-test with the heating element disconnected (or through a series dim-bulb tester) after flashing, and never leave the station unattended while powered.
> - **Required Power Cycles After Flashing:** After programming the MCU, the station will stay locked—for the first 4 power-ons. **You must turn the power OFF and ON several times (until the 5th power cycle)** before normal operation begins.


## Features

- **0.1 °C PID Temperature Control**: 200 ms burst-fire time-proportional PID on `PA6` (MOC3041 zero-crossing TRIAC) with derivative braking (`-Kd · dT/dt`) and anti-windup.
- **Cradle Startup Interlock (`H-E`)**: Prevents heating or startup if powered on with the handle out of the cradle; displays **`H-E`** with both heater and fan off until the handle is placed in the cradle.
- **Power-On Fan Self-Test (`[==]`)**: Runs a 3-second circling perimeter fan check with heating locked off before enabling normal operation.
- **Latched Open & Short Fan Protection (`F-E`)**: Monitors the `PA2` 2 Ω fan current-sense resistor during both startup and operation; trips in 50 ms on overcurrent/short (`> ~1.0 A`) or 1.0 s on open-circuit, cutting both `PA5` (fan) and `PA6` (heater) and latching **`F-E`** until power-cycled.
- **Extended Idle Cooldown & Hysteresis**: Keeps the fan blowing until `≤ 100 °C`, extends airflow for **15 s**, and only restarts the fan in idle if residual heat exceeds **120 °C**.
- **Smooth Idle Breathing & 10-Minute Screensaver**: Gently breathes the current temperature at idle (~120 Hz software PWM), switching after 10 idle minutes to a 24-segment (including dots) screensaver.
- **10-Page Debounced Wear-Leveling Flash Save**: Waits **500 ms** after the last UP/DOWN button press before writing once (skipping unchanged values) across **10 Flash pages** (`0x0800C800`–`0x0800EFFF`, 2,560 slots/erase → 25.6 million saves).
- **Hex-Editable Parameter Table**: All PID gains, timers, and protection thresholds live at flash offset `0x00002700` and can be customized with `858d_tuner.py`.

---

## Hardware Pinout

| MCU Pin | Function |
| :--- | :--- |
| `PD0` / `PD1` | 8 MHz HSE Crystal (PLL × 9 → 72 MHz) |
| `PA0` | 10 kΩ NTC ambient sensor (`ADC1_IN0`, 10 kΩ pull-up to 3.3 V) |
| `PA1` | Thermocouple op-amp `OP07C` pin 6 (`ADC1_IN1`) |
| `PA2` | Fan current sense across 2 Ω resistor to GND (`ADC1_IN2`) |
| `PA3` | 25 kHz 50% charge pump (`TIM2_CH4`) → cap → `WV4` → `OP07C` pin 4 |
| `PA5` | Fan driver (`1AM` → `TIP122`, active LOW = fan ON) |
| `PA6` | Heater TRIAC driver (`4.7 kΩ` → `Y1` → `MOC3041` pin 2, active HIGH = heater ON) |
| `PA8`–`PA10` | 7-segment common-anode digits (active LOW) |
| `PB0`–`PB7` | 7-segment segments `a`–`g` + decimal point (active LOW) |
| `PB8`–`PB9` | UP / DOWN setpoint buttons (active LOW, internal pull-up) |
| `PC15` | Handle cradle reed switch (LOW = in cradle, HIGH = lifted) |

---

## Using `858d_tuner.py`

Requires **Python 3.7+** (standard library only—no external packages).

### View Current Parameters

```bash
python3 858d_tuner.py 858d_apm32f103cbt6_v1.0.bin --show
```

### Interactive Menu

```bash
python3 858d_tuner.py 858d_apm32f103cbt6_v1.0.bin
```

- Enter a number (`1`–`13`) to edit that parameter.
- Enter `r` to reset all parameters to V1.0 defaults.
- Enter `s` to save both `.bin` and `.hex` images.
- Enter `q` to quit without saving.

### Command-Line Mode

```bash
python3 858d_tuner.py 858d_apm32f103cbt6_v1.0.bin \
  --kp 11 --ki 5 --kd 45 \
  --boot-fan-sec 3.0 \
  --ext-fan-sec 15.0 \
  --fan-oc-amps 1.1 \
  -o 858d_custom.bin --hex
```

---

## Parameter Reference (`0x00002700`)

All values are little-endian `uint16_t` integers stored at file offset `0x2700` (flash `0x08002700`):

| # | Offset | Name | CLI Flag | V1.0 Default | Safe Range | Description |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `0x2700` | `kp` | `--kp` | `13` | `1–100` | PID proportional gain (`(err_x10 * Kp) >> 7`) |
| 2 | `0x2702` | `ki` | `--ki` | `4` | `0–100` | PID integral gain (`(integral * Ki) >> 11`) |
| 3 | `0x2704` | `kd` | `--kd` | `32` | `0–200` | PID derivative braking (`(dT_x10 * Kd) >> 7`) |
| 4 | `0x2706` | `full_pwr_err_x10` | `--full-pwr-err` | `300` (`30.0 °C`) | `50–1000` | Full 100% power band below setpoint (0.1 °C) |
| 5 | `0x2708` | `boot_fan_ticks` | `--boot-fan-sec` | `300` (`3.0 s`) | `100–6000` | Power-on `[==]` fan check duration (10 ms ticks) |
| 6 | `0x270A` | `ext_fan_ticks` | `--ext-fan-sec` | `1500` (`15.0 s`) | `0–12000` | Idle fan extension after cooling to `≤ 100 °C` (10 ms ticks) |
| 7 | `0x270C` | `disp_upd_ticks` | `--disp-upd-ms` | `35` (`350 ms`) | `5–200` | 7-segment temperature update interval (10 ms ticks) |
| 8 | `0x270E` | `blink_on_ticks` | *(reserved)* | `70` (`700 ms`) | `10–500` | Reserved legacy blink timing |
| 9 | `0x2710` | `breath_per_ticks` | `--breath-sec` | `240` (`2.4 s`) | `40–400` | Idle breathing fade cycle period (10 ms ticks) |
| 10 | `0x2712` | `fan_oc_adc` | `--fan-oc-amps` | `2500` (`~1.01 A`) | `500–4090` | Fan short/overcurrent trip (`ADC ≈ I_fan × 2482` @ 2 Ω) |
| 11 | `0x2714` | `fan_open_adc` | `--fan-open-adc` | `5` (`~2 mA`) | `0–200` | Fan open-circuit trip (`PA2 <= threshold`) |
| 12 | `0x2716` | `screensaver_ticks` | `--screensaver-min` | `60000` (`10 min`) | `500–65535` | Idle time before 24-segment screensaver (10 ms ticks) |
| 13 | `0x2718` | `fan_restart_temp` | `--fan-restart-temp` | `120` (`120 °C`) | `101–200` | Idle fan restart threshold after stopping (°C) |

---

## PID Tuning Guide

Test at **300 °C** with **medium airflow** and adjust one gain at a time:

- **Overshoots past 310 °C on heat-up**: increase `--kd` (`45`–`65`) or lower `--kp` (`9`–`11`).
- **Continuous ±5–10 °C oscillation**: lower `--kp` (`8`–`10`) and `--ki` (`2`–`3`).
- **Settles 3–6 °C below setpoint**: increase `--ki` (`6`–`10`).
- **Slow approach near setpoint**: increase `--kp` (`15`–`18`) or reduce `--full-pwr-err` (`20.0`).

---

## Flashing

> **Safety Warning:** Disconnect AC mains before connecting your SWD programmer.

1. Connect `SWDIO`, `SWCLK`, `GND` (and `3.3V` if powering from the programmer).
2. Flash `858d_apm32f103cbt6_v1.0.bin` at base address **`0x08000000`** (or flash `858d_apm32f103cbt6_v1.0.hex` directly) using STM32CubeProgrammer, ST-Link Utility, OpenOCD, or J-Link.
3. Place the handle in the cradle and power on to verify the startup sequence.
