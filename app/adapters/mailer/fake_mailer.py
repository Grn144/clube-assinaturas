from itertools import count


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self._seq = count(1)

    def send(self, to: str, subject: str, html: str) -> str:
        mid = f"fake-{next(self._seq)}"
        self.sent.append({"to": to, "subject": subject, "html": html, "id": mid})
        return mid
