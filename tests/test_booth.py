import io
import zipfile
from pathlib import Path
import pytest
from PIL import Image
from booth import Booth, config, create_app

@pytest.fixture
def booth(tmp_path):
    cfg = config(tmp_path / "config.toml")
    cfg["stable_seconds"] = 0
    return Booth(cfg)

def jpg(booth, name="test.jpg", color="red"):
    path = booth.inbox / name
    Image.new("RGB", (400, 280), color).save(path)
    return path

def test_session_delivery_reopen(booth):
    booth.start("a-01", "Team One", "before", 2, True)
    jpg(booth)
    jpg(booth, "two.jpg", "blue")
    booth.scan()
    state = booth.snapshot()
    assert state["active"]["count"] == 2 and not state["pending"]
    token = state["active"]["token"]
    app = create_app(booth)
    c = app.test_client()
    assert c.get(f"/g/{token}").status_code == 404
    booth.finish()
    assert c.get(f"/g/{token}").status_code == 200
    assert c.get(f"/g/{token}/qr.png").data.startswith(b"\x89PNG")
    files = zipfile.ZipFile(io.BytesIO(c.get(f"/g/{token}/all.zip").data)).namelist()
    assert len(files) == 5
    assert c.get(f"/display/{booth.display_token}/status").json["count"] == 2
    booth.start("a-01", "", "after", 1, False)
    jpg(booth, "after.jpg", "green")
    booth.scan()
    booth.finish()
    assert len(booth.gallery(token)[1]) == 3
    assert Booth(booth.cfg).gallery(token)[0]["name"] == "Team One"

def test_unassigned_and_count_guard(booth):
    jpg(booth)
    booth.scan()
    with pytest.raises(ValueError):
        booth.start("A","A","main",1,False)
    (booth.inbox / "test.jpg").unlink()
    booth.start("A","A","main",1,False)
    with pytest.raises(ValueError):
        booth.finish()
    jpg(booth)
    jpg(booth,"extra.jpg","blue")
    booth.scan()
    with pytest.raises(ValueError):
        booth.finish()
    booth.set_expected(2)
    booth.scan()
    booth.finish()

def test_privacy_and_bytes(booth):
    booth.start("A","One","main",1,False)
    raw = jpg(booth).read_bytes()
    booth.scan()
    booth.finish()
    team = booth.snapshot()["teams"][0]
    shot = booth.gallery(team["token"])[1][0]["id"]
    c = create_app(booth).test_client()
    lan = {"REMOTE_ADDR": "192.168.0.20"}
    assert c.get("/", environ_overrides=lan).status_code == 403
    assert c.post("/action", environ_overrides=lan).status_code == 403
    assert c.post("/action", data={"cmd":"finish"}).status_code == 403
    assert c.get("/display/nope").status_code == 404
    assert c.get(f"/g/{team['token']}/{shot}/clean.jpg", environ_overrides=lan).data == raw
    assert c.get(f"/g/{team['token']}/{shot}/../booth.sqlite3").status_code == 404
    assert c.get(f"/g/nope/{shot}/clean.jpg").status_code == 404

def test_duplicate_and_corrupt(booth):
    booth.start("A","One","main",1,False)
    jpg(booth)
    booth.scan()
    booth.finish()
    booth.start("B","Two","main",1,False)
    jpg(booth)
    booth.scan()
    assert booth.snapshot()["active"]["count"] == 0
    assert list((booth.data/"duplicates").iterdir())
    (booth.inbox/"bad.jpg").write_text("not a jpeg")
    booth.scan()
    assert booth.snapshot()["error"]
    assert booth.snapshot()["active"]["count"] == 0

def test_stability(booth):
    booth.cfg["stable_seconds"] = 120
    booth.start("A","One","main",1,False)
    jpg(booth)
    booth.scan()
    assert booth.snapshot()["active"]["count"] == 0
    booth.cfg["stable_seconds"] = 0
    booth.scan()
    assert booth.snapshot()["active"]["count"] == 1
