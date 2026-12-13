"""音声ファイルのテンポを推定する（オンセット包絡の自己相関）: scripts/tempo.py FILE..."""

import sys

import numpy as np
import soundfile as sf
from scipy.signal import stft

for path in sys.argv[1:]:
    audio, sr = sf.read(path)
    mono = audio.mean(axis=1) if audio.ndim == 2 else audio
    hop = 512
    _, _, z = stft(mono, sr, nperseg=2048, noverlap=2048 - hop)
    mag = np.log1p(np.abs(z))
    flux = np.maximum(np.diff(mag, axis=1), 0).sum(axis=0)
    flux -= flux.mean()
    ac = np.correlate(flux, flux, "full")[len(flux) - 1 :]
    fps = sr / hop
    lags = np.arange(len(ac))
    bpm = 60 * fps / np.maximum(lags, 1)
    band = (bpm >= 120) & (bpm <= 200)
    best = lags[band][np.argmax(ac[band])]
    print(f"{path}: {60 * fps / best:.1f} BPM")
