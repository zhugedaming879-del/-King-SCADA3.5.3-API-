# KingSCADA Web 客户端

Web 目录包含一个零构建前端和标准库后端，用于 KingSCADA 点表管理、实时读取和写入操作。

## 目录

```text
web/
├── backend/
│   ├── main.py              # HTTP 服务入口和模式选择
│   ├── config.py            # 环境变量配置
│   ├── handlers/            # API 路由处理
│   ├── services/            # Real / Mock SCADA 服务
│   ├── state.py             # 历史、日志、调试状态
│   └── validation.py        # 请求校验
└── frontend/
    ├── index.html           # Vue CDN 入口
    ├── css/theme.css        # 主题样式
    └── js/
        ├── api.js           # API 客户端
        ├── store.js         # 全局状态
        ├── app.js           # 路由和布局
        └── components/      # 各业务页面
```

## 启动

```bash
python web/backend/main.py
```

默认端口是 `18001`，可通过 `SERVER_PORT` 修改。

## 模式

- `SCADA_MODE=auto`：真实 SCADA 优先，失败回退 Mock。
- `SCADA_MODE=real`：真实 SCADA 优先显示真实错误。
- `SCADA_MODE=mock`：只使用 Mock。

连接页会展示实际模式、请求模式、DLL 状态、只读状态和最近错误。

## 前端页面

- 仪表盘：连接、点表、质量和分组概览。
- 连接管理：测试连接、建立连接、断开连接、查看回退原因。
- 数据管理：CSV 导入、手动维护点表、分组和导出。
- 数据监控：分页读取实时值，支持自动刷新。
- 数据读写：批量读取、批量写入、单点读写，写入前确认。
- 读写记录：查看、导出、清空操作历史。
- 运行日志：查看、过滤、导出、清空后端日志。

## 约定

- 所有 API 调用通过 `frontend/js/api.js`。
- 全局连接状态和点表通过 `frontend/js/store.js`。
- 写入操作在前端和后端都会检查连接状态；只读模式下禁止 POST 写操作。
