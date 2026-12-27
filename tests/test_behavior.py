from astra.behavior import LINES, Shake, reaction


def test_shake_requires_two_fast_reversals():
    for vertical in [True, False]:
        shake = Shake(0, 0)
        for i, delta in enumerate([65, 60, -42, -45, 70]):
            x, y = (0, delta) if vertical else (delta, 0)
            assert shake.feed(i * 0.12, x, y) == (i == 4)


def test_drag_without_shaking():
    for points, dt in [
        ([10, -9, 7, -15] * 4, 0.02),
        (range(0, 750, 50), 0.04),
        ([55, -55, 55, -55], 1),
    ]:
        shake = Shake(0, 0)
        for i, x in enumerate(points):
            assert not shake.feed(i * dt, x, 0)


def test_reactions_change():
    for previous in LINES:
        mood, line = reaction(previous)
        assert mood != previous
        assert line in LINES[mood]
