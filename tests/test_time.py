"""Standalone checks for timeline time utilities."""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'FrameDeck'))
from fd_time import display, timecode, parse, ticks, zoom


def run():
    assert timecode(0, 24) == '0:00:00:00'
    assert timecode(24 * 3661 + 3, 24) == '1:01:01:03'
    assert timecode(-25, 24) == '-0:00:01:01'
    assert timecode(30, 29.97) == '0:00:01:00'
    assert parse('120', 24, 10) == 120
    assert parse('1:02:03:04', 24, 0) == ((3600+120+3)*24+4)
    assert parse('+10', 24, 40) == 50
    assert parse('-10', 24, 40) == 30
    assert parse('+0:01:00', 24, 40) == 64
    for bad in ('', 'abc', '0:60:00', '0:00:24', '1:2:3:4:5'):
        try:
            parse(bad, 24, 0)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    for lo, hi, width in ((0, 100, 800), (-40, 40, 300), (0, 24000, 900),
                          (2.2, 6.2, 500)):
        marks = list(ticks(lo, hi, width, 24))
        assert all(lo <= f <= hi and isinstance(f, int) for f, _, _ in marks)
        major = [f for f, big, label in marks if big and label]
        assert all((b-a)*width/(hi-lo) >= 70-1e-8 for a,b in zip(major, major[1:]))
        assert all(label == '' for _, big, label in marks if not big)
    assert display(25, 25) == '0:00:01:00' and display(25, 25, True) == '00025'
    assert display(-5, 25, True) == '-0005'
    # Both formats keep labels apart at every zoom level and frame labels name their frame.
    for span in (4, 10, 37, 150, 900, 20000, 1500000):
        for frames in (False, True):
            marks = list(ticks(0, span, 700, 25, frames, 82))
            major = [f for f, big, _ in marks if big]
            assert major and all((b-a)*700/span >= 82-1e-8 for a,b in zip(major, major[1:])), (span, frames)
            if frames:
                assert all(int(label) == f for f, big, label in marks if big)
    assert [f for f, big, _ in ticks(0, 101, 400, 25, True) if big] == [0, 25, 50, 75, 100]
    for fps in (24, 25, 30, 60):
        labels = {f for f, big, _ in ticks(0, 151, 950, fps) if big}
        assert set(range(0, 151, fps)) <= labels, fps
    assert list(ticks(1, 1, 100, 24)) == []
    a,b = zoom(0, 100, 25, 2, 0, 200)
    assert (a,b) == (12.5, 62.5)
    assert zoom(0, 100, 0, 100, 0, 200) == (0, 4)
    assert zoom(0, 100, 90, .1, 0, 200) == (0, 200)
    a,b = zoom(100, 200, 200, 2, 0, 200)
    assert math.isclose(b, 200) and math.isclose(b-a, 50)
    for args in ((0, 1, 0, 0, 0, 10), (0, 1, 0, 1, 10, 0)):
        try:
            zoom(*args)
        except ValueError:
            pass
        else:
            raise AssertionError(args)
    print('Time tests passed')


if __name__ == '__main__':
    run()
