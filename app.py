"""PalmTrace classroom application. Run: python -m streamlit run app.py"""
import json
import math
import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st
from palm_auth.config import ROOT, load_config
from palm_auth.pipeline import Pipeline, InvalidImage
from palm_auth.storage import Vault
from palm_auth.service import AuthService

st.set_page_config(page_title="PalmTrace | Biometric Lab", page_icon="✋", layout="wide")
st.markdown("""<style>
.block-container{max-width:1260px;padding-top:4.3rem;padding-bottom:3rem}
h1,h2,h3{letter-spacing:-.035em} h1{font-size:2.65rem!important}
[data-testid="stSidebar"]{border-right:1px solid #dce5e8}
[data-testid="stMetric"]{background:white;border:1px solid #dfe7e9;border-radius:14px;padding:18px}
[data-testid="stMetricLabel"]{color:#62747c;font-size:.8rem}
.eyebrow{color:#147d70;font-size:.72rem;font-weight:750;letter-spacing:.18em;margin-bottom:12px}
.hero{background:#133b3b;border-radius:20px;padding:32px 36px;color:#fff;margin:14px 0 25px}
.hero h2{color:#fff;font-size:2rem;margin:0 0 10px}
.hero p{color:#c2dbd6;max-width:760px;font-size:1rem;line-height:1.7}
.pill{display:inline-block;padding:5px 11px;background:#e4f1ed;color:#14695e;border-radius:20px;font-size:.72rem;font-weight:650}
.step{background:white;border:1px solid #dfe7e9;border-radius:14px;padding:22px;min-height:170px}
.step b{color:#147d70;font-size:.75rem;letter-spacing:.1em}.step h3{margin-top:12px;font-size:1.15rem}
.step p{font-size:.88rem;color:#63757d;line-height:1.6}
[data-testid="stButton"] button{border-radius:9px}
</style>""", unsafe_allow_html=True)


def header(title, caption):
    st.markdown('<div class="eyebrow">PALMTRACE / BIOMETRIC LAB</div>', unsafe_allow_html=True)
    st.title(title)
    st.caption(caption)


def clear_session():
    for key in list(st.session_state):
        del st.session_state[key]


def show_stages(sample):
    st.caption(f"Detected palm: {sample.hand} · Images are held in this session only.")
    for message in sample.warnings:
        st.warning(message)
    quality_columns = st.columns(3)
    for col, (label,value) in zip(quality_columns,sample.quality.items()):
        col.metric(label,value)
    stages = list(sample.stages.items())
    for offset in range(0,len(stages),3):
        for col,(label,image) in zip(st.columns(3),stages[offset:offset+3]):
            col.image(image,caption=label,width="stretch",clamp=True)


def guidance():
    st.info("Show one open palm facing the camera. Include the wrist and all fingertips. "
            "Use a plain background, soft light, and the same physical hand for every sample.")
    st.caption("Use fresh captures, not crops of the same photo. If the saved image is mirrored, enable the mirror correction. "
               "The preview alone may be mirrored by your camera; inspect the saved image.")


@st.cache_resource
def get_pipeline(config):
    return Pipeline(config)


def get_threshold(pipeline):
    path = ROOT / "private" / "calibration.json"
    if not path.exists():
        return pipeline.config.default_threshold, False, "Exploratory threshold. Calibrate on independent validation captures before reporting accuracy."
    try:
        data = json.loads(path.read_text())
        threshold = float(data["methods"]["fusion"]["threshold"])
        if data["pipeline"] != pipeline.fingerprint or data["source"] != "validation-only":
            raise ValueError("Calibration does not match the active pipeline.")
        if not math.isfinite(threshold) or not 0 <= threshold <= 1.000000000000001:
            raise ValueError("Invalid calibration threshold.")
        return threshold, True, "Threshold fitted on validation only. Final test samples do not select it."
    except (OSError,ValueError,KeyError,TypeError) as exc:
        return pipeline.config.default_threshold, False, f"Calibration unavailable: {exc} Using an exploratory threshold."


with st.sidebar:
    st.markdown("## ✋ PalmTrace")
    st.caption("DIGITAL IMAGE PROCESSING · ICA 02")
    st.divider()
    page = st.radio("Workspace", ["Overview", "Enroll a palm", "Verify identity", "Processing lab", "Evaluation", "History & privacy"], label_visibility="collapsed")
    st.divider()
    st.markdown('<span class="pill">LOCAL PROCESSING</span>',unsafe_allow_html=True)
    st.caption("Educational prototype. No liveness detection. Not suitable for real access control.")
    st.caption("Local classroom mode · no password required.")
    if st.button("Clear images & results",width="stretch"):
        clear_session()
        st.rerun()

