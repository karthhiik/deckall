from app.services.v4.slide_screenshot import (
    build_studio_capture_url,
    capture_dev_hmr_stabilizer_script,
)


def test_build_studio_capture_url_uses_presentations_studio_route() -> None:
    url = build_studio_capture_url(
        origin="http://localhost:3000/",
        project_id="project 123",
        slide_index=2,
    )

    assert url == (
        "http://localhost:3000/presentations/capture/studio"
        "?project_id=project%20123&presentation=1&slide=2&exporting=1"
    )


def test_build_studio_capture_url_encodes_capture_token() -> None:
    url = build_studio_capture_url(
        origin="http://localhost:3000",
        project_id="project/123",
        slide_index=0,
        auth_token="token value/with/slash",
    )

    assert "project_id=project%2F123" in url
    assert "capture_token=token%20value%2Fwith%2Fslash" in url


def test_capture_dev_hmr_stabilizer_targets_only_local_vite_hmr() -> None:
    script = capture_dev_hmr_stabilizer_script()

    assert "window.WebSocket" in script
    assert "BariseCaptureNoopWebSocket" in script
    assert "127.0.0.1:3000" in script
    assert "localhost:3000" in script
    assert "new NativeWebSocket(url, protocols)" in script
