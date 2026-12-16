from enum import Enum
from dataclasses import dataclass


class HealthLevel(str, Enum):
    OK = "ok"
    WARN = "warn"
    ERROR = "error"
    INFO = "info"


@dataclass
class MonitorState:
    level: HealthLevel
    short_label: str
    detail: str
