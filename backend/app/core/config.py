from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
from pathlib import Path
from urllib.parse import urlparse

class Settings(BaseSettings):
    APP_NAME: str = "B2B CRM API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000", "https://b2-b-crm.vercel.app", "http://127.0.0.1:5500", "http://localhost:5500", "http://127.0.0.1:8000", "http://localhost:8000"]
    # Tauri 2's packaged Windows WebView2 origin. Keep this allowlist fixed and exact.
    DESKTOP_APP_ORIGINS: list[str] = ["https://tauri.localhost"]
    
    DATABASE_URL: str
    
    # JWT Auth Configuration
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    AUTH_PROVIDER: str = "legacy"
    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "crm-attachments"
    FRONTEND_URL: str = "http://localhost:5173"
    SESSION_COOKIE_NAME: str = "crm_session"
    SESSION_HOURS: int = 8
    REMEMBER_DAYS: int = 30
    COOKIE_SECURE: bool = False
    ALLOW_SELF_REGISTRATION: bool = True
    LOGIN_RATE_LIMIT: int = 10
    RATE_WINDOW_SECONDS: int = 900
    DUE_NOTIFICATIONS_ENABLED: bool = False

    @model_validator(mode="after")
    def production_safety(self):
        if self.DESKTOP_APP_ORIGINS != ["https://tauri.localhost"]:
            raise ValueError("Desktop app origin must be exactly https://tauri.localhost")
        if self.AUTH_PROVIDER not in {"legacy", "supabase"}:
            raise ValueError("AUTH_PROVIDER must be legacy or supabase")
        if self.ENVIRONMENT == "production":
            if self.AUTH_PROVIDER != "supabase" or not self.SUPABASE_URL or not self.SUPABASE_PUBLISHABLE_KEY:
                raise ValueError("Production requires configured Supabase Auth")
            if self.DEBUG or not self.COOKIE_SECURE or not self.FRONTEND_URL.startswith("https://"):
                raise ValueError("Production requires DEBUG=false, secure cookies and HTTPS FRONTEND_URL")
            if not self.DATABASE_URL.startswith("postgresql"):
                raise ValueError("Production requires persistent PostgreSQL")
            if len(self.JWT_SECRET_KEY)<32 or not self.SUPABASE_URL.startswith("https://"):
                raise ValueError("Production requires a strong session encryption key and HTTPS identity provider")
            if any(not origin.startswith('https://') or '*' in origin for origin in [*self.CORS_ORIGINS, *self.DESKTOP_APP_ORIGINS]):
                raise ValueError('Production CORS origins must be explicit HTTPS origins')
            self.ALLOW_SELF_REGISTRATION = False
        return self
    
    @property
    def trusted_origins(self) -> list[str]:
        """Exact origins allowed to call the API with cookies.

        Vite prints http://127.0.0.1:5173 while settings usually say localhost, so in
        development both spellings of an already trusted loopback origin are accepted.
        """
        origins = [o.rstrip("/") for o in [*self.CORS_ORIGINS, self.FRONTEND_URL]]
        if self.ENVIRONMENT != "production":
            for origin in list(origins):
                if origin.startswith("http://localhost:"):
                    origins.append(origin.replace("//localhost:", "//127.0.0.1:", 1))
                elif origin.startswith("http://127.0.0.1:"):
                    origins.append(origin.replace("//127.0.0.1:", "//localhost:", 1))
        return list(dict.fromkeys([*origins, *self.DESKTOP_APP_ORIGINS]))

    @property
    def database_is_local(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite") or urlparse(self.DATABASE_URL).hostname in {"localhost", "127.0.0.1", "::1"}

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2]/".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        hide_input_in_errors=True
    )

settings = Settings()
