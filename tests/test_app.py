from pathlib import Path
from streamlit.testing.v1 import AppTest
from palm_auth.config import ROOT
from palm_auth.storage import Vault


def test_passwordless_app_and_all_pages(tmp_path,monkeypatch):
    local = Vault.open_local(tmp_path)
    monkeypatch.setattr(Vault,"open_local",classmethod(lambda cls,directory:local))
    app = AppTest.from_file(str(ROOT / "app.py"),default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Your biometric workspace"
    assert not any(item.label == "Vault password" for item in app.text_input)
    for page in ["Overview","Enroll a palm","Verify identity","Processing lab","Evaluation","History & privacy"]:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, f"Page failed: {page}"
    app.session_state["last_result"] = {"temporary":True}
    app.sidebar.button[0].click().run()
    assert not app.exception
    assert "last_result" not in app.session_state
    assert not any(item.label == "Vault password" for item in app.text_input)
