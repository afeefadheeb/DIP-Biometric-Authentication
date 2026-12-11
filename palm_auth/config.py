from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
PIPELINE_VERSION = "palmtrace-1.1"


@dataclass(frozen=True)
class Config:
    roi_size: int = 192
    max_image_side: int = 1600
    min_roi_side: int = 75
    min_blur_variance: float = 25.0
    min_exposure: float = 35.0
    max_exposure: float = 225.0
    max_clipped_fraction: float = 0.35
    line_weight: float = 0.5
    default_threshold: float = 0.944
    retention_days: int = 30

    def __post_init__(self):
        if self.roi_size != 192:
            raise ValueError("This pipeline version requires a 192-pixel ROI.")
        if not 0 <= self.line_weight <= 1 or not 0 <= self.default_threshold <= 1:
            raise ValueError("Weights and thresholds must be between zero and one.")
        if not 0 < self.min_exposure < self.max_exposure < 255:
            raise ValueError("Invalid exposure bounds.")
        if self.retention_days < 1 or self.min_blur_variance <= 0 or self.min_roi_side < 32:
            raise ValueError("Invalid quality or retention configuration.")
        if not 0 < self.max_clipped_fraction < 1 or self.max_image_side < 320:
            raise ValueError("Invalid image limits.")

    @property
    def fingerprint(self):
        return sha256(json.dumps({"version": PIPELINE_VERSION, **asdict(self)}, sort_keys=True).encode()).hexdigest()


def load_config(path=None):
    path = Path(path or ROOT / "config.json")
    return Config(**json.loads(path.read_text())) if path.exists() else Config()
