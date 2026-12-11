from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from threading import Lock
import warnings
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from .config import Config, ROOT
from .features import extract


class InvalidImage(ValueError):
    pass


@dataclass
class Processed:
    features: dict
    stages: dict
    quality: dict
    hand: str
    digest: str
    warnings: list[str] = field(default_factory=list)


def decode(data, mirrored=False):
    if not data or len(data) > 12*1024*1024:
        raise InvalidImage("Use a JPG or PNG image smaller than 12 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as source:
                if source.format not in {"JPEG", "PNG"}:
                    raise InvalidImage("Only genuine JPG/JPEG and PNG files are supported.")
                if source.width*source.height > 24_000_000:
                    raise InvalidImage("Image exceeds 24 megapixels. Resize it before uploading.")
                source = ImageOps.exif_transpose(source)
                if source.mode in {"RGBA", "LA"} or "transparency" in source.info:
                    rgba = source.convert("RGBA")
                    bg = Image.new("RGBA", rgba.size, "white")
                    source = Image.alpha_composite(bg, rgba)
                rgb = np.array(source.convert("RGB"))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise InvalidImage("The image is corrupt or cannot be decoded safely.") from exc
    if min(rgb.shape[:2]) < 160:
        raise InvalidImage("Image is too small. Use at least 160 pixels on each side.")
    return np.ascontiguousarray(rgb[:, ::-1] if mirrored else rgb)


class HandDetector:
    def __init__(self, model_path=None):
        import mediapipe as mp
        self.mp = mp
        path = Path(model_path or ROOT / "models" / "hand_landmarker.task")
        if not path.exists():
            raise RuntimeError("Hand model missing. Run: python scripts/setup.py")
        # Load as bytes: MediaPipe can fail to open Windows paths with non-English characters.
        model = path.read_bytes()
        self.model_digest = sha256(model).hexdigest()
        self.lock = Lock()
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=model),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_hands=2, min_hand_detection_confidence=0.6, min_hand_presence_confidence=0.6)
        self.detector = mp.tasks.vision.HandLandmarker.create_from_options(options)

    def detect(self, rgb):
        with self.lock:
            result = self.detector.detect(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb))
        if len(result.hand_landmarks) != 1:
            raise InvalidImage("Show exactly one open palm, with the full wrist and fingertips visible.")
        h, w = rgb.shape[:2]
        points = np.array([[p.x*w, p.y*h] for p in result.hand_landmarks[0]], dtype=np.float32)
        return points

    def close(self):
        self.detector.close()


def align(rgb, points, config):
    h, w = rgb.shape[:2]
    if points.shape != (21, 2) or not np.isfinite(points).all():
        raise InvalidImage("Hand landmarks could not be estimated reliably.")
    if (points[:,0] < 2).any() or (points[:,0] > w-3).any() or (points[:,1] < 2).any() or (points[:,1] > h-3).any():
        raise InvalidImage("The hand is cut off. Include all fingers and the wrist.")
    wrist, index, pinky = points[[0, 5, 17]]
    top = (index+pinky)/2
    up = top-wrist
    length = float(np.linalg.norm(up))
    span = float(np.linalg.norm(pinky-index))
    if min(length*0.64, span*0.72) < config.min_roi_side:
        raise InvalidImage("Palm is too far away. Move closer while keeping all fingertips visible.")
    if not 0.65 < length/span < 2.1:
        raise InvalidImage("Palm is strongly tilted. Hold it flat toward the camera.")
    if sum(np.linalg.norm(points[tip]-wrist) > 1.25*np.linalg.norm(points[base]-wrist)
           for tip, base in [(8,5),(12,9),(16,13),(20,17)]) < 3:
        raise InvalidImage("Open the palm and extend your fingers.")
    # Palm-facing, unmirrored geometry; never rely on ambiguous selfie handedness labels.
    a, b = index-wrist, pinky-wrist
    hand = "Right" if float(a[0]*b[1]-a[1]*b[0]) < 0 else "Left"
    up /= length
    right = np.array([-up[1], up[0]], dtype=np.float32)
    if np.dot(right, pinky-index) < 0:
        right = -right
    center = wrist + (top-wrist)*0.58
    hw, hh = span*0.36, length*0.32
    corners = np.array([center-right*hw+up*hh, center+right*hw+up*hh,
                        center+right*hw-up*hh, center-right*hw-up*hh], dtype=np.float32)
    if (corners[:,0] < 0).any() or (corners[:,0] >= w).any() or (corners[:,1] < 0).any() or (corners[:,1] >= h).any():
        raise InvalidImage("Palm ROI falls outside the image. Reposition the hand.")
    size = config.roi_size
    transform = cv2.getPerspectiveTransform(corners, np.float32([[0,0],[size-1,0],[size-1,size-1],[0,size-1]]))
    mask = np.zeros((h,w), np.uint8)
    # A single wrist point makes a triangular hull that wrongly cuts into the palm.
    # Estimate the two wrist edges from the measured knuckle span.
    palm_boundary = np.vstack([points[[1,2,5,9,13,17]], wrist-right*span*0.34, wrist+right*span*0.34])
    hull = cv2.convexHull(palm_boundary.astype(np.int32))
    cv2.fillConvexPoly(mask, hull, 255)
    roi_mask = cv2.warpPerspective(mask, transform, (size,size), flags=cv2.INTER_NEAREST)
    if np.mean(roi_mask > 0) < 0.93:
        raise InvalidImage("Palm crop is unreliable. Keep the palm flat and fingers gently apart.")
    roi = cv2.warpPerspective(rgb, transform, (size,size), flags=cv2.INTER_LINEAR)
    overlay = rgb.copy()
    for p in points:
        cv2.circle(overlay, tuple(p.astype(int)), 4, (24,190,163), -1)
    cv2.polylines(overlay, [corners.astype(np.int32)], True, (255,176,65), 3)
    return roi, hand, overlay, mask


