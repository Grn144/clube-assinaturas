from app.adapters.mailer.fake_mailer import FakeMailer


def test_fake_mailer_registra_envio():
    m = FakeMailer()
    mid = m.send("ana@exemplo.com", "Oi", "<p>oi</p>")
    assert mid.startswith("fake-")
    assert m.sent[0]["to"] == "ana@exemplo.com"
