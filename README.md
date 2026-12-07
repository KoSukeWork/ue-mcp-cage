# Unreal Editor MCP for Cage

这个 Windows 本机插件把 Unreal Editor 的 Streamable HTTP MCP 服务接到 Cage 的 `computer` 下。清单使用本机现有的 `http://127.0.0.1:8000/mcp` 端点，由 `mcp-proxy` 提供 stdio 转接。

## 手动安装

1. 启动 Unreal Editor，并确保编辑器的 MCP 服务已经启用。Windows 端需要能从 `PATH` 找到 `mcp-proxy`。
2. 将 [`plugin.json`](unreal-mcp/plugin.json) 复制到 `%USERPROFILE%\.claude-cage\plugins\unreal-mcp\plugin.json`。也可以在本目录运行以下 PowerShell 命令。

   ```powershell
   $dest = Join-Path $env:USERPROFILE '.claude-cage\plugins\unreal-mcp'
   New-Item -ItemType Directory -Path $dest -Force | Out-Null
   Copy-Item -LiteralPath 'unreal-mcp/plugin.json' -Destination $dest
   ```

3. 在 Cage 的「插件」页点击「重新加载」，确认 `Unreal Editor` 已加载。再重开 Claude Code，通过 `computer` 查看 Unreal 工具，先挑一个只读工具验证连接。

如果先打开了 Cage，等 Unreal Editor 的 MCP 服务启动后再重新加载插件。端口变更时，更新 `plugin.json` 里 `command` 的最后一项。
