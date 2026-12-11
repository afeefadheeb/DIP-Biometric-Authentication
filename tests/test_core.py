from dataclasses import replace
from io import BytesIO
import json
import sqlite3
import cv2
import numpy as np
import pytest
from PIL import Image
from palm_auth.config import Config
from palm_auth.pipeline import Pipeline, InvalidImage, decode, align
from palm_auth.features import extract, aggregate, compare
from palm_auth.storage import Vault
from palm_auth.service import AuthService
from palm_auth.evaluation import metrics, calibrate
from scripts.evaluate import read_manifest


def encode(rgb, fmt="PNG"):
    stream = BytesIO()
    Image.fromarray(rgb).save(stream,format=fmt)
    return stream.getvalue()


def texture(seed=1, size=640):
    rng = np.random.default_rng(seed)
    image = np.clip(rng.normal(160,12,(size,size)),0,255).astype(np.uint8)
    for i in range(12):
        start = tuple(rng.integers(50,size-50,2).tolist())
        end = tuple(rng.integers(50,size-50,2).tolist())
        cv2.line(image,start,end,int(rng.integers(55,115)),2)
    return np.repeat(image[:,:,None],3,axis=2)


def landmarks():
    return np.float32([[320,520],[390,455],[440,395],[485,340],[510,290],
       [410,270],[420,200],[425,135],[430,75],
       [345,250],[345,170],[345,100],[345,40],
       [280,265],[275,190],[270,125],[265,70],
       [215,290],[200,235],[190,180],[180,130]])


class StubDetector:
    """Geometry fixture only. It does NOT test actual hand detection or accuracy."""
    model_digest = "test-fixture-not-a-real-detector"
    def detect(self, rgb):
        return landmarks()

    def close(self):
        pass


@pytest.fixture
def pipeline():
    return Pipeline(detector=StubDetector())


@pytest.fixture
def vault(tmp_path):
    return Vault(tmp_path / "vault.sqlite3","test-password-1234")


def test_decode_rejects_wrong_format_corruption_and_small_images():
    for data in [b"broken",encode(np.zeros((200,200,3),np.uint8),"BMP"),encode(np.zeros((40,40,3),np.uint8))]:
        with pytest.raises(InvalidImage):
            decode(data)


def test_decode_corrects_mirror():
    image = texture()
    assert np.array_equal(decode(encode(image[:,::-1]),True),image)


def test_pipeline_stages_and_descriptor_dimensions(pipeline):
    sample = pipeline.process(encode(texture()),"Right")
    assert len(sample.stages) == 10
    assert sample.features["lines"].shape == (576,)
    assert sample.features["lbp"].shape == (3776,)
    for vector in sample.features.values():
        assert np.isfinite(vector).all()
        assert np.linalg.norm(vector) == pytest.approx(1,abs=1e-6)


def test_alignment_translation_and_rotation_consistency():
    original = texture()
    expected = align(original,landmarks(),Config())[0]
    # Rotate about the palm, using extra canvas so no fingertip is clipped.
    matrix = cv2.getRotationMatrix2D((320,320),12,1)
    matrix[:,2] += 60
    rotated = cv2.warpAffine(original,matrix,(760,760))
    points = cv2.transform(landmarks()[None],matrix)[0]
    actual = align(rotated,points,Config())[0]
    # Two interpolations introduce small differences; orientation/ROI must stay fixed.
    assert np.mean(np.abs(expected.astype(float)-actual)) < 8


def test_wrong_hand_and_blur_rejected(pipeline):
    with pytest.raises(InvalidImage,match="expected left"):
        pipeline.process(encode(texture()),"Left")
    with pytest.raises(InvalidImage,match="blurred"):
        pipeline.process(encode(np.full((640,640,3),150,np.uint8)))


def test_marginal_exposure_warns_but_extreme_exposure_rejected():
    pipe = Pipeline(replace(Config(),min_exposure=200),StubDetector())
    assert any("exposure" in message for message in pipe.process(encode(texture())).warnings)
    with pytest.raises(InvalidImage,match="too dark or washed out"):
        pipe.process(encode(np.full((640,640,3),255,np.uint8)))


