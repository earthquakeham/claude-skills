"""효과음·배경음을 «직접 합성»해 engine/audio/ 에 낸다(make-video-2d 스킬).

쓰는 법:  python3 tools/make_audio.py

★ 남의 음원을 쓰지 않는다 — 라이선스를 따질 일이 없다(assets/sfx 의 README 규율과 같은 이유).
★ 낸 것:
    sparkle.wav  장면이 바뀔 때 「띠링~」(높은 음 아르페지오 + 반짝임)
    wipe.wav     전·후 비교에서 «후»로 넘어갈 때 「샤라랑」(위로 쓸어 올리는 글리산도)
    bgm.wav      오르골풍 배경음 16마디(C–Am–F–G) — render.mjs 가 필요한 만큼 이어 붙인다
    page.wav     잡지 넘기는 「촤락」(걸러낸 잡음 쓸기) + 끝의 작은 반짝임       — magazine
    shutter.wav  즉석카메라 「찰칵·지잉」(딸깍 두 번 + 필름 나오는 모터음)       — polaroid
    slide.wav    비교 막대가 오가는 「스윽」(부드러운 바람 소리 왕복)             — magnifier
    bgm-elegant.wav  느린 피아노 + 따뜻한 패드(66bpm · Cmaj7–Am9–Fmaj7–G6)   — atelier(브랜드 필름)
    air.wav      장면이 바뀔 때 아주 옅게 부풀었다 사라지는 공기 소리            — atelier
"""
from pathlib import Path

import numpy as np
import wave

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "audio"   # engine/audio — wav 로 내므로 쓰기 전에 m4a 로 바꾼다(ffmpeg -c:a aac -b:a 160k)
rng = np.random.default_rng(7)


def note(freq: float, dur: float, decay: float = 3.0, bright: float = 0.35) -> np.ndarray:
    """오르골 한 음 — 기음 + 배음 두 개, 지수 감쇠"""
    t = np.arange(int(SR * dur)) / SR
    env = np.exp(-decay * t) * np.minimum(1, t / 0.004)
    tone = np.sin(2 * np.pi * freq * t) + bright * np.sin(2 * np.pi * freq * 2.01 * t) \
        + 0.12 * np.sin(2 * np.pi * freq * 3.98 * t)
    return tone * env


