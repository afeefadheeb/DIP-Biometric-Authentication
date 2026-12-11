from time import perf_counter
from uuid import uuid4
from .pipeline import InvalidImage
from .features import aggregate, compare
from .storage import now, validate_id


class AuthService:
    def __init__(self, pipeline, vault, threshold=None):
        self.pipeline, self.vault = pipeline, vault
        self.threshold = pipeline.config.default_threshold if threshold is None else threshold

    def enroll(self, user_id, hand, images, consent, mirrored=False):
        validate_id(user_id)
        if not consent:
            raise ValueError("Explicit participant consent is required before enrollment.")
        if hand not in {"Left", "Right"}:
            raise ValueError("Select a consistent left or right hand.")
        if not 3 <= len(images) <= 10:
            raise ValueError("Provide 3-10 distinct images of the same palm.")
        if self.vault.get(user_id):
            raise ValueError("That user ID is already enrolled. Choose another ID or delete the old enrollment.")
        processed = []
        for index, image in enumerate(images, 1):
            try:
                processed.append(self.pipeline.process(image, hand, mirrored))
            except InvalidImage as exc:
                raise InvalidImage(f"Enrollment sample {index}: {exc}") from exc
        digests = [p.digest for p in processed]
        if len(set(digests)) != len(digests):
            raise ValueError("Duplicate enrollment samples detected. Capture separate images.")
        template = aggregate([p.features for p in processed])
        self.vault.enroll(user_id, hand, len(processed), template, digests, self.pipeline.fingerprint)
        return processed

    def verify(self, user_id, image, mirrored=False):
        start = perf_counter()
        result = dict(attempt_id=str(uuid4()), user_id=user_id[:32], timestamp=now(), score=None,
                      threshold=self.threshold, outcome="Authentication Failed", reason="", duration_ms=0.0)
        processed = None
        try:
            validate_id(user_id)
            enrolled = self.vault.get(user_id)
            if enrolled is None:
                result["reason"] = "Unknown user ID. Enroll this participant first."
            elif enrolled["pipeline"] != self.pipeline.fingerprint:
                result["reason"] = "Template uses another pipeline configuration. Re-enrollment is required."
            else:
                processed = self.pipeline.process(image, enrolled["hand"], mirrored)
                result["quality_warnings"] = processed.warnings
                if processed.digest in enrolled["digests"]:
                    raise InvalidImage("This is an enrollment image. Capture a fresh verification sample.")
                scores = compare(processed.features, enrolled["template"], self.pipeline.config.line_weight)
                result.update(score=scores["fusion"], scores=scores)
                accepted = result["score"] >= self.threshold
                result["outcome"] = "Authentication Successful" if accepted else "Authentication Failed"
                result["reason"] = "Similarity meets the threshold." if accepted else "Similarity is below the threshold."
        except InvalidImage as exc:
            result.update(outcome="Invalid Image", reason=str(exc))
        except ValueError as exc:
            result["reason"] = str(exc)
        result["duration_ms"] = round((perf_counter()-start)*1000, 2)
        self.vault.log(result)
        return result, processed
