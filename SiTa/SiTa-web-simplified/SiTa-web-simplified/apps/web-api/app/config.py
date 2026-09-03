from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SiTa API"
    environment: str = "development"
    database_url: str = "sqlite:///./sita.db"
    allowed_origins: str = "http://localhost:5173"
    public_web_url: str = "http://localhost:5173"
    session_cookie_name: str = "sita_session"
    session_hours: int = 168
    cookie_secure: bool = False
    allow_demo_login: bool = True

    telegram_bot_token: str = Field(
        default="",
        validation_alias=AliasChoices("SITA_TELEGRAM_BOT_TOKEN", "TELEGRAM_BOT_TOKEN"),
    )
    telegram_bot_username: str = "sijadwal_ai_bot"
    telegram_webhook_secret: str = ""
    telegram_link_minutes: int = 10

    # Rahasia bersama dengan sistem sidang (apps/api). Diisi di .env repo sidang
    # sebagai WEB_API_TOKEN dengan nilai yang sama. Kosong = endpoint verify MATI,
    # dan itu gagal yang aman.
    service_token: str = ""
    login_minutes: int = 5

    mcp_actor_email: str = "dosen.demo@telkomuniversity.ac.id"
    mcp_transport: str = "stdio"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8001

    google_client_id: str = Field(default="", validation_alias=AliasChoices("SITA_GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_ID"))
    google_client_secret: str = Field(default="", validation_alias=AliasChoices("SITA_GOOGLE_CLIENT_SECRET", "GOOGLE_CLIENT_SECRET"))
    google_redirect_uri: str = "http://localhost:8000/integrations/calendar/google/callback"
    allow_google_login: bool = True
    google_login_redirect_uri: str = "http://localhost:8000/auth/google/callback"
    google_login_scopes: str = "openid email profile"
    admin_password: str = Field(default="", validation_alias=AliasChoices("SITA_ADMIN_PASSWORD", "ADMIN_PASSWORD"))
    otp_smtp_host: str = Field(default="", validation_alias=AliasChoices("SITA_OTP_SMTP_HOST", "OTP_SMTP_HOST"))
    otp_smtp_port: int = Field(default=587, validation_alias=AliasChoices("SITA_OTP_SMTP_PORT", "OTP_SMTP_PORT"))
    otp_smtp_user: str = Field(default="", validation_alias=AliasChoices("SITA_OTP_SMTP_USER", "OTP_SMTP_USER"))
    otp_smtp_password: str = Field(default="", validation_alias=AliasChoices("SITA_OTP_SMTP_PASSWORD", "OTP_SMTP_PASSWORD"))
    otp_smtp_from: str = Field(default="SiTa <no-reply@sita.telu>", validation_alias=AliasChoices("SITA_OTP_SMTP_FROM", "OTP_SMTP_FROM"))
    fernet_key: str = Field(default="", validation_alias=AliasChoices("SITA_FERNET_KEY", "FERNET_KEY"))
    microsoft_client_id: str = Field(default="", validation_alias=AliasChoices("SITA_MICROSOFT_CLIENT_ID", "MS_CLIENT_ID"))
    microsoft_client_secret: str = Field(default="", validation_alias=AliasChoices("SITA_MICROSOFT_CLIENT_SECRET", "MS_CLIENT_SECRET"))
    microsoft_tenant_id: str = "organizations"
    microsoft_redirect_uri: str = "http://localhost:8000/integrations/calendar/microsoft/callback"

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_prefix="SITA_",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.database_url

    @property
    def cors_origins(self) -> list[str]:
        return [value.strip() for value in self.allowed_origins.split(",") if value.strip()]


MEETING_TIMEZONES = [
    "Asia/Jakarta",
    "Asia/Makassar",
    "Asia/Jayapura",
    "Asia/Dili",
    "Asia/Pontianak",
    "Asia/Palembang",
    "Asia/Bangkok",
    "Asia/Singapore",
    "Asia/Tokyo",
    "Asia/Seoul",
    "Asia/Shanghai",
    "Asia/Kolkata",
    "Europe/London",
    "Europe/Paris",
    "America/New_York",
    "America/Los_Angeles",
    "UTC",
]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
