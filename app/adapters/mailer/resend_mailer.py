import resend


class ResendMailer:
    def __init__(self, api_key: str, sender: str) -> None:
        resend.api_key = api_key
        self._sender = sender

    def send(self, to: str, subject: str, html: str) -> str:
        resp = resend.Emails.send(
            {"from": self._sender, "to": [to], "subject": subject, "html": html}
        )
        return resp["id"]
