# Quick 858D Custom Firmware (APM32F103CBT6) — V1.0

![Version](https://img.shields.io/badge/version-V1.1-blue)
![MCU](https://img.shields.io/badge/MCU-APM32F103CBT6-orange)
![Python](https://img.shields.io/badge/tuner-Python%203.7%2B-green)

Enhanced firmware for **Quick 858D** hot air rework stations based on the **APM32F103CBT6** (ARM Cortex-M3, 72 MHz, 128 KB Flash), paired with a zero-dependency Python parameter tuner (`858d_tuner.py`).

> [!CAUTION]
> **Read Before Flashing or Powering On**
> - **Chip & PCB Matching:** Built specifically for **APM32F103CBT6** (128 KB Flash) Quick 858D boards matching the exact pinout below. Flashing onto a different MCU or PCB revision can damage hardware or cause uncontrolled heating.
> - **Firmware Corruption:** Always back up your existing firmware before flashing, enable **Verify after programming**, and only edit parameters via `858d_tuner.py`.
> - **High Voltage (AC Mains):** The Quick 858D PCB carries lethal AC mains voltage on the heater/TRIAC/MOC3041 stage. **Always unplug AC power** before connecting an SWD programmer or touching the board.
> - **High Temperature & Fire Hazard:** The nozzle operates up to **450 °C**. Bench-test with the heating element disconnected (or via a series dim-bulb tester) after flashing, and never leave the station unattended.
> - **Required Power Cycles After Flashing:** After programming the MCU, the station stays locked for the first 4 power-ons. **You must turn the power OFF and ON until the 5th power cycle** before normal operation begins.

## What's New in V1.1

- **3-Zone Temperature PID Gain Scheduling**: Independent `(Kp, Ki, Kd)` tuning for **Low** (`100–220 °C`), **Mid** (`221–350 °C`), and **High** (`351–450 °C`) setpoints.
- **Fan-Speed Adaptive PID Scaling (`PA2`)**: Dynamically scales `Kp` and `Ki` (`0.6×–1.6×`) from real-time `PA2` fan current sense so airflow changes don't cause droop or overshoot.
- **5-Point Thermocouple Calibration**: Piecewise-linear signed temperature offset calibration at `100`, `200`, `300`, `400`, and `450 °C` (0.1 °C resolution) applied to both PID control and display.
- **2-Byte XOR Flash Checksum**: Every 4-byte wear-leveling slot stores `set_temp` + `set_temp ^ 0xA55A` across 10 Flash pages (`0x0800C800`–`0x0800EFFF`) with 500 ms debounce and brownout recovery.
- **Optional `PA7` Full-Speed Idle Cooldown Output**: Drives `PA7 = HIGH` when idle & `> 100 °C` (and `LOW` everywhere else) for an optional 3-part high-speed cooldown hardware mod.

## Core Features

- **Post-Flash Boot Lock Screen**: Power cycles 1–4 after flashing lock all functions off; normal operation unlocks on the 5th power cycle.
- **Cradle Startup Interlock (`H-E`)**: Prevents startup/heating if powered on out of the cradle until placed in the cradle.
- **Power-On Fan Self-Test (`[==]`)**: Runs a 3-second circling perimeter fan check with heating locked off.
- **Latched Open & Short Fan Protection (`F-E`)**: Trips in 50 ms on overcurrent/short (`> ~1.0 A`) or 1.0 s on open-circuit, cutting `PA5`, `PA6`, and `PA7` and latching `F-E` until power-cycled.
- **Extended Idle Cooldown & 120 °C Hysteresis**: Cools to `≤ 100 °C`, extends fan blow for 15 s, and only restarts if residual heat exceeds 120 °C.
- **Idle Breathing Display & 10-Minute Screensaver**: Smooth ~120 Hz breathing temperature fade at idle, switching after 10 minutes to a 24-segment (including dots) screensaver.

---

## Hardware Pinout

| MCU Pin | Function |
| :--- | :--- |
| `PD0` / `PD1` | 8 MHz HSE Crystal (PLL × 9 → 72 MHz) |
| `PA0` | 10 kΩ NTC ambient sensor (`ADC1_IN0`, 10 kΩ pull-up to 3.3 V) |
| `PA1` | Thermocouple op-amp `OP07C` pin 6 (`ADC1_IN1`) |
| `PA2` | Fan current sense across 2 Ω resistor to GND (`ADC1_IN2`) |
| `PA3` | 25 kHz 50% charge pump (`TIM2_CH4`) → cap → `WV4` → `OP07C` pin 4 |
| `PA5` | Fan shutoff (`1AM` → `TIP122`, active LOW = fan ON) |
| `PA6` | Heater TRIAC (`4.7 kΩ` → `Y1` → `MOC3041` pin 2, active HIGH = heater ON) |
| `PA7` | *(Optional)* Full-speed idle cooldown boost (`HIGH` when idle & `> 100 °C`) |
| `PA8`–`PA10` | 7-segment common-anode digits (active LOW) |
| `PB0`–`PB7` | 7-segment segments `a`–`g` + decimal point (active LOW) |
| `PB8`–`PB9` | UP / DOWN setpoint buttons (active LOW, internal pull-up) |
| `PC15` | Handle cradle reed switch (LOW = in cradle, HIGH = lifted) |

---

## Using `858d_tuner.py`

Requires **Python 3.7+** (standard library only).

```bash
# View all 28 current parameters
python3 858d_tuner.py 858d_apm32f103cbt6_v1.1.bin --show

# Interactive menu
python3 858d_tuner.py 858d_apm32f103cbt6_v1.1.bin

# CLI tuning example (PID zones + fan scaling + thermocouple calibration)
python3 858d_tuner.py 858d_apm32f103cbt6_v1.1.bin \
  --kp-low 9 --kp-mid 12 --kp-high 18 \
  --fan-ref-adc 400 --fan-pid-scale 80 \
  --cal-200 -5.0 --cal-300 -10.0 --cal-400 -12.0 \
  -o 858d_v1.1_custom.bin --hex
```

---

## Parameter Reference (`0x2700` & `0x2740`)

| # | Offset | Name | CLI Flag | Default | Safe Range | Description |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `0x2700` | `kp_mid` | `--kp-mid` | `13` | `1–100` | Mid-zone PID proportional gain (`221–350 °C`) |
| 2 | `0x2702` | `ki_mid` | `--ki-mid` | `4` | `0–100` | Mid-zone PID integral gain |
| 3 | `0x2704` | `kd_mid` | `--kd-mid` | `32` | `0–200` | Mid-zone PID derivative braking |
| 4 | `0x2706` | `full_pwr_err_x10` | `--full-pwr-err` | `300` (`30.0 °C`) | `50–1000` | Full 100% power band below setpoint (0.1 °C) |
| 5 | `0x2708` | `boot_fan_ticks` | `--boot-fan-sec` | `300` (`3.0 s`) | `100–6000` | Power-on `[==]` fan check duration (10 ms ticks) |
| 6 | `0x270A` | `ext_fan_ticks` | `--ext-fan-sec` | `1500` (`15.0 s`) | `0–12000` | Idle fan extension after cooling to `≤ 100 °C` (10 ms ticks) |
| 7 | `0x270C` | `disp_upd_ticks` | `--disp-upd-ms` | `35` (`350 ms`) | `5–200` | 7-segment temperature refresh interval (10 ms ticks) |
| 8 | `0x270E` | `blink_on_ticks` | *(reserved)* | `70` (`700 ms`) | `10–500` | Reserved legacy blink timing (unused in breathing mode) |
| 9 | `0x2710` | `breath_per_ticks` | `--breath-sec` | `240` (`2.4 s`) | `40–400` | Idle breathing fade cycle period (10 ms ticks) |
| 10 | `0x2712` | `fan_oc_adc` | `--fan-oc-amps` | `2500` (`~1.01 A`) | `500–4090` | Fan short/overcurrent trip (`ADC ≈ I_fan × 2482` @ 2 Ω) |
| 11 | `0x2714` | `fan_open_adc` | `--fan-open-adc` | `5` (`~2 mA`) | `0–200` | Fan open-circuit trip (`PA2 <= threshold`) |
| 12 | `0x2716` | `screensaver_ticks` | `--screensaver-min` | `60000` (`10 min`) | `500–65535` | Idle time before 24-segment screensaver (10 ms ticks) |
| 13 | `0x2718` | `fan_restart_temp` | `--fan-restart-temp` | `120` (`120 °C`) | `101–200` | Idle fan restart threshold after stopping (°C) |
| 14 | `0x2740` | `kp_low` | `--kp-low` | `10` | `1–100` | Low-zone PID proportional gain (`100–zone_low_max °C`) |
| 15 | `0x2742` | `ki_low` | `--ki-low` | `3` | `0–100` | Low-zone PID integral gain |
| 16 | `0x2744` | `kd_low` | `--kd-low` | `40` | `0–200` | Low-zone PID derivative braking |
| 17 | `0x2746` | `kp_high` | `--kp-high` | `16` | `1–100` | High-zone PID proportional gain (`zone_high_min–450 °C`) |
| 18 | `0x2748` | `ki_high` | `--ki-high` | `6` | `0–100` | High-zone PID integral gain |
| 19 | `0x274A` | `kd_high` | `--kd-high` | `28` | `0–200` | High-zone PID derivative braking |
| 20 | `0x274C` | `zone_low_max` | `--zone-low-max` | `220` (`220 °C`) | `120–300` | Upper temperature boundary of Low PID zone (°C) |
| 21 | `0x274E` | `zone_high_min` | `--zone-high-min` | `351` (`351 °C`) | `250–430` | Lower temperature boundary of High PID zone (°C) |
| 22 | `0x2750` | `fan_ref_adc` | `--fan-ref-adc` | `400` (`~161 mA`) | `50–2000` | `PA2` baseline fan ADC for 1.0× PID gain |
| 23 | `0x2752` | `fan_pid_scale` | `--fan-pid-scale` | `64` | `0–256` | Fan-speed PID gain sensitivity (`0` = off, clamps `0.6×–1.6×`) |
| 24 | `0x2754` | `cal_off_100` | `--cal-100` | `0` (`+0.0 °C`) | `-500..+500` | Signed thermocouple calibration offset at `100 °C` (0.1 °C) |
| 25 | `0x2756` | `cal_off_200` | `--cal-200` | `0` (`+0.0 °C`) | `-500..+500` | Signed thermocouple calibration offset at `200 °C` (0.1 °C) |
| 26 | `0x2758` | `cal_off_300` | `--cal-300` | `0` (`+0.0 °C`) | `-500..+500` | Signed thermocouple calibration offset at `300 °C` (0.1 °C) |
| 27 | `0x275A` | `cal_off_400` | `--cal-400` | `0` (`+0.0 °C`) | `-500..+500` | Signed thermocouple calibration offset at `400 °C` (0.1 °C) |
| 28 | `0x275C` | `cal_off_450` | `--cal-450` | `0` (`+0.0 °C`) | `-500..+500` | Signed thermocouple calibration offset at `450 °C` (0.1 °C) |

---

## Flashing

1. Unplug AC mains and connect SWD (`SWDIO`, `SWCLK`, `GND`, `3.3V`).
2. Flash `858d_apm32f103cbt6_v1.1.bin` at **`0x08000000`** (or `858d_apm32f103cbt6_v1.1.hex`) with **Verify** enabled.
3. Reassemble, place handle in cradle, and power-cycle until the 5th boot to unlock normal operation.
