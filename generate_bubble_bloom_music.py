"""สร้างเพลงวนเบา ๆ ของ Bubble Bloom ด้วย Python standard library เท่านั้น."""

import math
import struct
import wave
from pathlib import Path


SAMPLE_RATE = 22_050
BPM = 96
BEAT_SECONDS = 60 / BPM
TOTAL_BEATS = 16
OUTPUT_FILE = Path(__file__).resolve().parent / "bubble_bloom_music.wav"

NOTES = {
    "C3": 130.81,
    "D3": 146.83,
    "E3": 164.81,
    "F3": 174.61,
    "G3": 196.00,
    "A3": 220.00,
    "B3": 246.94,
    "C4": 261.63,
    "D4": 293.66,
    "E4": 329.63,
    "F4": 349.23,
    "G4": 392.00,
    "A4": 440.00,
    "C5": 523.25,
    "D5": 587.33,
}


def add_note(samples, note, start, duration, volume, instrument="pluck"):
    """ผสมโน้ตคลื่นไซน์ลงในเพลง พร้อมหัวและท้ายเสียงที่นุ่ม."""
    first = round(start * SAMPLE_RATE)
    count = min(round(duration * SAMPLE_RATE), len(samples) - first)
    frequency = NOTES[note]
    attack_time = 0.025 if instrument == "pluck" else 0.22
    release_time = 0.09 if instrument == "pluck" else 0.35

    for offset in range(max(0, count)):
        elapsed = offset / SAMPLE_RATE
        remaining = duration - elapsed
        envelope = min(1.0, elapsed / attack_time, remaining / release_time)
        if instrument == "pluck":
            envelope *= math.exp(-2.0 * elapsed / duration)
        angle = 2 * math.pi * frequency * elapsed
        if instrument == "pluck":
            tone = math.sin(angle) + 0.16 * math.sin(2 * angle) + 0.035 * math.sin(3 * angle)
        else:
            tone = math.sin(angle)
        samples[first + offset] += volume * envelope * tone


def create_music():
    duration = TOTAL_BEATS * BEAT_SECONDS
    samples = [0.0] * round(duration * SAMPLE_RATE)

    # คอร์ด C, Am, F, G เป็นเสียงรอง เพื่อให้เพลงฟังนุ่มและวนได้ต่อเนื่อง
    chords = [
        ("C3", "E3", "G3"),
        ("A3", "C4", "E4"),
        ("F3", "A3", "C4"),
        ("G3", "B3", "D4"),
    ]
    bar_duration = 4 * BEAT_SECONDS
    for bar, chord in enumerate(chords):
        for note in chord:
            add_note(samples, note, bar * bar_duration, bar_duration - 0.16,
                     0.008, instrument="pad")

    # เมโลดีสั้น ๆ ใช้โน้ตไม่สูงมากและเว้นจังหวะให้ฟังสบาย
    melody = [
        "G4", "E4", "C5", "E4", "G4", "E4", "D4", None,
        "A4", "G4", "E4", "G4", "C5", "A4", "G4", None,
    ]
    for beat, note in enumerate(melody):
        if note:
            add_note(samples, note, beat * BEAT_SECONDS, BEAT_SECONDS * 0.72,
                     0.052, instrument="pluck")

    # เบสเบา ๆ ที่ต้นจังหวะ ช่วยให้รู้สึกเหมือนเพลงเกมโดยไม่กลบเมโลดี
    bass_notes = ["C3", "C3", "G3", "G3", "A3", "A3", "E3", "E3",
                  "F3", "F3", "C3", "C3", "G3", "G3", "D3", "D3"]
    for beat, note in enumerate(bass_notes):
        add_note(samples, note, beat * BEAT_SECONDS, BEAT_SECONDS * 0.5,
                 0.012, instrument="pluck")

    pcm = bytearray()
    for sample in samples:
        value = max(-1.0, min(1.0, sample))
        pcm.extend(struct.pack("<h", round(value * 32_767)))

    with wave.open(str(OUTPUT_FILE), "wb") as music_file:
        music_file.setnchannels(1)
        music_file.setsampwidth(2)
        music_file.setframerate(SAMPLE_RATE)
        music_file.writeframes(pcm)

    print(f"Created {OUTPUT_FILE.name} ({duration:.1f} seconds, soft original loop)")


if __name__ == "__main__":
    create_music()
