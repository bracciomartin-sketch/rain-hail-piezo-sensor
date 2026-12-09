from machine import ADC, Pin, Timer
import micropython, gc, os, array
from ulab import numpy as np
import time

time.sleep(2)

# ─── Configuration ───
RATE        = 6_000                 # Samples per second
SECONDS     = 5                     # Logging duration
TOTAL       = RATE * SECONDS        # Total samples to capture
PIN_NUM     = 32                    # ADC pin
FILENAME    = "samples_11bit.bin"	# Name of the Data file
CHUNK       = 1_024                 # Buffer size 
THRESHOLD   = 1100                  # Peak detection threshold

gc.collect()                       

#  Memory buffers 
buf_a = array.array('H', (0 for _ in range(CHUNK)))
buf_b = array.array('H', (0 for _ in range(CHUNK)))

#  ADC setup 
adc = ADC(Pin(PIN_NUM))
adc.atten(ADC.ATTN_11DB)           # 0 to 3.3V rante
adc.width(ADC.WIDTH_11BIT)         # 11-bit resolution

micropython.alloc_emergency_exception_buf(100) # Allocates memory fot the ADC readings

# Global variables
active_buf   = buf_a
idx          = 0
samples_left = TOTAL
write_buf    = None
capture_done = False

# Timer to do the readings
def _adc_irq(t):
    global idx, active_buf, write_buf, samples_left, capture_done
    active_buf[idx] = adc.read_u16() >> 5  # Convert to 11-bit
    idx += 1
    samples_left -= 1

    if idx == CHUNK or samples_left == 0:
        print("samples left", samples_left)
        write_buf  = active_buf
        active_buf = buf_b if active_buf is buf_a else buf_a
        idx = 0
        micropython.schedule(_flush, 0)
        if samples_left == 0:
            t.deinit()
            capture_done = True

# Detect impulses
def detect_impulses(buffer, high_thresh=1100, low_thresh=800, dead_zone=10):
    impulses = []
    cooldown = 0
    for i in range(1, len(buffer)-1):
        if cooldown > 0:
            cooldown -= 1
            continue
        if (buffer[i] > high_thresh and buffer[i] > buffer[i - 1] and buffer[i] > buffer[i + 1]) or \
           (buffer[i] < low_thresh and buffer[i] < buffer[i - 1] and buffer[i] < buffer[i + 1]):
            impulses.append((i, buffer[i]))
            cooldown = dead_zone
    return impulses

# FFT & Classification
# Will also release the buffer memory
def _flush(_):
    global write_buf
    print("buff size:",len(write_buf))
    print(write_buf[0])
    if write_buf is not None:
        
        f.write(write_buf)  # Save raw data
        
        # Calculate Hanning transform
        signal = np.array(write_buf)
        signal = signal - np.mean(signal)

        N = len(signal)
        hanning = 0.5 - 0.5 * np.cos(2 * np.pi * np.linspace(0, 1, N))
        windowed = signal * hanning
     
        spectrum = np.fft.fft(windowed)
        spectrum = np.sqrt(spectrum.real**2 + spectrum.imag**2)[0:N//2]

        freq_res = RATE / N

        low_band = (int(100 / freq_res), int(600 / freq_res))
        mid_band = (int(600 / freq_res), int(1300 / freq_res))

        # Get power of low and mid band + peaks
        low_power = np.mean(spectrum[low_band[0]:low_band[1]])
        mid_power = np.mean(spectrum[mid_band[0]:mid_band[1]])
        peak_power = np.max(spectrum)

        print("Low power", low_power)
        print("Mid power", mid_power)
        print("Peak powers", peak_power)
        
        # Detect impulses
        impulses = detect_impulses(write_buf)
        impulse_count = len(impulses) # Count of pulses
        avg_amp = np.mean([v for _, v in impulses]) if impulses else 0 
        
        # Event classification
        if impulse_count <= 3 and avg_amp < 900:
            event_type = "IDLE"
            intensity = "NONE"
        elif avg_amp > 2500 or impulse_count > 80:
            event_type = "SHOCK"
            intensity = "HIGH"
        elif low_power > 1.8 * mid_power:
            event_type = "HAIL"
            if impulse_count > 30 and avg_amp > 1800:
                intensity = "HIGH"
            elif impulse_count > 10:
                intensity = "MODERATE"
            else:
                intensity = "LOW"
        elif mid_power > low_power:
            event_type = "RAIN"
            if impulse_count > 30 and avg_amp > 1800:
                intensity = "HIGH"
            elif impulse_count > 10:
                intensity = "MODERATE"
            else:
                intensity = "LOW"
        else:
            event_type = "UNKNOWN"
            intensity = "UNDEFINED"

        print(f"Detected: {event_type} – Intensity: {intensity} – {impulse_count} impulses – Avg Amp: {int(avg_amp)} – Peak FFT: {peak_power:.2f}")
        write_buf = None


# ─── Main ───
with open(FILENAME, "wb") as f:
    tim = Timer(0)
    tim.init(freq=RATE, mode=Timer.PERIODIC, callback=_adc_irq)

    print("Starting 5-second capture...")
    while not capture_done:
        pass

#print("Capture complete – wrote", os.stat(FILENAME)[6], "bytes to", FILENAME)
#print("Free heap afterwards:", gc.mem_free(), "bytes")
