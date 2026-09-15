from enum import StrEnum, auto


class EnvironmentChoice(StrEnum):
    TEST = auto()
    PROD = auto()
    LOCAL = auto()
