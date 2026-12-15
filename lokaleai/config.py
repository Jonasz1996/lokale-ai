"""Settings from environment variables (LAI_*). No secrets or addresses are hard-coded."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _bool(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on", "ja"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("LAI_DATA_DIR", "./data")))
    host: str = field(default_factory=lambda: os.environ.get("LAI_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: _int("LAI_PORT", 8095))
    # Ollama that this box runs. Default is the local one.
    ollama_url: str = field(default_factory=lambda: os.environ.get("LAI_OLLAMA_URL", "http://127.0.0.1:11434"))
    # Metering proxy: off by default. When on, clients that point at this port are counted.
    proxy_enabled: bool = field(default_factory=lambda: _bool("LAI_PROXY_ENABLED", False))
    proxy_port: int = field(default_factory=lambda: _int("LAI_PROXY_PORT", 11435))
    # Commands; overridable for tests or other GPUs.
    nvidia_smi: str = field(default_factory=lambda: os.environ.get("LAI_NVIDIA_SMI", "nvidia-smi"))
    ollama_log_cmd: str = field(
        default_factory=lambda: os.environ.get("LAI_OLLAMA_LOG_CMD", "journalctl -u ollama -o cat --no-pager")
    )
    ollama_models_dir: str = field(default_factory=lambda: os.environ.get("LAI_OLLAMA_MODELS_DIR", ""))
    collect_interval: int = field(default_factory=lambda: _int("LAI_COLLECT_INTERVAL", 15))
    retention_days: int = field(default_factory=lambda: _int("LAI_RETENTION_DAYS", 30))
    secure_cookies: bool = field(default_factory=lambda: _bool("LAI_SECURE_COOKIES", False))
    hsts: bool = field(default_factory=lambda: _bool("LAI_HSTS", False))
    session_hours: int = field(default_factory=lambda: _int("LAI_SESSION_HOURS", 12))
    # Bootstrap admin (only used while there are no users yet).
    admin_user: str = field(default_factory=lambda: os.environ.get("LAI_ADMIN_USER", ""))
    admin_password: str = field(default_factory=lambda: os.environ.get("LAI_ADMIN_PASSWORD", ""))
    # Optional OIDC (e.g. Authentik). Local login always keeps working.
    oidc_issuer: str = field(default_factory=lambda: os.environ.get("LAI_OIDC_ISSUER", ""))
    oidc_client_id: str = field(default_factory=lambda: os.environ.get("LAI_OIDC_CLIENT_ID", ""))
    oidc_client_secret: str = field(default_factory=lambda: os.environ.get("LAI_OIDC_CLIENT_SECRET", ""))
    oidc_label: str = field(default_factory=lambda: os.environ.get("LAI_OIDC_LABEL", "SSO"))
    public_url: str = field(default_factory=lambda: os.environ.get("LAI_PUBLIC_URL", ""))
    # About & updates
    update_repo: str = field(default_factory=lambda: os.environ.get("LAI_UPDATE_REPO") or "jbogaert-labs/lokale-ai")
    managed_by: str = field(default_factory=lambda: os.environ.get("LAI_MANAGED_BY", "").strip().lower())
    bmc_url: str = field(default_factory=lambda: os.environ.get("LAI_BMC_URL", ""))
    allow_external_plugins: bool = field(default_factory=lambda: _bool("LAI_ALLOW_EXTERNAL_PLUGINS", False))
    helper_socket: str = field(default_factory=lambda: os.environ.get("LAI_HELPER_SOCKET", "/run/lokale-ai-helper/helper.sock"))
    services_dir: str = field(default_factory=lambda: os.environ.get("LAI_SERVICES_DIR", "/var/lib/lokale-ai-services"))
    demo: bool = field(default_factory=lambda: _bool("LAI_DEMO", False))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "lokaleai.db"

    @property
    def plugin_dir(self) -> Path:
        return self.data_dir / "plugins"

    @property
    def update_trigger(self) -> Path:
        return self.data_dir / "update.request"

    @property
    def oidc_enabled(self) -> bool:
        return bool(self.oidc_issuer and self.oidc_client_id)
