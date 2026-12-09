import numpy as np
import matplotlib.pyplot as plt
from scipy.signal import  welch
from scipy.signal.windows import hann
from scipy.fft import rfft, rfftfreq

# Configuration values  
FILENAME   = "samples_11bit.bin"   
FS_HZ      = 6_000                   # sample rate
ADC_BITS   = 11                      # you right-aligned before saving (>>5)
V_REF      = 3.3                   
DURATION_S = 5                       # (6000 Hz × 5 s = 30 000 samples)


# Load the raw bytes straight into a little-endian 16-bit array
samples = np.fromfile(FILENAME, dtype="<u2")      # uint16 LE

# Convert ADC values back to Volts
volts = samples * (V_REF / ((1 << ADC_BITS) - 1))

# Plop signal into a time domain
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

# Calculate FFT entire signal
N_FFT   = volts.size                            
window  = hann(N_FFT, sym=False)             
windowed = volts * window                    
fft_vals = np.fft.rfft(windowed, n=N_FFT)    
fft_mag  = np.abs(fft_vals) / (np.sum(window) / 2)  
freqs    = np.fft.rfftfreq(N_FFT, 1 / FS_HZ) 


# Apply Hann window to reduce spectral leakage
N_FFT   = volts.size
window  = hann(N_FFT, sym=False)
windowed = volts * window

# Compute FFT and normalize for window energy loss
fft_vals = rfft(windowed, n=N_FFT)
fft_mag  = np.abs(fft_vals) / (np.sum(window) / 2)
freqs    = rfftfreq(N_FFT, 1 / FS_HZ)


# Welch's method with Hann window
nperseg = 1024  
noverlap = nperseg // 2  

freqs, psd = welch(volts, fs=FS_HZ, window='hann', nperseg=nperseg, noverlap=noverlap, scaling='spectrum')

# Plot
plt.figure(figsize=(10, 4))
plt.plot(freqs, np.sqrt(psd), color='black') 
plt.title("FFT")
plt.xlabel("Frequency [Hz]")
plt.ylabel("Amplitude [V]")
plt.grid(True, linestyle=":")
plt.xlim(0, FS_HZ / 2)
plt.tight_layout()
plt.show()