try:
    config = load_config()
except (ValueError, OSError) as exc:
    st.error(f"Configuration error: {exc}")
    st.stop()

try:
    # Replaces any old password-vault handle left in a hot-reloaded browser session.
    vault = Vault.open_local(ROOT / "private")
    st.session_state.pop("vault", None)
    vault.purge_expired(config.retention_days)
    users, history = vault.users(), vault.history()
    pipeline = get_pipeline(config)
except (OSError,RuntimeError,ValueError,sqlite3.Error) as exc:
    st.error(f"Workspace could not start: {exc}")
    st.code("python scripts/setup.py")
    st.stop()
threshold, calibrated, calibration_message = get_threshold(pipeline)
service = AuthService(pipeline,vault,threshold)

if page == "Overview":
    header("Your biometric workspace", "Enrollment, image processing and evidence in one place.")
    st.markdown('<div class="hero"><h2>A decision you can inspect.</h2><p>PalmTrace turns each palm capture into two numerical descriptors. '
                'Explore the processing stages and validate the matching threshold with independent samples.</p></div>',unsafe_allow_html=True)
    a,b,c,d = st.columns(4)
    a.metric("Enrolled participants",len(users))
    b.metric("Recent verification attempts",len(history))
    c.metric("Fusion threshold",f"{threshold:.4f}")
    d.metric("Feature approaches","2 + fusion")
    st.write("")
    (st.success if calibrated else st.warning)(calibration_message)
    st.caption("Phone photos with softer detail are accepted with a quality note. Only images without usable palm detail are rejected.")
    for col,number,title,body in zip(st.columns(3),["01 / ENROLL","02 / VERIFY","03 / EVALUATE"],
            ["Create a palm template","Test a claimed identity","Measure what works"],
            ["Record consent and process at least three separate captures of the same palm.",
             "Submit a fresh image. Inspect similarity, the threshold and the authentication outcome.",
             "Freeze a validation threshold, compare both methods, and report independent test results."]):
        col.markdown(f'<div class="step"><b>{number}</b><h3>{title}</h3><p>{body}</p></div>',unsafe_allow_html=True)
    st.write("")
    st.subheader("Recent activity")
    if history:
        st.dataframe(pd.DataFrame(history[:5])[["timestamp","user_id","outcome","score"]],hide_index=True,width="stretch")
    else:
        st.info("No attempts yet. Start with ‘Enroll a palm’, then verify with a new capture.")

elif page == "Enroll a palm":
    header("Enroll a palm", "Build one encrypted template from 3-10 independent captures.")
    guidance()
    a,b = st.columns([1,1])
    user_id = a.text_input("Participant ID",placeholder="e.g. P001",max_chars=32)
    hand = b.selectbox("Physical hand",["Right","Left"])
    mirrored = st.checkbox("These saved images are mirrored (flip before processing)",key="enroll_mirror")
    source = st.radio("Capture method",["Upload images","Webcam"],horizontal=True)
    images = []
    if source == "Upload images":
        uploads = st.file_uploader("Enrollment captures",type=["jpg","jpeg","png"],accept_multiple_files=True)
        images = [f.getvalue() for f in uploads]
        st.caption(f"{len(images)} images selected · minimum 3, maximum 10")
    else:
        captures = []
        for i,col in enumerate(st.columns(3)):
            captures.append(col.camera_input(f"Capture {i+1}",key=f"enroll_camera_{i}"))
        images = [capture.getvalue() for capture in captures if capture]
        st.caption("Change the pose slightly between captures. All three images must be separate captures.")
    consent = st.checkbox("The participant freely consents to educational palm-template storage and can withdraw at any time.")
    st.caption(f"Encrypted templates and audit metadata expire after {config.retention_days} days at the next app interaction. "
               "Raw captures are not saved. Delete an enrollment in History & privacy.")
    if st.button("Process & enroll palm",type="primary",disabled=not images):
        try:
            with st.spinner("Checking each capture and creating the template…"):
                samples = service.enroll(user_id.strip(),hand,images,consent,mirrored)
            st.session_state.last_sample = samples[-1]
            st.success(f"{user_id.strip()} enrolled with {len(samples)} valid captures. Template encrypted and saved.")
            for i,sample in enumerate(samples,1):
                with st.expander(f"Capture {i} · quality and processing",expanded=i==1):
                    show_stages(sample)
        except (ValueError,sqlite3.Error,OSError) as exc:
            st.error(str(exc))

