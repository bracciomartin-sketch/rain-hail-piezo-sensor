# desktop_read_and_plot.py
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from scipy.signal import find_peaks, welch
from scipy.signal.windows import hann
from scipy.fft import rfft, rfftfreq

# --- Adjust these if you change them on the MicroPython side -------------
FILENAME   = "samples_11bit.bin"   # copy from the board to the same folder
FS_HZ      = 6_000                 # sample-rate you used
ADC_BITS   = 11                    # you right-aligned before saving (>>5)
V_REF      = 3.3                   # ESP32 default; set yours if different
DURATION_S = 5                     # (6000 Hz × 2 s = 12 000 samples)
# ------------------------------------------------------------------------

# 1) Load the raw bytes straight into a little-endian 16-bit array
samples = np.fromfile(FILENAME, dtype="<u2")      # uint16 LE

# 2) Quick sanity check so you notice transfer/size mistakes early
expected = FS_HZ * DURATION_S
if samples.size != expected:
    print(f"⚠️  Expected {expected} samples, got {samples.size}")

# 3) Convert counts → volts (optional, but nice for readability)
#    Because the values were already right-aligned in MicroPython
#    they range 0…2¹¹-1  (0–2047).
volts = samples * (V_REF / ((1 << ADC_BITS) - 1))

# 4) Build a matching time axis and plot
t = np.arange(samples.size) / FS_HZ

plt.figure(figsize=(10, 4))
plt.plot(t, volts)
plt.title(f"ADC capture – {FS_HZ/1000:.1f} kS/s, {ADC_BITS}-bit, {DURATION_S}s")
plt.xlabel("Time [s]")
plt.ylabel("Voltage [V]")
plt.ylim(0, V_REF) 
plt.grid(True, which="both", linestyle=":")
plt.tight_layout()
plt.show(block=False)

# -- Calculate FFT entire signal


N_FFT   = volts.size                            # FFT size = segment length
window  = hann(N_FFT, sym=False)           # Hann window, non-symmetric (for FFT)
windowed = volts * window                    # Apply window to signal segment
fft_vals = np.fft.rfft(windowed, n=N_FFT)    # Compute real FFT
fft_mag  = np.abs(fft_vals) / (np.sum(window) / 2)  # Normalize for correct amplitude
freqs    = np.fft.rfftfreq(N_FFT, 1 / FS_HZ) # Frequency axis (0 to Nyquist)





# Apply Hann window to reduce spectral leakage
N_FFT   = volts.size
window  = hann(N_FFT, sym=False)
windowed = volts * window

# Compute FFT and normalize for window energy loss
fft_vals = rfft(windowed, n=N_FFT)
fft_mag  = np.abs(fft_vals) / (np.sum(window) / 2)
freqs    = rfftfreq(N_FFT, 1 / FS_HZ)

# Welch's method with Hann window
nperseg = 1024  # Length of each segment (adjustable)
noverlap = nperseg // 2  # 50% overlap is common

freqs, psd = welch(volts, fs=FS_HZ, window='hann', nperseg=nperseg, noverlap=noverlap, scaling='spectrum')

# Plot
plt.figure(figsize=(10, 4))
plt.plot(freqs, np.sqrt(psd), color='black')  # sqrt to get back to amplitude from power
plt.title("FFT")
plt.xlabel("Frequency [Hz]")
plt.ylabel("Amplitude [V]")
plt.grid(True, linestyle=":")
plt.xlim(0, FS_HZ / 2)
plt.tight_layout()
plt.show()

"""# Find the peaks
peaks, _ = find_peaks(volts, height=2, distance=100)  
print("Detected Peaks:")
for peak in peaks:  # Print the index of each peak
    print(f"Peak at index {peak}, time {t[peak]:.3f} s, voltage {volts[peak]:.3f} V")"""


"""# -- split the signal into impulses
WIN_MS   = 2                              # milliseconds before & after
N_BEFORE = int(FS_HZ * WIN_MS / 1000)      # 60 samples at 6 kHz
N_AFTER  = N_BEFORE
SEG_LEN  = N_BEFORE + N_AFTER              # 120 samples per impulse

# Collect impulses in a list first …
seg_list = [
    volts[p - N_BEFORE : p + N_AFTER]
    for p in peaks
    if p - N_BEFORE >= 0 and p + N_AFTER < volts.size
]

# … then make it a 2-D NumPy array so .shape exists
segments = np.asarray(seg_list)            # shape: (n_peaks, SEG_LEN)

if segments.size == 0:                     # nothing matched? bail early
    raise ValueError("No impulses captured—try lowering the height "
                     "threshold or distance parameter in find_peaks().")

print(f"Extracted {segments.shape[0]} impulses, "
      f"{SEG_LEN} samples each ({SEG_LEN / FS_HZ * 1000:.1f} ms)")

# optional: time vector centred on the peak (−10 ms … +9.98 ms)
t_rel = (np.arange(SEG_LEN) - N_BEFORE) / FS_HZ   # seconds

# -----------------------------------------------------------------
# 6) Plot all impulses on one figure for a quick visual check
# -----------------------------------------------------------------
plt.figure(figsize=(8, 4))
for seg in segments:
    plt.plot(t_rel * 1e3, seg)           # convert x-axis to milliseconds
plt.title("Individual impulses (aligned on detected peaks)")
plt.xlabel("Time relative to peak [ms]")
plt.ylabel("Voltage [V]")
plt.ylim(0, V_REF)                       # lock to 0-3.3 V as requested
plt.grid(True, linestyle=":")
plt.tight_layout()
plt.show(block=False)

# -----------------------------------------------------------------
# 7) FFT analysis of the impulses
# -----------------------------------------------------------------

# --- parameters ----------------------------------------------------------
N_FFT   = SEG_LEN                         # same length as each impulse (120 samples)
window  = hann(SEG_LEN, sym=False)        # Hann window
freqs   = np.fft.rfftfreq(N_FFT, 1 / FS_HZ)   # 0 … Nyquist (3 kHz)

# --- FFT for each impulse (magnitude, linear scale) ----------------------
imp_fft = np.abs(np.fft.rfft(segments * window, axis=1)) / SEG_LEN    # shape (n_peaks, N_FFT/2+1)

# --- “Combined” FFT: use the *mean impulse* ------------------------------
mean_impulse = segments.mean(axis=0)
mean_fft     = np.abs(np.fft.rfft(mean_impulse * window)) / SEG_LEN

# -----------------------------------------------------------------
# 8) Plot the spectra
# -----------------------------------------------------------------
fig, (ax_each, ax_mean) = plt.subplots(2, 1, figsize=(10, 8), sharex=True)

# a) Every impulse, light lines
for spec in imp_fft:
    ax_each.plot(freqs, spec, alpha=0.3)
ax_each.set(
    title  = "FFT of every individual impulse",
    ylabel = "Amplitude [V]",
)
ax_each.grid(True, linestyle=":")

# b) Combined (mean) impulse, bold line
ax_mean.plot(freqs, mean_fft, color="k", lw=2, label="Mean impulse")
ax_mean.set(
    title  = "FFT of the *combined* (mean) impulse",
    xlabel = "Frequency [Hz]",
    ylabel = "Amplitude [V]",
)
ax_mean.grid(True, linestyle=":")
ax_mean.legend()

plt.tight_layout()
plt.show()"""

