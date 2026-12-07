# Unreal Editor MCP

在 Windows 上连接正在运行的 Unreal Editor，使用编辑器提供的工具查看或编辑项目资产。需要在本机安装 Unreal Editor 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)，并启用编辑器的 Streamable HTTP MCP 服务。默认地址为 `http://127.0.0.1:8000/mcp`。

## 上游和启动方式

- 主机进程用 [mcp-proxy 0.11.0](https://github.com/sparfenyuk/mcp-proxy/tree/v0.11.0) 把 stdio MCP 请求转发给同一台电脑上的编辑器，许可为 MIT，原文见 [LICENSE](LICENSE)。Unreal Editor 由用户自行安装。
- `uvx` 固定使用 `mcp-proxy==0.11.0`，并将依赖解析限制在 `2026-01-17T00:00:00Z` 之前发布的版本。默认通过 `pypi.org` 和 `files.pythonhosted.org` 下载所需的 Python 包并写入本机缓存。如果需要下载 Python 运行时，uv 默认从 GitHub 获取。
- 保持编辑器服务监听回环地址。如果服务使用不同的本机端口，可修改 `plugin.json` 中启动命令的最后一项。编辑器或 MCP 服务尚未启动时，插件无法初始化。启用服务后，在插件页重新加载。首次下载依赖也可能超过插件的启动等待时间，下载完成后再重新加载。

## 权限和数据流向

- `network` 允许启动时获取依赖以及通过回环地址连接编辑器。工具参数和结果经 stdio 与编辑器的本机 HTTP 连接往返。若系统设置了 HTTP 代理，把 `127.0.0.1` 加入 `NO_PROXY`，让编辑器请求走本机直连。
- `files` 与 `commands` 对应编辑器提供的资产读写、编辑器操作和运行工具等能力。具体工具由运行中的项目和编辑器配置决定。
- `screen` 对应编辑器提供的画面捕获工具，包括视口和可见的编辑器窗口。图像和其他工具结果会返回给发起调用的客户端。
