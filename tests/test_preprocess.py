import io

from PIL import Image

from secondbrain.ingestion.preprocess import preprocess_image


def test_preprocess_image_returns_jpeg():
    img = Image.new("RGB", (100, 50), color=(255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    prepared = preprocess_image(buf.getvalue(), "image/png")
    assert prepared.image_bytes is not None
    assert prepared.image_mime == "image/jpeg"
    assert prepared.image_bytes[:2] == b"\xff\xd8"
