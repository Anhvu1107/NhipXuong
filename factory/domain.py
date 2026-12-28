"""All times are integer minutes from shift start. Intervals are half open."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9-]{0,11}$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Minutes = Annotated[int, Field(strict=True, gt=0, le=1440)]


class Record(BaseModel, extra="forbid", strict=True):
    pass


class Step(Record):
    name: Label
    times: dict[Code, Minutes] = Field(min_length=1, max_length=12)


class Job(Record):
    id: Code
    name: Label
    due: int = Field(gt=0, le=10080)
    release: int = Field(ge=0, le=10080, default=0)
    weight: int = Field(ge=1, le=5, default=1)
    steps: list[Step] = Field(min_length=1, max_length=10)


class Problem(Record):
    name: Label
    machines: dict[Code, Label] = Field(min_length=1, max_length=12)
    jobs: list[Job] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def check_jobs(self) -> Self:
        if len({j.id for j in self.jobs}) != len(self.jobs):
            raise ValueError("Trùng mã đơn hàng")
        steps = [s for j in self.jobs for s in j.steps]
        if len(steps) > 100:
            raise ValueError("Tối đa 100 công đoạn")
        if any(s.times.keys() - self.machines.keys() for s in steps):
            raise ValueError("Có công đoạn dùng máy chưa khai báo")
        return self


class Incident(Record):
    machine: Code
    at: int = Field(ge=0, le=200000)
    duration: Minutes

    @property
    def end(self) -> int:
        return self.at + self.duration


class Task(Record):
    job: Code
    index: int = Field(ge=0)
    machine: Code
    start: int = Field(ge=0)
    end: int = Field(gt=0)

    @property
    def key(self) -> tuple[str, int]:
        return self.job, self.index


class Metrics(Record):
    makespan: int
    late_jobs: int
    tardiness: int
    weighted: int
    changes: int
    cost: int


class Plan(Record):
    tasks: list[Task]
    metrics: Metrics


class Result(Record):
    baseline: Plan
    optimized: Plan
    status: Literal["OPTIMAL", "FEASIBLE", "FALLBACK"]
    lower_bound: int
    elapsed_ms: int
    budget_ms: int
