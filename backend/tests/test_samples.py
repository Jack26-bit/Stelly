from __future__ import annotations


def test_synthetic_sample_manifest_and_audio_are_served(client):
    manifest_response = client.get("/samples/manifest.json")
    assert manifest_response.status_code == 200
    manifest = manifest_response.json()
    assert "not speech" in manifest["warning"].lower()
    assert len(manifest["clips"]) >= 3

    sample = manifest["clips"][0]
    audio_response = client.get(f"/samples/{sample['file']}")
    assert audio_response.status_code == 200
    assert audio_response.headers["content-type"].startswith("audio/wav")
    assert audio_response.content[:4] == b"RIFF"
