"""Synthetic batches for a small sheet-metal workshop."""

from random import Random

from .domain import Job, Problem, Step

MACHINES = {
    "C1": "Cắt laser 01",
    "C2": "Cắt laser 02",
    "U1": "Chấn CNC 01",
    "U2": "Chấn CNC 02",
    "H1": "Hàn MIG",
    "S1": "Sơn phủ",
}
NAMES = [
    "Vỏ tủ điện",
    "Khay cáp",
    "Khung máy",
    "Máng inox",
    "Cánh cửa",
    "Giá đỡ",
    "Ốp hông",
    "Hộp kỹ thuật",
    "Tấm chắn",
    "Bệ máy",
    "Nắp hộp",
    "Vách ngăn",
]


def sample(seed: int = 12, count: int = 8) -> Problem:
    rng = Random(seed)
    jobs = []
    for i in range(count):

        def pair(name: str, prefix: str):
            d = rng.randrange(25, 66, 5)
            return Step(
                name=name, times={prefix + "1": d, prefix + "2": d + rng.randrange(-10, 21, 5)}
            )

        steps = [pair("Cắt", "C"), pair("Chấn", "U")]
        if rng.random() < 0.65:
            steps.append(Step(name="Hàn", times={"H1": rng.randrange(20, 51, 5)}))
        if len(steps) == 2 or rng.random() < 0.7:
            steps.append(Step(name="Sơn", times={"S1": rng.randrange(15, 36, 5)}))
        due = rng.randrange(140, 140 + count * 30, 10)
        jobs.append(
            Job(
                id=f"DH-{101 + i}",
                name=NAMES[i % len(NAMES)],
                due=due,
                weight=rng.choice([1, 1, 2, 3]),
                steps=steps,
            )
        )
    return Problem(name=f"Xưởng cơ khí · Lô {seed:02d}", machines=MACHINES, jobs=jobs)