def test_soft_photo_warns_without_blocking():
    pipe = Pipeline(replace(Config(),min_blur_variance=100000),StubDetector())
    sample = pipe.process(encode(texture()))
    assert any("softer detail" in message for message in sample.warnings)
    assert np.isfinite(sample.features["lines"]).all()


def test_local_storage_reopens_without_password_preserves_legacy(tmp_path,pipeline):
    legacy = Vault(tmp_path / "palmtrace.sqlite3", "legacy-password-123")
    AuthService(pipeline,legacy).enroll("OLD1","Right",[encode(texture(i)) for i in range(3)],True)
    before = legacy.path.read_bytes()
    local = Vault.open_local(tmp_path)
    assert local.users() == []
    AuthService(pipeline,local).enroll("NEW1","Right",[encode(texture(i)) for i in range(3)],True)
    reopened = Vault.open_local(tmp_path)
    assert reopened.get("NEW1")["hand"] == "Right"
    assert legacy.path.read_bytes() == before
    key_path = tmp_path / "local-vault.key"
    key_path.unlink()
    with pytest.raises(ValueError,match="key is missing"):
        Vault.open_local(tmp_path)
    assert not key_path.exists()


def test_no_palm_with_real_detector():
    # Offline integration with downloaded model; no participant data required.
    from palm_auth.config import ROOT
    if not (ROOT / "models" / "hand_landmarker.task").exists():
        pytest.skip("Run scripts/setup.py to enable real-detector integration.")
    pipe = Pipeline()
    try:
        with pytest.raises(InvalidImage,match="exactly one"):
            pipe.process(encode(np.full((480,640,3),150,np.uint8)))
    finally:
        pipe.detector.close()


def test_matching_self_similarity_and_fusion():
    feat,_ = extract(cv2.cvtColor(cv2.resize(texture(),(192,192)),cv2.COLOR_RGB2GRAY))
    template = aggregate([feat,feat,feat])
    result = compare(feat,template,.25)
    assert result["fusion"] == pytest.approx(1,abs=1e-6)
    with pytest.raises(ValueError):
        aggregate([feat,feat])


def test_enroll_consent_duplicates_atomic_failure(pipeline,vault):
    service = AuthService(pipeline,vault)
    samples = [encode(texture(i)) for i in range(3)]
    with pytest.raises(ValueError,match="consent"):
        service.enroll("P001","Right",samples,False)
    with pytest.raises(ValueError,match="Duplicate"):
        service.enroll("P001","Right",[samples[0]]*3,True)
    with pytest.raises(InvalidImage):
        service.enroll("P001","Right",samples[:2]+[b'bad'],True)
    assert vault.users() == []
    service.enroll("P001","Right",samples,True)
    with pytest.raises(ValueError,match="already"):
        service.enroll("P001","Right",samples,True)


def test_encrypted_storage_unlock_replay_audit_delete(pipeline,vault):
    service = AuthService(pipeline,vault)
    samples = [encode(texture(i)) for i in range(3)]
    service.enroll("P001","Right",samples,True)
    with sqlite3.connect(vault.path) as db:
        ciphertext = db.execute("SELECT template FROM users").fetchone()[0]
        assert b'features' not in ciphertext and b'lines' not in ciphertext
    with pytest.raises(ValueError,match="password"):
        Vault(vault.path,"incorrect-password")
    reopened = Vault(vault.path,"test-password-1234")
    assert reopened.get("P001")["hand"] == "Right"
    result,_ = service.verify("P001",samples[0])
    assert result["outcome"] == "Invalid Image"
    assert result["score"] is None
    result,_ = service.verify("P999",samples[0])
    assert "Unknown" in result["reason"]
    assert len(vault.history()) == 2
    vault.delete("P001")
    assert vault.get("P001") is None
    assert len(vault.history()) == 1


