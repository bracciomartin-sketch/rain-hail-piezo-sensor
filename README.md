# Rain & Hail Detection with a Piezoelectric Sensor (ESP32)

Smart weather station project for the *Embedded DSP Systems* course (VUB). A piezoelectric element picks up the impacts of raindrops and hailstones. A charge amplifier conditions the signal, an ESP32 samples it, and MicroPython code on the board classifies the event as **idle, rain, hail or shock** and estimates its intensity.

📄 **Report:** [Smart_wheater_station_rain_and_hail_detection.pdf](Smart_wheater_station_rain_and_hail_detection.pdf) (source: `.docx` in the same folder)

## How it works

| Layer | Implementation |
|---|---|
| Sensing | Piezo disc + charge amplifier around a **TLV2372** op-amp (23 MΩ ∥ 100 pF feedback, 1.65 V virtual ground from a 10 k/10 k divider) |
| Data acquisition | ESP32 ADC on GPIO 32, 11-bit, **6 kS/s**, 5 s captures, double-buffered in 1024-sample chunks via a timer interrupt |
| Data processing | Per chunk: Hann-windowed FFT → mean power in a low band (100–600 Hz) and a mid band (600–1300 Hz), plus impulse detection (peak thresholds 1100 / 800 with dead zone) |

Classification rules (`Software/esp32/main_esp32.py`):
- ≤ 3 impulses and low amplitude → **IDLE**
- very high amplitude or > 80 impulses → **SHOCK**
- low-band power > 1.8 × mid-band power → **HAIL**
- mid-band power > low-band power → **RAIN**
- Intensity (LOW / MODERATE / HIGH) from the impulse count and average amplitude

## Repository layout

```
Software/
  esp32/main_esp32.py        MicroPython firmware: sampling, FFT, impulse detection, classification
  graph_tool/graphs_plot.py  Plot a capture (time domain, spectrum)
  graph_tool/plot3.py        Plotting script used for the final measurements (time, peaks, Welch PSD)
  graph_tool/*.bin           Example captures
  measurements/              Labelled ADC captures: rain low/medium/hard, hail low/medium/hard, single drop/stone, idle
adc measurements/            Extra captures and plots per scenario (calm/medium/hard rain, low/normal hail, idle)
Oscilloscope images/         Scope captures (time + FFT) of rain, hail and idle sensor
Simulations/Sensing layter/  LTspice (.asc) and PSpice (TLV2372) simulations of the charge amplifier
Simulations/Tools/           Tools used to simulate rain (colander, garden sprayer)
Prototyping/Setup images/    Test setup and perfboard photos
Documents/                   Spectra comparison figure
```

## Capture file format

`.bin` files are raw little-endian `uint16` samples (11-bit values), 6000 Hz × 5 s = 30 000 samples (60 kB). Load them with:

```python
import numpy as np
samples = np.fromfile("samples_11bit.bin", dtype="<u2")
volts = samples / (2**11 - 1) * 3.3
```

## Running

1. Flash MicroPython **with ulab** (for `ulab.numpy`) on the ESP32.
2. Copy `Software/esp32/main_esp32.py` to the board as `main.py` and connect the amplifier output to GPIO 32.
3. Results are printed over serial; the raw capture is saved on the board as `samples_11bit.bin`.
4. Copy the `.bin` file to your PC and run `plot3.py` or `graphs_plot.py` (needs `numpy`, `scipy`, `matplotlib`).

## Notes

The op-amp SPICE models (TI TLV2372, NE5532, CA3140) are not included because they are vendor files. To run the LTspice simulations, download them from the manufacturers' websites and place them in `Simulations/Sensing layter/opamps/<part>/`.