elif page == "Verify identity":
    header("Verify identity", "Compare a new palm image with one claimed identity.")
    (st.success if calibrated else st.warning)(calibration_message)
    guidance()
    left,right = st.columns([1,1],gap="large")
    with left:
        user_id = st.text_input("Claimed participant ID",placeholder="e.g. P001",max_chars=32)
        source = st.radio("Image source",["Upload","Webcam"],horizontal=True)
        upload = st.file_uploader("Fresh verification image",type=["jpg","jpeg","png"]) if source=="Upload" else st.camera_input("Capture a fresh palm")
        mirrored = st.checkbox("The saved image is mirrored (flip before processing)",key="verify_mirror")
        if st.button("Verify palm →",type="primary",disabled=upload is None):
            try:
                with st.spinner("Aligning palm and comparing features…"):
                    result,sample = service.verify(user_id.strip(),upload.getvalue(),mirrored)
                st.session_state.last_result = result
                st.session_state.pop("last_sample",None)
                if sample:
                    st.session_state.last_sample = sample
            except (sqlite3.Error,OSError,RuntimeError) as exc:
                st.error(f"Verification could not be completed or audited: {exc}")
    with right:
        result = st.session_state.get("last_result")
        if result:
            st.caption(f"LAST COMPLETED ATTEMPT · {result['user_id']} · {result['timestamp']}")
            display = st.success if result["outcome"]=="Authentication Successful" else st.warning if result["outcome"]=="Invalid Image" else st.error
            display(result["outcome"])
            st.write(result["reason"])
            for message in result.get("quality_warnings", []):
                st.warning(message)
            x,y,z = st.columns(3)
            x.metric("Similarity","N/A" if result["score"] is None else f"{result['score']:.4f}")
            y.metric("Threshold",f"{result['threshold']:.4f}")
            z.metric("Processing",f"{result['duration_ms']:.0f} ms")
            st.caption("Accept when similarity ≥ threshold. Similarity is not a probability. Duration excludes the UI and audit write.")
            if "scores" in result:
                st.dataframe(pd.DataFrame([{"Method":m,"Similarity":v} for m,v in result["scores"].items()]),hide_index=True,width="stretch")
            st.caption(f"Attempt ID: {result['attempt_id']}")
        else:
            st.info("Your verification result will appear here.")
    if st.session_state.get("last_sample"):
        with st.expander("Inspect the latest processed image"):
            show_stages(st.session_state.last_sample)

elif page == "Processing lab":
    header("See the image become a template", "Inspect localization, alignment, enhancement and both feature maps.")
    guidance()
    upload = st.file_uploader("Image to inspect (not enrolled or saved)",type=["jpg","jpeg","png"])
    mirrored = st.checkbox("Correct a mirrored saved image",key="lab_mirror")
    if st.button("Explore processing",type="primary",disabled=upload is None):
        st.session_state.pop("last_sample",None)
        try:
            with st.spinner("Processing the palm…"):
                st.session_state.last_sample = pipeline.process(upload.getvalue(),mirrored=mirrored)
        except InvalidImage as exc:
            st.warning(f"Invalid Image: {exc}")
    if st.session_state.get("last_sample"):
        show_stages(st.session_state.last_sample)
    else:
        st.info("Upload a palm or process one through enrollment or verification to see the stages.")
    with st.expander("How the features work"):
        st.markdown("**Palm lines:** six directional black-hat filters emphasize dark creases. Weighted gradient orientations "
                    "are pooled into an 8 × 8 grid with nine bins per cell (576 values).\n\n"
                    "**Texture:** eight-neighbour uniform LBP encodes local intensity comparisons. "
                    "An 8 × 8 grid of 59-bin histograms produces 3,776 values.\n\n"
                    "Each descriptor is normalized. Enrollment averages at least three descriptors and normalizes again. "
                    "Verification uses cosine similarity; fusion combines the two scores with a fixed 50/50 weight by default.")

