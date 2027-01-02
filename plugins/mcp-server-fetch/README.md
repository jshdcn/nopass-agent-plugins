# mcp-server-fetch

NoPass Agent 的 fetch 插件。保留上游`mcp-server-fetch 2026.12.25`的业务实现，运行时使用宿主机`python3`和APT安装的Python库，不再打包`site-packages/`或从PyPI拉wheel。

- 传输方式：stdio MCP（协议版本2026-07-28，由插件内轻量`mcp`兼容层实现）
- 运行入口：`bin/mcp-server-fetch`
- 业务代码：上游`mcp_server_fetch`原样保留，安全边界、robots.txt、超时、并发与HTML简化流程沿用上游
- APT依赖：`python3-httpx`、`python3-httpcore`、`python3-anyio`、`python3-protego`、`python3-bs4`、`python3-pydantic`、`python3-readability`、`python3-uvicorn`、`python3-starlette`
- 兼容适配：极简`mcp` SDK接口层；`readabilipy.simple_json`接口转调系统`python3-readability`
- 源码内置：APT没有`markdownify`，原样复制上游`markdownify 1.2.4`源码到`lib/markdownify/`并保留MIT许可证，仅依赖APT的`python3-bs4`
- 启动参数：`--no-readability-js --timeout-ms 20000`

## 说明

- APT仓库没有`mcp`、`markdownify`、`readabilipy`包：`mcp`由插件内轻量兼容层实现，`markdownify`直接内置上游源码，`readabilipy`通过薄适配层转调系统`python3-readability`。
- `python3-readability`与上游`readabilipy`的纯Python提取器对部分页面的导航、列表保留策略可能不同；这是替换实现后需要按实际页面回归的兼容性差异。
- 不启动Node.js，不执行页面JavaScript。
- 默认拒绝私有、回环和链路本地地址；重定向逐跳检查并重新校验目标地址。
- 遵循`robots.txt`，支持`--ignore-robots-txt`；支持`--allowed-hosts`。
- 单次响应体上限5MiB。
