"""Frame-based timeline utilities. Timecode uses non-drop nominal frame counts."""

import math
import re


def _rate(fps):
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("fps must be positive and finite")
    return max(1, int(math.floor(fps + 0.5)))


def timecode(frame, fps):
    """Format an integer frame as signed hours:minutes:seconds:frames."""
    rate = _rate(fps)
    frame = int(frame)
    seconds, ff = divmod(abs(frame), rate)
    minutes, ss = divmod(seconds, 60)
    hh, mm = divmod(minutes, 60)
    return '{}{}:{:02d}:{:02d}:{:02d}'.format('-' if frame < 0 else '', hh, mm, ss, ff)


def display(frame, fps, frames=False):
    """Format a frame for the panel: 00025 in frame mode, otherwise timecode."""
    return '{:05d}'.format(int(frame)) if frames else timecode(frame, fps)


def parse(text, fps, now):
    """Parse frames or timecode. A leading sign makes the value relative to now."""
    rate = _rate(fps)
    text = str(text).strip()
    relative = text[:1] in ('+', '-')
    sign = -1 if text.startswith('-') else 1
    if relative:
        text = text[1:].strip()
    if not text or not re.fullmatch(r'\d+(?::\d+){0,3}', text):
        raise ValueError("Invalid frame or timecode")
    parts = [int(v) for v in text.split(':')]
    if len(parts) == 1:
        value = parts[0]
    else:
        ff = parts[-1]
        if ff >= rate or any(v >= 60 for v in parts[-3:-1]):
            raise ValueError("Timecode component out of range")
        value = ff + rate * sum(v * (60 ** i) for i, v in enumerate(reversed(parts[:-1])))
    return int(now) + sign * value if relative else value


def _label(frame, rate, step):
    if step < rate:
        sec, ff = divmod(abs(frame), rate)
        return '{}{}:{:02d}f'.format('-' if frame < 0 else '', sec, ff)
    sec = abs(frame) // rate
    if sec < 60:
        return '{}{:02d}s'.format('-' if frame < 0 else '', sec)
    mins, sec = divmod(sec, 60)
    if mins < 60:
        return '{}{}:{:02d}'.format('-' if frame < 0 else '', mins, sec)
    hours, mins = divmod(mins, 60)
    return '{}{}:{:02d}:{:02d}'.format('-' if frame < 0 else '', hours, mins, sec)


def _frame_steps(needed):
    """Return the smallest 1-2-5-10-25-50-100... step of at least needed frames."""
    base = 1
    while True:
        for n in (1, 2, 5) if base == 1 else (1, 2.5, 5):
            if n * base >= needed:
                return int(n * base)
        base *= 10


def ticks(lo, hi, width, fps, frames=False, gap=70):
    """Yield visible (frame, major, label) ticks. Minor ticks have empty labels.

    gap is the minimum distance between labels in pixels.
    """
    rate = _rate(fps)
    if not all(math.isfinite(v) for v in (lo, hi, width)) or hi <= lo or width <= 0:
        return
    pixels = width / (hi - lo)
    # Steps below a second divide it evenly, so every whole second has a label.
    candidates = sorted(set([n for n in range(1, rate) if rate % n == 0]
                            + [rate * n for n in (1, 2, 5, 10, 15, 30, 60, 120,
                                                  300, 600, 900, 1800, 3600, 7200,
                                                  18000, 36000, 86400)]))
    needed = gap / pixels
    if frames:
        major = _frame_steps(needed)
    else:
        major = next((n for n in candidates if n >= needed), None)
    if major is None:
        major = int(math.ceil(needed / (rate * 86400))) * rate * 86400
    # Choose a divisor so major ticks always coincide with minor ticks.
    divisors = [n for n in range(1, int(math.sqrt(major)) + 1) if major % n == 0]
    divisors += [major // n for n in divisors]
    minor = min((n for n in divisors if n * pixels >= 8), default=major)
    start = math.ceil(lo / minor) * minor
    end = math.floor(hi)
    for frame in range(start, end + 1, minor):
        is_major = frame % major == 0
        label = ''
        if is_major:
            label = display(frame, fps, True) if frames else _label(frame, rate, major)
        yield frame, is_major, label


def zoom(lo, hi, anchor, factor, minimum, maximum):
    """Scale a frame interval about anchor, constrained to [minimum, maximum]."""
    if not all(math.isfinite(v) for v in (lo, hi, anchor, factor, minimum, maximum)):
        raise ValueError("Zoom arguments must be finite")
    if factor <= 0 or maximum <= minimum or hi <= lo:
        raise ValueError("Invalid zoom interval or factor")
    span = hi - lo
    total = maximum - minimum
    fraction = min(1.0, max(0.0, (anchor - lo) / span))
    new_span = min(total, max(min(4.0, total), span / factor))
    pivot = lo + fraction * span
    left = min(maximum - new_span, max(minimum, pivot - fraction * new_span))
    return left, left + new_span
