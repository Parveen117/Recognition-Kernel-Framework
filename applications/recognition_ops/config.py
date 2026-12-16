"""Explicit deployment configuration. Credentials never have usable defaults."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import re


class ConfigurationError(ValueError):
    """A safe, non-secret configuration failure."""


def _secret(name: str, required: bool = False) -> str | None:
    value = os.environ.get(name)
    filename = os.environ.get(name + "_FILE")
    if value is not None and filename:
        raise ConfigurationError(f"Set only {name} or {name}_FILE.")
    if filename:
        try:
            path = Path(filename)
            if path.stat().st_size > 1024:
                raise ConfigurationError(f"{name}_FILE is too large.")
            value = path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError) as exc:
            raise ConfigurationError(f"Cannot read {name}_FILE.") from exc
    if not value:
        if required:
            raise ConfigurationError(f"Set {name}_FILE to a generated secret file.")
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", value):
        raise ConfigurationError(f"{name} must be a generated URL-safe token of 43–128 characters.")
    return value


@dataclass(frozen=True)
class Settings:
    db_path: Path
    tokens: dict[str, str] = field(repr=False)
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost")
    max_body_bytes: int = 1_048_576
    export_event_limit: int = 10_000

    def __post_init__(self) -> None:
        if "admin" not in self.tokens or set(self.tokens) - {"admin", "operator", "reader"}:
            raise ConfigurationError("An admin token and only supported roles must be configured.")
        for value in self.tokens.values():
            if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", value):
                raise ConfigurationError("Use independently generated URL-safe tokens.")
        if len(set(self.tokens.values())) != len(self.tokens):
            raise ConfigurationError("Each role requires a different token.")
        if not self.allowed_hosts or any(not host or "*" in host or "/" in host for host in self.allowed_hosts):
            raise ConfigurationError("Configure exact allowed hostnames; wildcards are not accepted.")
        if not 1024 <= self.max_body_bytes <= 8_388_608:
            raise ConfigurationError("Request size limit is outside the supported range.")

    @classmethod
    def from_env(cls) -> "Settings":
        db = os.environ.get("RKF_DB_PATH")
        if not db or not Path(db).is_absolute():
            raise ConfigurationError("Set RKF_DB_PATH to an absolute local database path.")
        tokens = {}
        for role in ("admin", "operator", "reader"):
            value = _secret("RKF_" + role.upper() + "_TOKEN", required=role == "admin")
            if value:
                tokens[role] = value
        hosts = tuple(part.strip() for part in os.environ.get("RKF_ALLOWED_HOSTS", "127.0.0.1,localhost").split(","))
        return cls(db_path=Path(db), tokens=tokens, allowed_hosts=hosts)
