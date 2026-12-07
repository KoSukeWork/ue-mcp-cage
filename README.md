# Unreal Editor MCP for Cage

Windows 主机插件，通过 `computer` 接入 Unreal Editor 的 MCP 工具。需要 Cage 0.2.0 或更高版本。

## 手动安装或更新

1. 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，确认 PowerShell 能运行 `uvx --version`。如果 Cage 已经开着，重启应用以刷新 `PATH`。
2. 在 Unreal Editor 中启用 MCP 服务，确认它正在监听 `http://127.0.0.1:8000/mcp`。
3. 从本仓库根目录运行以下 PowerShell 命令，把完整插件目录安装到 Cage 的默认插件路径。

   ```powershell
   $dest = Join-Path $env:USERPROFILE '.claude-cage\plugins\unreal-mcp'
   New-Item -ItemType Directory -Path $dest -Force | Out-Null
   Copy-Item -Path 'unreal-mcp/*' -Destination $dest
   ```

4. 打开 Cage 的「插件」页，点击「重新加载插件」，确认 `Unreal Editor` 已加载。通过 `computer` 下的 `call_tool` 查询编辑器视口摄像机的位置和旋转。

   ```json
   {
     "toolset_name": "EditorToolset.EditorAppToolset",
     "tool_name": "GetCameraTransform",
     "arguments": {}
   }
   ```

依赖、权限、数据流向和常见启动问题见 [插件说明](unreal-mcp/README.md)。
