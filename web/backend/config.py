"""
web/backend/config.py — 后端配置

密码已外迁至 .env 文件，不再硬编码于源码中。
"""
import os


def _fallback_load_env(dotenv_path):
    """python-dotenv 不可用时，读取简单 KEY=VALUE 格式。"""
    if not os.path.exists(dotenv_path):
        return
    with open(dotenv_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()


def _load_dotenv():
    """自动加载 .env 文件（依赖 python-dotenv）"""
    dotenv_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    )
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=dotenv_path, override=True)
    except ImportError:
        _fallback_load_env(dotenv_path)


_load_dotenv()

SCADA_CONFIG = {
    "dll_path": os.getenv("SCADA_DLL_PATH", r"E:\KingSCADA3.53\SDK\API\实时库\kxTVAPI.dll"),
    "server": os.getenv("SCADA_SERVER", "192.168.254.249"),
    "port": os.getenv("SCADA_PORT", "8800"),
    "user": os.getenv("SCADA_USER", "KVAdministrator"),
    "password": os.getenv("SCADA_PASSWORD", ""),
}

SERVER_HOST = os.getenv("SERVER_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("SERVER_PORT", "18001"))

# 运行模式:
#   auto - 默认，优先真实 SCADA，真实服务不可用时回退 Mock
#   real - 强制使用真实 SCADA 服务
#   mock - 强制使用 Mock 服务
SCADA_MODE = os.getenv("SCADA_MODE", "auto").strip().lower()
if SCADA_MODE not in ("auto", "real", "mock"):
    SCADA_MODE = "auto"

# 安全：仅供开发使用，生产环境应设置 CORS_ORIGINS 为具体域名
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")

# 日志配置
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_MAX_ENTRIES = 1000

# 调试接口默认关闭，避免在内网/生产部署时暴露请求和响应详情。
DEBUG_API = os.getenv("DEBUG_API", "false").lower() == "true"

# 读写保护
READ_ONLY_MODE = os.getenv("READ_ONLY_MODE", "false").lower() == "true"
