# mcp-server-git

NoPass Agent 的 git 插件。保留上游`mcp-server-git 2026.12.25`的业务实现，继续用GitPython操作仓库；运行时使用宿主机`python3`和APT安装的Python库，不再打包`site-packages/`或从PyPI拉wheel。

- 传输方式：stdio MCP（协议版本2026-07-28，由插件内轻量`mcp`兼容层实现）
- 运行入口：`bin/mcp-server-git`
- 业务代码：上游`mcp_server_git`原样保留，15个工具与2个prompt沿用上游
- APT依赖：`python3-git`（GitPython 3.1.46）、`python3-gitdb`、`python3-smmap`、`python3-pydantic`、`python3-click`、`python3-uvicorn`、`python3-starlette`
- 兼容适配：极简`mcp` SDK接口层；GitPython使用APT的3.1.46，上游声明的3.1.60仅在用到新增API时做点状适配；当前工具路径在3.1.46上测试通过
- 启动参数：`--transport stdio`

## 安全说明

未配置`--repository`时，服务账号可触达的Git仓库都在作用域内。生产建议把启动参数改为：

```text
--repository /path/to/trusted/repository
```

`git_add`、`git_commit`、`git_reset`、`git_checkout`、`git_merge`属于变更操作；仓库hooks和配置可能执行程序。
