# /// script
# requires-python = ">=3.9"
# dependencies = ["faster-whisper>=1.0", "numpy"]
# ///
"""Transcribe a 16 kHz mono WAV with Whisper, locally and free.

    uv run transcribe.py --warm       download the model once, before a batch
    uv run transcribe.py audio.wav

Prints the transcript. WHISPER_MODEL picks the model (default "small", which
detects the language; "small.en" is slightly better for English only).
"""
import os
import sys
import wave

import numpy as np
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000


def load(path):
    # Read the samples here: faster-whisper's own loader breaks on newer PyAV releases.
    with wave.open(path) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (SAMPLE_RATE, 1, 2):
            raise ValueError("expected 16 kHz mono 16-bit WAV")
        samples = np.frombuffer(audio.readframes(audio.getnframes()), np.int16)
    return samples.astype(np.float32) / 32768


def load_model():
    """Use the cached model without contacting the model host, which rate-limits parallel runs."""
    name = os.environ.get("WHISPER_MODEL", "small")
    options = {"device": "cpu", "compute_type": "int8"}
    try:
        return WhisperModel(name, local_files_only=True, **options)
    except (OSError, ValueError, RuntimeError):
        return WhisperModel(name, **options)


def main():
    model = load_model()
    if sys.argv[1] == "--warm":
        print("model ready")
        return
    segments, info = model.transcribe(load(sys.argv[1]), vad_filter=False)
    print(" ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.8))
    print(f"language: {info.language}", file=sys.stderr)


if __name__ == "__main__":
    main()