class Pipeline:
    def __init__(self, config=None, detector=None):
        self.config = config or Config()
        self.detector = detector or HandDetector()

    @property
    def fingerprint(self):
        return sha256((self.config.fingerprint + self.detector.model_digest).encode()).hexdigest()

    def process(self, data, expected_hand=None, mirrored=False):
        rgb = decode(data, mirrored)
        digest = sha256(str(rgb.shape).encode() + rgb.tobytes()).hexdigest()
        scale = min(1, self.config.max_image_side/max(rgb.shape[:2]))
        if scale < 1:
            rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        points = self.detector.detect(rgb)
        roi, hand, overlay, mask = align(rgb, points, self.config)
        if expected_hand is not None and hand != expected_hand:
            raise InvalidImage(f"Detected {hand.lower()} palm; expected {expected_hand.lower()}. Check the mirrored-image setting.")
        gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        exposure = float(gray.mean())
        clipped = float(np.mean((gray < 8) | (gray > 247)))
        quality_warnings = []
        if exposure < 8 or exposure > 247 or clipped > 0.95:
            raise InvalidImage("Palm is too dark or washed out to extract detail. Try a different photo.")
        if blur < 1.0 or float(gray.std()) < 2.0:
            raise InvalidImage("Palm is severely blurred or has no usable detail. Try a clearer photo.")
        if blur < self.config.min_blur_variance:
            quality_warnings.append("Photo accepted with softer detail. A sharper capture may improve matching.")
        if not self.config.min_exposure <= exposure <= self.config.max_exposure or clipped > self.config.max_clipped_fraction:
            quality_warnings.append("Photo accepted with uneven exposure. More even light may improve matching.")
        denoised = cv2.GaussianBlur(gray, (3,3), 0.7)
        enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(denoised)
        lo, hi = np.percentile(enhanced, [1,99])
        if hi-lo < 2:
            raise InvalidImage("No usable palm contrast remains. Try a different photo.")
        if hi-lo < 12:
            quality_warnings.append("Photo accepted with low contrast; matching may be less reliable.")
        normalized = np.clip((enhanced.astype(np.float32)-lo)*255/(hi-lo), 0,255).astype(np.uint8)
        try:
            features, feature_stages = extract(normalized)
        except ValueError as exc:
            raise InvalidImage(str(exc)) from exc
        stages = {"Input image": rgb, "Landmarks & palm ROI": overlay, "Palm hull mask": mask,
                  "Aligned palm": roi, "Grayscale": gray, "Denoised": denoised,
                  "CLAHE contrast": enhanced, "Normalized": normalized, **feature_stages}
        return Processed(features, stages, {"Sharpness (Laplacian variance)":round(blur,2),
                         "Mean exposure (0-255)":round(exposure,2), "Clipped pixels (%)":round(clipped*100,2)}, hand, digest, quality_warnings)
