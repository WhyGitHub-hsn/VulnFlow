"""应用配置：从 .env / 环境变量加载（T003）。

所有配置项均可在部署时通过环境变量覆盖；默认值面向本地开发。
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库（compose 内由服务名 db 解析；本地开发默认指向 5433 的 docker Postgres）
    database_url: str = "postgresql+psycopg://vulnflow:vulnflow@localhost:5433/vulnflow"

    # 首个管理员（仅表为空时初始化；见 research D-07 / tasks T005）
    admin_username: str = "admin"
    admin_password: str = "changeme"

    # HTTP
    app_port: int = 8080
    base_url: str = "http://localhost:8080"  # 生成登录链接用（research D-10）

    # 会话与 key 默认值
    cookie_secure: bool = False  # 内网 http 部署默认关；https 时置 true
    session_ttl_hours: int = 12  # 管理员会话时长；key 会话随 key 实时判定
    key_default_days: int = 7

    # key 明文的加密回查密钥（Fernet/SHA-256 派生）。生产环境务必修改；
    # 变更后旧密文将无法解密（表现为"该 key 无法还原"）
    key_encryption_key: str = "vulnflow-default-key-encryption-key"

    # 上传
    upload_dir: str = "./data/uploads"
    upload_max_bytes: int = 5 * 1024 * 1024  # FR-023：单张 ≤5MB

    # 前端构建产物目录（存在则由本服务托管 SPA；见 plan.md Structure Decision）
    static_dir: str = "./static"


@lru_cache
def get_settings() -> Settings:
    return Settings()
