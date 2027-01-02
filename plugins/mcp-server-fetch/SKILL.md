---
name: mcp-server-fetch
description: Use this plugin when the assistant needs to fetch a public URL and convert its HTML content to Markdown or plain text. The stdio MCP server rejects private, loopback and link-local destinations by default.
---

# Fetch MCP Server

本插件保留上游 mcp-server-fetch 业务实现，运行时使用宿主机 Python 与 APT 安装的依赖，以stdio MCP子进程运行，协议版本2026-07-28。

## 能力边界

- 只抓取公网URL；私有地址、回环地址和链路本地地址默认拒绝。
- 网络请求使用APT安装的httpx；HTML正文提取与Markdown转换使用插件内原样内置的readabilipy 0.3.0与markdownify 1.2.4，其依赖bs4、html5lib、lxml、regex由APT提供。
- 不启动Node.js/Readability.js，不执行页面JavaScript。
- 单次请求超时默认20000ms；工具参数可在服务端允许范围内覆盖。
- 响应体上限5MiB。

## 运行方式

MCP工具由插件运行时按`mcpServers.fetch`拉起，模型不直接执行`bin/`脚本；插件源码位于`lib/`，运行时使用宿主机`python3`及系统`dist-packages`，不自带`site-packages/`；插件元数据不设置`PYTHONPATH`，由启动脚本把`lib/`加入当前进程和简化工作子进程的导入路径。
