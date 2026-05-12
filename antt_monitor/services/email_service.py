from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr
from html import escape
from pathlib import Path

from antt_monitor.models.item import AtoItem
from antt_monitor.settings.config import SMTPConfig
from antt_monitor.utils.text import split_emails


class EmailService:
    def __init__(self, config: SMTPConfig) -> None:
        self.config = config

    def send_pdf(self, pdf_file: Path, item: AtoItem, tematica_txt: str) -> None:
        if not self.config.host:
            raise RuntimeError("SMTP_HOST nao definido no .env")

        if not self.config.login:
            raise RuntimeError("SMTP_LOGIN ou SMTP_USER nao definido no .env")

        if not self.config.password:
            raise RuntimeError("SMTP_PASS ou SMTP_PASS_FILE nao definido no .env")

        if not self.config.sender:
            raise RuntimeError("SMTP_FROM/SMTP_USER nao definido no .env")

        sender = self._validate_email_address(self.config.sender, "SMTP_FROM")
        recipient = self.config.recipient or sender
        to_list = [self._validate_email_address(email, "SMTP_TO") for email in split_emails(recipient)]
        cc_list = [self._validate_email_address(email, "SMTP_CC") for email in split_emails(self.config.cc)]

        if to_list:
            to_keys = {email.lower() for email in to_list}
            cc_list = [email for email in cc_list if email.lower() not in to_keys]

        message = EmailMessage()
        safe_tematica = self._sanitize_header_value(tematica_txt, "tematica")
        message["Subject"] = f"[ANTT] {safe_tematica} - novo vinculo ({item.data.isoformat()})"
        message["From"] = sender
        message["To"] = ", ".join(to_list) if to_list else sender
        if cc_list:
            message["Cc"] = ", ".join(cc_list)

        message.set_content("Segue em anexo um vinculo novo da tematica.")
        message.add_alternative(
            (
                f"<p><b>Tematica:</b> {escape(safe_tematica)}</p>"
                f"<p><b>Data:</b> {item.data.strftime('%d/%m/%Y')}</p>"
                f"<p><b>Titulo:</b> {escape(item.titulo)}</p>"
                f"<p><a href='{escape(item.link)}'>Abrir documento</a></p>"
            ),
            subtype="html",
        )

        with pdf_file.open("rb") as file_handle:
            message.add_attachment(
                file_handle.read(),
                maintype="application",
                subtype="pdf",
                filename=pdf_file.name,
            )

        context = ssl.create_default_context()
        if self.config.tls_mode.lower() == "ssl":
            with smtplib.SMTP_SSL(
                self.config.host,
                self.config.port,
                context=context,
                timeout=self.config.timeout,
            ) as server:
                self._login_and_send(server, message)
        else:
            with smtplib.SMTP(self.config.host, self.config.port, timeout=self.config.timeout) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                self._login_and_send(server, message)

    def _login_and_send(self, server: smtplib.SMTP, message: EmailMessage) -> None:
        try:
            server.login(self.config.login, self.config.password)
        except smtplib.SMTPAuthenticationError as exc:
            self._raise_smtp_auth_error(exc)
        server.send_message(message)

    def _raise_smtp_auth_error(self, exc: smtplib.SMTPAuthenticationError) -> None:
        login_hint = self.config.login or self.config.user or "<vazio>"
        raise RuntimeError(
            "Falha de autenticacao SMTP (535). Revise SMTP_LOGIN/SMTP_USER, SMTP_PASS, "
            f"SMTP_HOST={self.config.host}, SMTP_PORT={self.config.port} e SMTP_TLS={self.config.tls_mode}. "
            f"Login usado: {login_hint}. Se o servidor exigir, use senha de app ou configure "
            "SMTP_LOGIN separado de SMTP_FROM."
        ) from exc

    def _sanitize_header_value(self, value: str, field_name: str) -> str:
        normalized = value.strip()
        if "\r" in normalized or "\n" in normalized:
            raise ValueError(f"Valor invalido para {field_name}: quebra de linha nao permitida.")
        return normalized

    def _validate_email_address(self, value: str, field_name: str) -> str:
        normalized = self._sanitize_header_value(value, field_name)
        _, parsed = parseaddr(normalized)
        if not parsed or parsed != normalized or "@" not in parsed:
            raise ValueError(f"Endereco de e-mail invalido em {field_name}: {value!r}")
        return parsed