elif page == "Evaluation":
    header("Evidence before confidence", "Compare methods using a validation split and a separate final test split.")
    (st.success if calibrated else st.warning)(calibration_message)
    path = ROOT / "output" / "evaluation" / "results.json"
    if path.exists():
        try:
            report = json.loads(path.read_text())
            st.caption(f"Evaluation run: {report['created_at']} · {report['participants']} participants")
            if report["pipeline"] != pipeline.fingerprint:
                st.warning("These results were produced by a different pipeline configuration.")
            rows = []
            for method,result in report["test"].items():
                rows.append({"Method":method,**{k:result[k] for k in ["threshold","genuine_trials","impostor_trials","FAR","FRR","accuracy","mean_latency_ms","failure_to_acquire"]}})
            st.dataframe(pd.DataFrame(rows),hide_index=True,width="stretch")
            st.caption("Rates are fractions; an empty metric means not measurable. Invalid acquisitions are separate from valid-trial FAR/FRR.")
            cm = report["test"]["fusion"]["confusion_matrix"]
            st.subheader("Fusion confusion matrix · final test")
            st.dataframe(pd.DataFrame([[cm["true_accept"],cm["false_reject"]],[cm["false_accept"],cm["true_reject"]]],
                index=["Actual genuine","Actual impostor"],columns=["Accepted","Rejected"]),width="stretch")
            st.json(report["test"]["fusion"],expanded=False)
            plot = path.parent / "evaluation.png"
            if plot.exists():
                st.image(str(plot),width="stretch")
            st.download_button("Download evaluation summary",path.read_bytes(),"results.json","application/json")
        except (OSError,ValueError,KeyError,TypeError) as exc:
            st.error(f"Evaluation report could not be read: {exc}")
    else:
        st.info("No participant evaluation has been run. Accuracy, FAR and FRR are not yet measurable.")
    st.subheader("Run a reproducible experiment")
    st.markdown("1. Recruit at least **10 consenting participants**, using the same physical hand.\n"
                "2. Collect at least **6 separate captures each**: 3 enrollment, 1 validation and 2 final test. Two validation captures are preferable.\n"
                "3. Create `private/dataset.csv` using the supplied manifest example. Keep raw images private.\n"
                "4. Run the command below. Thresholds are saved before final test feature extraction.\n"
                "5. Review the results, then copy the calibration file into `private/calibration.json` to activate it.")
    st.code('python -m scripts.evaluate --manifest private/dataset.csv\n'
            'Copy-Item output/evaluation/calibration.json private/calibration.json',language="powershell")
    st.caption("Exact duplicate image content is rejected. Near-duplicate crops and re-encoded versions still require manual dataset review. "
               "Do not change algorithms or thresholds after inspecting final test results and then report those results as independent.")

elif page == "History & privacy":
    header("History & privacy", "Review attempts, manage consent and remove stored participant data.")
    tab1,tab2,tab3 = st.tabs(["Authentication history","Participants & deletion","Storage policy"])
    with tab1:
        if history:
            frame = pd.DataFrame(history)
            selected = st.selectbox("Outcome filter",["All"]+sorted(frame.outcome.unique()))
            if selected != "All":
                frame = frame[frame.outcome == selected]
            st.dataframe(frame,hide_index=True,width="stretch")
            st.download_button("Export displayed audit metadata",frame.to_csv(index=False),"authentication_history.csv","text/csv")
            st.caption("Shows up to 1,000 recent attempts. Exported pseudonymous metadata should be kept private.")
        else:
            st.info("No authentication attempts recorded.")
    with tab2:
        if users:
            st.dataframe(pd.DataFrame(users),hide_index=True,width="stretch")
            selected = st.selectbox("Participant to delete",[u["user_id"] for u in users])
            confirmed = st.checkbox("Delete this participant’s template and associated authentication history.")
            if st.button("Delete participant",disabled=not confirmed):
                vault.delete(selected)
                st.session_state.pop("last_sample",None)
                st.session_state.pop("last_result",None)
                st.success("Participant data deleted.")
                st.rerun()
        else:
            st.info("No enrolled participants.")
    with tab3:
        st.markdown(f"**Consent and retention.** Use pseudonymous IDs and obtain freely given participant consent. "
                    f"Templates and metadata expire after {config.retention_days} days; cleanup runs when the app next executes.\n\n"
                    "**Local storage.** The app opens without a password. Templates remain encrypted with an automatically generated key stored on this computer. "
                    "Anyone who can access the app or its local key can access its records. IDs, hand, timestamps and audit metadata are plaintext. "
                    "The former password-protected vault is preserved separately; it is not used by this workspace.\n\n"
                    "**Raw captures.** The application keeps uploads and intermediate images in session memory only. "
                    "Use Clear images & results and close the browser after use. Evaluation images you create outside the app are your responsibility to delete.\n\n"
                    "**Withdrawal.** Delete the participant above and separately delete external datasets, reports, exports and backups. "
                    "Database secure deletion cannot guarantee forensic erasure from SSDs, backups or operating-system memory.\n\n"
                    "**Limits.** A photo or screen can spoof this prototype. There is no liveness check, no production security guarantee, "
                    "and no evidence of population-wide biometric reliability. Hand landmarks can detect the back of a hand; "
                    "operators must verify that participants present the palm side.")
