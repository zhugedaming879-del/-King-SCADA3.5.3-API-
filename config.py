"""
config.py — KingSCADA 连接配置中心

所有 demo / 脚本统一从这里导入连接参数，修改一处即可全局生效。

密码已外迁至 .env 文件，不再硬编码于源码中。
  1. pip install python-dotenv
  2. 在项目根目录创建 .env 文件:
       SCADA_DLL_PATH=E:\\KingSCADA3.53\\SDK\\API\\实时库\\kxTVAPI.dll
       SCADA_SERVER=192.168.254.249
       SCADA_PORT=8800
       SCADA_USER=KVAdministrator
       SCADA_PASSWORD=your_password_here
  3. 将 .env 加入 .gitignore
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
    dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=dotenv_path, override=True)
    except ImportError:
        _fallback_load_env(dotenv_path)


_load_dotenv()

# ── 连接配置（优先从环境变量读取，无硬编码回退） ──
SCADA_CONFIG = {
    "dll_path": os.getenv(
        "SCADA_DLL_PATH",
        r"E:\KingSCADA3.53\SDK\API\实时库\kxTVAPI.dll",
    ),
    "server": os.getenv("SCADA_SERVER", "192.168.254.249"),
    "port": os.getenv("SCADA_PORT", "8800"),
    "user": os.getenv("SCADA_USER", "KVAdministrator"),
    "password": os.getenv("SCADA_PASSWORD", ""),
    "network_timeout": int(os.getenv("SCADA_NETWORK_TIMEOUT", "5000")),
    "protocol": os.getenv("SCADA_PROTOCOL", "tcpip"),
}
