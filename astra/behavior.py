"""Astra's lines and motion gestures, independent of the UI."""

from collections import deque
from random import choice


LINES = {
    "happy": ("嗯，再摸一下也可以。", "今天也有好好努力呢。", "這顆星星送你。"),
    "shy": ("我才沒有在等你。", "被發現了……", "龍角不能一直摸啦。"),
    "curious": ("嗯？你叫我嗎？", "下一步要做什麼？", "這個游標……能吃嗎？"),
    "nervous": ("等一下，你又要抓我了嗎？", "剛剛差點踩到尾巴。"),
    "angry": ("不可以戳龍角！", "哼。要哄三秒才好。"),
    "sleepy": ("再讓我睡五分鐘……", "我只是閉著眼睛思考。"),
    "resigned": ("……我有在聽。", "你這樣我很難裝睡。"),
    "surprised": ("欸！什麼時候來的？", "嚇我一跳，尾巴都捲起來了。"),
}
DIZZY = ("……桌面怎麼在轉？", "先、先讓我站穩。", "我看到兩個你了……")


def reaction(previous):
    mood = choice([name for name in LINES if name != previous])
    return mood, choice(LINES[mood])


class Shake:
    """Count distinct excursions, ignoring jitter, slow turns and long straight drags."""

    def __init__(self, x, y):
        self.points = deque()
        self.origin = (x, y)

    def feed(self, now, x, y):
        if not self.points:
            self.points.append((now, *self.origin))
        self.points.append((now, x, y))
        while self.points[0][0] < now - 0.85:
            self.points.popleft()

        for axis in (1, 2):
            extreme = self.points[0][axis]
            direction = turns = 0
            for point in self.points:
                change = point[axis] - extreme
                if direction * change > 0:
                    extreme = point[axis]
                elif abs(change) >= 38:
                    if direction:
                        turns += 1
                    direction = 1 if change > 0 else -1
                    extreme = point[axis]
                    if turns >= 2:
                        return True
        return False