def midi(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def place(buf: np.ndarray, clip: np.ndarray, at: float) -> None:
    i = int(at * SR)
    j = min(len(buf), i + len(clip))
    buf[i:j] += clip[: j - i]


def save(name: str, x: np.ndarray, peak: float = 0.8) -> None:
    x = x / (np.abs(x).max() + 1e-9) * peak
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print("→", OUT / name, f"{len(x) / SR:.2f}s")


def sparkle() -> np.ndarray:
    buf = np.zeros(int(SR * 1.6))
    for k, m in enumerate([84, 88, 91, 96, 100]):  # C6 E6 G6 C7 E7
        place(buf, note(midi(m), 1.2, decay=4.5, bright=0.2) * (1 - k * 0.1), k * 0.055)
    for _ in range(18):  # 반짝이 알갱이
        place(buf, note(between(3500, 7000), 0.25, decay=18, bright=0) * 0.25, between(0.05, 0.9))
    return buf


def between(a: float, b: float) -> float:
    return float(rng.uniform(a, b))


def wipe() -> np.ndarray:
    buf = np.zeros(int(SR * 1.8))
    scale = [72, 74, 76, 79, 81, 84, 86, 88, 91, 93, 96]
    for k, m in enumerate(scale):
        place(buf, note(midi(m), 0.9, decay=5, bright=0.15) * 0.8, k * 0.06)
    for _ in range(24):
        place(buf, note(between(4000, 8000), 0.2, decay=20, bright=0) * 0.2, between(0.1, 1.1))
    return buf


def bgm() -> np.ndarray:
    bpm = 96
    beat = 60 / bpm
    bars = 16
    buf = np.zeros(int(SR * (bars * 4 * beat + 3)))
    chords = [[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]]  # C Am F G
    melody = [  # 한 마디 8칸(8분음표) — 코드 음 위주의 단순한 오르골 선율
        [76, None, 79, 76, 72, None, 74, 76], [72, None, 76, 72, 69, None, 71, 72],
        [69, None, 72, 77, 76, None, 74, 72], [71, None, 74, 79, 77, None, 74, 71],
    ]
    for bar in range(bars):
        c = chords[bar % 4]
        t0 = bar * 4 * beat
        for k in range(8):  # 분산 화음(아래)
            m = c[[0, 1, 2, 1][k % 4]] + (12 if k >= 4 else 0)
            place(buf, note(midi(m), 1.4, decay=2.6, bright=0.25) * 0.35, t0 + k * beat / 2)
        place(buf, note(midi(c[0] - 12), 3.0, decay=0.9, bright=0.1) * 0.35, t0)  # 베이스
        if bar % 8 >= 2:  # 첫 두 마디는 반주만 — 들어오는 느낌
            for k, m in enumerate(melody[bar % 4]):
                if m is not None:
                    place(buf, note(midi(m + 12), 1.2, decay=3.2, bright=0.3) * 0.5, t0 + k * beat / 2)
    # 아주 옅은 잔향
    d = int(0.11 * SR)
    wet = np.zeros_like(buf)
    wet[d:] += buf[:-d] * 0.3
    wet[2 * d:] += buf[:-2 * d] * 0.15
    return buf + wet


def noise(dur: float) -> np.ndarray:
    return rng.standard_normal(int(SR * dur))


def bandsweep(x: np.ndarray, f0: float, f1: float, q: float = 0.35) -> np.ndarray:
    """잡음을 f0→f1 로 움직이는 대역 통과 — 시간마다 창을 옮기며 FFT 로 거른다(간단·충분)"""
    out = np.zeros_like(x)
    win = 2048
    hop = win // 4
    w = np.hanning(win)
    freqs = np.fft.rfftfreq(win, 1 / SR)
    steps = max(1, (len(x) - win) // hop)
    for k in range(steps):
        i = k * hop
        fc = f0 + (f1 - f0) * k / steps
        spec = np.fft.rfft(x[i:i + win] * w)
        spec *= np.exp(-((np.log(freqs + 1) - np.log(fc)) ** 2) / (2 * q ** 2))
        out[i:i + win] += np.fft.irfft(spec) * w
    return out


def page() -> np.ndarray:
    dur = 0.9
    x = bandsweep(noise(dur), 900, 5200, 0.5)
    t = np.arange(len(x)) / SR
    env = np.sin(np.pi * np.clip(t / 0.55, 0, 1)) ** 1.5
    x = x * env
    x /= np.abs(x).max() + 1e-9
    buf = np.zeros(int(SR * 1.4))
    place(buf, x, 0)
    place(buf, note(midi(96), 0.8, decay=6, bright=0.2) * 0.35, 0.45)
    place(buf, note(midi(100), 0.8, decay=6, bright=0.2) * 0.3, 0.52)
    return buf


def shutter() -> np.ndarray:
    buf = np.zeros(int(SR * 1.3))
    click = bandsweep(noise(0.06), 3000, 2500, 0.4) * np.exp(-np.arange(int(SR * 0.06)) / SR * 90)
    click /= np.abs(click).max() + 1e-9
    place(buf, click, 0.0)
    place(buf, click * 0.7, 0.09)
    t = np.arange(int(SR * 0.7)) / SR   # 필름 나오는 모터 「지잉」
    motor = (np.sign(np.sin(2 * np.pi * 120 * t)) * 0.3 + np.sin(2 * np.pi * 240 * t)) * 0.12
    motor *= np.minimum(1, t / 0.05) * np.minimum(1, (0.7 - t) / 0.1)
    place(buf, motor, 0.2)
    return buf


def slide() -> np.ndarray:
    buf = np.zeros(int(SR * 1.6))
    a = bandsweep(noise(0.7), 600, 2400, 0.45)
    b = bandsweep(noise(0.7), 2400, 700, 0.45)
    for x, at in ((a, 0.0), (b, 0.75)):
        t = np.arange(len(x)) / SR
        x = x * np.sin(np.pi * t / t[-1]) ** 2
        place(buf, x / (np.abs(x).max() + 1e-9) * 0.8, at)
    return buf


def piano(freq: float, dur: float) -> np.ndarray:
    """부드러운 피아노 비슷한 음 — 배음을 여럿 두고 높은 배음이 먼저 사그라진다"""
    t = np.arange(int(SR * dur)) / SR
    x = np.zeros_like(t)
    for k, amp in enumerate([1.0, 0.45, 0.22, 0.12, 0.06], start=1):
        x += amp * np.sin(2 * np.pi * freq * k * (1 + 0.0004 * k) * t) * np.exp(-t * (0.9 + 0.8 * k))
    return x * np.minimum(1, t / 0.006)


def pad(freqs, dur: float) -> np.ndarray:
    t = np.arange(int(SR * dur)) / SR
    x = sum(np.sin(2 * np.pi * f * t) + np.sin(2 * np.pi * f * 1.003 * t) for f in freqs)
    env = np.minimum(1, t / 1.2) * np.minimum(1, (dur - t) / 1.2)
    return x * env / len(freqs)


def bgm_elegant() -> np.ndarray:
    bpm = 66
    beat = 60 / bpm
    bars = 12
    bar = 4 * beat
    buf = np.zeros(int(SR * (bars * bar + 4)))
    chords = [[48, 55, 59, 64], [45, 52, 59, 60], [41, 48, 52, 57], [43, 50, 52, 59]]  # Cmaj7 Am9 Fmaj7 G6
    melody = [[76, None, 74, 71], [72, None, 71, 69], [69, None, 72, 76], [74, None, 71, None]]
    for b in range(bars):
        c = chords[b % 4]
        t0 = b * bar
        place(buf, pad([midi(m) for m in c[1:]], bar + 0.6) * 0.16, t0)
        place(buf, piano(midi(c[0]), 4.0) * 0.5, t0)
        for k, m in enumerate([c[1], c[2], c[3], c[2]]):   # 느린 분산 화음
            place(buf, piano(midi(m + 12), 3.0) * 0.28, t0 + k * beat)
        if b >= 2:
            for k, m in enumerate(melody[b % 4]):
                if m is not None:
                    place(buf, piano(midi(m), 3.2) * 0.34, t0 + k * beat + 0.02)
    d1, d2 = int(0.19 * SR), int(0.37 * SR)   # 방 울림 조금
    wet = np.zeros_like(buf)
    wet[d1:] += buf[:-d1] * 0.28
    wet[d2:] += buf[:-d2] * 0.16
    return buf + wet


def air() -> np.ndarray:
    x = bandsweep(noise(1.6), 500, 1800, 0.6)
    t = np.arange(len(x)) / SR
    x *= np.sin(np.pi * t / t[-1]) ** 2
    buf = np.zeros(int(SR * 2.0))
    place(buf, x / (np.abs(x).max() + 1e-9) * 0.6, 0)
    place(buf, piano(midi(84), 1.8) * 0.18, 0.7)
    return buf


if __name__ == "__main__":
    save("sparkle.wav", sparkle(), 0.7)
    save("wipe.wav", wipe(), 0.7)
    save("bgm.wav", bgm(), 0.6)
    save("page.wav", page(), 0.6)
    save("shutter.wav", shutter(), 0.6)
    save("slide.wav", slide(), 0.5)
    save("bgm-elegant.wav", bgm_elegant(), 0.6)
    save("air.wav", air(), 0.45)
