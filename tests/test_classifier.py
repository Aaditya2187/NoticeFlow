from secondbrain.ingestion.classifier import classify_document, classify_image


def test_classify_instagram_caption():
    assert classify_image("instagram workshop poster") == "instagram_screenshot"


def test_classify_whatsapp_caption():
    assert classify_image("whatsapp group quiz") == "whatsapp_screenshot"


def test_classify_pdf():
    assert classify_document("application/pdf", "assignment.pdf", None) == "pdf"
