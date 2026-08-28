from typing import Protocol


class Mailer(Protocol):
    def send(self, to: str, subject: str, html: str) -> str: ...
