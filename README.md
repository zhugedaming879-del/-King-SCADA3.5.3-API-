# KingSCADA Web 监控与读写工具

本项目是 KingSCADA 实时数据库 SDK 的 Python 封装和轻量 Web 客户端。当前主线是 `http.server` 标准库后端 + Vue 3 CDN 前端，不依赖 npm 构建，也不依赖 FastAPI。

## 架构分层

```text
SCADA_API/
├── kingscada/              # KingSCADA DLL 的 ctypes SDK 封装
├── web/backend/            # 标准库 HTTP API + SCADA 服务适配
├── web/frontend/           # Vue 3 CDN 单页前端
├── tag_loader.py           # CSV 点表解析
├── config.py               # 真实 SCADA 连接配置
├── tags.csv                # 示例点表，可在网页中手动导入
└── demo_ceshi.py           # SDK 封装验证脚本
```

### `kingscada/`

- `client.py`：核心客户端，负责 DLL 加载、连接/断开、TagID 缓存、单点和批量读写。
- `scada_types.py`：KingSCADA C 结构体和 union 的 `ctypes` 映射。
- `constants.py`：协议、数据类型、质量码等常量。
- `utils.py`：Python 值与 KingSCADA 值结构之间的解析和构造。

### `web/backend/`

- `main.py`：HTTP 入口、CORS、静态文件服务、API 调度、服务模式选择。
- `handlers/`：按连接、CSV、数据、读写、历史、日志、健康检查拆分 API。
- `services/base.py`：真实服务和 Mock 服务的统一接口契约。
- `services/real_scada.py`：真实 KingSCADA 适配器，长期持有客户端，提供连接、断开、批量读写和超时保护。
- `services/mock_scada.py`：开发/演示用模拟 SCADA 服务。
- `state.py`：历史记录、运行日志和调试请求存储，支持内存和可选 SQLite。

### `web/frontend/`

- `index.html`：CDN 依赖和脚本加载入口。
- `js/api.js`：唯一 API 客户端。
- `js/store.js`：全局连接状态、运行模式、只读状态和点表缓存。
- `js/components/`：仪表盘、连接管理、数据管理、实时监控、读写、历史、日志页面。

## 运行模式

通过环境变量 `SCADA_MODE` 控制：

- `auto`：默认，优先真实 SCADA，真实服务加载失败时回退 Mock。
- `real`：强制真实 SCADA；如果真实服务加载失败，Web 会保持可访问并显示错误原因。
- `mock`：强制 Mock，适合无 DLL 或无现场环境开发。

常用环境变量：

```bat
set SCADA_MODE=auto
set SCADA_DLL_PATH=E:\KingSCADA3.53\SDK\API\实时库\kxTVAPI.dll
set SCADA_SERVER=192.168.254.249
set SCADA_PORT=8800
set SCADA_USER=KVAdministrator
set SCADA_PASSWORD=your_password
set SERVER_PORT=18001
set READ_ONLY_MODE=false
set DEBUG_API=false
set CORS_ORIGINS=*
set SCADA_AUTO_LOAD_TAGS=false
set SCADA_MOCK_DEMO_TAGS=false
```

也可以复制 `.env.example` 为 `.env`，把真实密码填入 `SCADA_PASSWORD`。

首次启动时 Web 点表默认为空，需要在“数据后台”手动导入 CSV 后才会出现变量。若仅用于演示，可设置 `SCADA_AUTO_LOAD_TAGS=true` 自动加载根目录 `tags.csv`，或在 Mock 模式下设置 `SCADA_MOCK_DEMO_TAGS=true` 加载内置演示点表。

## 启动

```bash
python web/backend/main.py
```

访问：

- 前端：http://localhost:18001
- 健康检查：http://localhost:18001/api/health

后端当前仅需 Python 标准库；可选安装 `python-dotenv` 以加载 `.env`。

## 当前 API 主线

- `/api/connection/*`：状态、测试连接、连接、断开。
- `/api/csv/*`：点表列表、模板、预览、导入。
- `/api/data/*`：分组、类型、点表分页、实时读取、点表元数据更新。
- `/api/rw/*`：批量读取、批量写入、统一值批量写入、单点写入、写入预览。
- `/api/history/*`：最近记录、分页记录、导出、清空。
- `/api/logs/*`：日志查询、级别列表、导出、清空。
- `/api/debug/*`：最近请求、详情、清空；默认由 `DEBUG_API=false` 关闭，需要排查问题时再临时开启。

## 注意

- 真实读写依赖 Windows 下 KingSCADA `kxTVAPI.dll`。
- 前端写入会检查连接状态、只读模式和点表状态；危险写入必须确认。
- 部署到非本机或受控内网以外环境时，请把 `CORS_ORIGINS` 设置为明确域名，并保持 `DEBUG_API=false`。
- `web/frontend/js/app.js.bak` 是旧版备份，当前不再作为入口。

## 连接故障排查

- `KXTVServerConnect failed, ret=536904295` 会显示为 `0x20008267`。常见原因是服务器端口不可达、实时库服务未启动、用户名/密码错误、权限不足或协议不匹配。
- 如果网页提示“当前密码为空”，请在连接页填写密码，或在 `.env` 中设置 `SCADA_PASSWORD`。
- 如果提示 TCP 端口不可达，请先在本机确认能访问 `SCADA_SERVER:SCADA_PORT`，并检查防火墙、网段和 KingSCADA 实时库服务状态。
- 如果提示 `WinError 193`，说明 Python 位数与 `kxTVAPI.dll` 位数不一致，需要换成匹配的 32/64 位 Python。
