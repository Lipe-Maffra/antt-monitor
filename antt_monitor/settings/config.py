from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from antt_monitor.models.item import ResenhaSource
from antt_monitor.utils.text import clean_env, normalize_text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RUNTIME_DIR = PROJECT_ROOT / "runtime"
VALID_TLS_MODES = {"starttls", "ssl"}


@dataclass(slots=True, frozen=True)
class SMTPConfig:
    host: str
    port: int
    tls_mode: str
    user: str
    login: str
    password: str
    sender: str
    recipient: str
    cc: str
    timeout: int


@dataclass(slots=True, frozen=True)
class ANTTConfig:
    base_url: str
    tematicas_url: str
    vinculos_url: str
    cod_modulo: str
    cod_menu: str
    tematica_label: str
    cotematica: str
    parent_tematica: str
    use_system_proxy: bool
    resenha_sources: list[ResenhaSource]


@dataclass(slots=True, frozen=True)
class AppConfig:
    project_root: Path
    antt: ANTTConfig
    smtp: SMTPConfig
    runtime_dir: Path
    output_dir: Path
    state_file: Path
    font_regular: Path
    font_bold: Path
    show_sample: int
    raw_keywords: list[str]
    keywords: list[str]
    max_seen_keys: int
    keep_sent_pdfs: bool
    log_item_details: bool


def _read_int(name: str, default: str) -> int:
    return int(clean_env(os.getenv(name) or default))


def _read_bool(name: str, default: bool = False) -> bool:
    value = clean_env(os.getenv(name))
    if not value:
        return default

    normalized = value.lower()
    if normalized in {"1", "true", "yes", "on", "sim"}:
        return True
    if normalized in {"0", "false", "no", "off", "nao", "não"}:
        return False
    raise ValueError(f"Valor invalido para {name}: {value!r}")


def _resolve_path(raw_value: str, default_path: Path) -> Path:
    if not raw_value:
        return default_path

    expanded = Path(os.path.expandvars(os.path.expanduser(raw_value)))
    if expanded.is_absolute():
        return expanded
    return PROJECT_ROOT / expanded


def _load_secret(env_name: str, file_env_name: str) -> str:
    direct_value = clean_env(os.getenv(env_name))
    if direct_value:
        return direct_value

    raw_file_path = clean_env(os.getenv(file_env_name))
    if not raw_file_path:
        return ""

    secret_path = _resolve_path(raw_file_path, PROJECT_ROOT / raw_file_path)
    if not secret_path.is_file():
        raise FileNotFoundError(f"Arquivo de segredo nao encontrado: {secret_path}")

    return secret_path.read_text(encoding="utf-8").strip()


def load_config() -> AppConfig:
    dotenv_path = PROJECT_ROOT / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path)

    base_url = "https://anttlegis.antt.gov.br/"
    cod_modulo = "421"
    cod_menu = "8719"

    runtime_dir = _resolve_path(clean_env(os.getenv("RUNTIME_DIR")), DEFAULT_RUNTIME_DIR)
    output_dir = _resolve_path(clean_env(os.getenv("SAIDA_DIR")), runtime_dir / "reports")
    output_dir.mkdir(parents=True, exist_ok=True)
    state_file = _resolve_path(clean_env(os.getenv("STATE_FILE")), runtime_dir / "state" / "antt_state.json")
    state_file.parent.mkdir(parents=True, exist_ok=True)

    font_dir = Path(os.getenv("FONT_DIR") or r"C:\Windows\Fonts")
    raw_keywords = [value for value in (clean_env(os.getenv("KEYWORDS")) or "").split(";") if value.strip()]

    smtp_user = clean_env(os.getenv("SMTP_USER"))
    smtp_login = clean_env(os.getenv("SMTP_LOGIN") or smtp_user)
    smtp_sender = clean_env(os.getenv("SMTP_FROM") or smtp_user)
    smtp_recipient = clean_env(os.getenv("SMTP_TO") or smtp_sender or smtp_user)
    raw_cc = os.getenv("SMTP_CC")

    antt_config = ANTTConfig(
        base_url=base_url,
        tematicas_url=f"{base_url}action/ActionDatalegis.php",
        vinculos_url=f"{base_url}action/TematicaAction.php",
        cod_modulo=cod_modulo,
        cod_menu=cod_menu,
        tematica_label=clean_env(os.getenv("ANTT_TEMATICA_LABEL")),
        cotematica=clean_env(os.getenv("ANTT_COTEMATICA")),
        parent_tematica=clean_env(os.getenv("ANTT_PARENT_TEMATICA")),
        use_system_proxy=_read_bool("ANTT_USE_SYSTEM_PROXY", default=False),
        resenha_sources=[
            ResenhaSource(
                label="PORTARIAS DE CARGAS",
                params={"acao": "abrirResenhaAnoAto", "cod_modulo": "421", "cod_menu": "7782"},
            ),
        ],
    )

    tls_mode = clean_env(os.getenv("SMTP_TLS") or "starttls").lower()
    if tls_mode not in VALID_TLS_MODES:
        raise ValueError("SMTP_TLS deve ser 'starttls' ou 'ssl'.")

    smtp_config = SMTPConfig(
        host=clean_env(os.getenv("SMTP_HOST")),
        port=_read_int("SMTP_PORT", "587"),
        tls_mode=tls_mode,
        user=smtp_user,
        login=smtp_login,
        password=_load_secret("SMTP_PASS", "SMTP_PASS_FILE"),
        sender=smtp_sender,
        recipient=smtp_recipient,
        cc=clean_env(raw_cc),
        timeout=_read_int("SMTP_TIMEOUT", "30"),
    )

    return AppConfig(
        project_root=PROJECT_ROOT,
        antt=antt_config,
        smtp=smtp_config,
        runtime_dir=runtime_dir,
        output_dir=output_dir,
        state_file=state_file,
        font_regular=font_dir / "arial.ttf",
        font_bold=font_dir / "arialbd.ttf",
        show_sample=_read_int("SHOW_SAMPLE", "0"),
        raw_keywords=raw_keywords,
        keywords=[normalize_text(keyword) for keyword in raw_keywords],
        max_seen_keys=_read_int("MAX_SEEN_KEYS", "500"),
        keep_sent_pdfs=_read_bool("KEEP_SENT_PDFS", default=False),
        log_item_details=_read_bool("LOG_ITEM_DETAILS", default=False),
    )