def test_verify_accept_reject_and_corrupted_template(pipeline,vault):
    samples = [encode(texture(i)) for i in range(3)]
    service = AuthService(pipeline,vault,threshold=0)
    service.enroll("P001","Right",samples,True)
    result,_ = service.verify("P001",encode(texture(20)))
    assert result["outcome"] == "Authentication Successful"
    service.threshold = 1.01
    result,_ = service.verify("P001",encode(texture(20)))
    assert result["outcome"] == "Authentication Failed"
    assert 0 <= result["score"] <= 1
    with vault.connection() as db:
        db.execute("UPDATE users SET template=?",(b"corrupted",))
    result,_ = service.verify("P001",encode(texture(20)))
    assert "damaged" in result["reason"] and result["score"] is None


def test_metrics_zero_denominators_and_invalid_policy():
    empty = metrics([],"fusion",.7)
    assert empty["FAR"] is None and empty["FRR"] is None and empty["accuracy"] is None
    rows = [{"genuine":True,"fusion":.9,"duration_ms":10},
            {"genuine":True,"fusion":None,"duration_ms":20},
            {"genuine":False,"fusion":.8,"duration_ms":30},
            {"genuine":False,"fusion":.2,"duration_ms":40}]
    result = metrics(rows,"fusion",.8)
    assert result["FAR"] == .5 and result["FRR"] == 0
    assert result["end_to_end_genuine_reject_rate"] == .5
    assert result["failure_to_acquire"] == .25
    assert result["confusion_matrix"] == dict(true_accept=1,false_reject=0,false_accept=1,true_reject=1)


def test_calibration_boundary_and_missing_class():
    rows = [{"genuine":True,"fusion":.9,"duration_ms":1},{"genuine":False,"fusion":.5,"duration_ms":1}]
    chosen,_ = calibrate(rows,"fusion")
    assert .5 < chosen["threshold"] <= .9
    assert chosen["FAR"] == chosen["FRR"] == 0
    with pytest.raises(ValueError,match="genuine and impostor"):
        calibrate(rows[:1],"fusion")
    tied = [{"genuine":True,"fusion":1.,"duration_ms":1},{"genuine":False,"fusion":1.,"duration_ms":1}]
    chosen,_ = calibrate(tied,"fusion")
    assert chosen["threshold"] > 1 and chosen["FAR"] == 0


def test_manifest_rejects_content_leakage(tmp_path):
    image = encode(texture())
    (tmp_path / "one.png").write_bytes(image)
    (tmp_path / "two.png").write_bytes(image)
    path = tmp_path / "manifest.csv"
    path.write_text("user_id,hand,split,path,consent,mirrored\nP001,Right,enroll,one.png,yes,false\nP001,Right,test,two.png,yes,false\n")
    with pytest.raises(ValueError,match="Duplicate"):
        read_manifest(path)


def test_retention_deletes_expired_data(pipeline,vault):
    service = AuthService(pipeline,vault)
    service.enroll("P001","Right",[encode(texture(i)) for i in range(3)],True)
    service.verify("P001",encode(texture(4)))
    with vault.connection() as db:
        db.execute("UPDATE users SET created_at='2000-01-01T00:00:00+00:00'")
    vault.purge_expired(30)
    assert vault.users() == [] and vault.history() == []


def test_evaluation_runner_full_protocol(tmp_path,pipeline,monkeypatch):
    import scripts.evaluate as runner
    monkeypatch.setattr(runner,"Pipeline",lambda config:pipeline)
    lines = ["user_id,hand,split,path,consent,mirrored"]
    for person in range(2):
        for index,split in enumerate(["enroll"]*3+["validation"]+["test"]*2):
            name = f"p{person}_{index}.png"
            (tmp_path/name).write_bytes(encode(texture(person*10+index)))
            lines.append(f"P00{person+1},Right,{split},{name},yes,false")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("\n".join(lines))
    out = tmp_path / "evaluation"
    runner.run(manifest,out)
    result = json.loads((out/"results.json").read_text())
    calibrated = json.loads((out/"calibration.json").read_text())
    assert result["participants"] == 2
    assert result["test"]["fusion"]["genuine_trials"] == 4
    assert result["test"]["fusion"]["impostor_trials"] == 4
    assert result["test"]["fusion"]["threshold"] == calibrated["methods"]["fusion"]["threshold"]
    assert (out / "evaluation.png").exists()
