# Unreal Editor MCP for Cage

Windows 主机插件，通过 `computer` 接入 Unreal Editor 的 MCP 工具。需要 Cage 0.2.0 或更高版本、Unreal Engine 5.8 或更高版本，以及能在 PowerShell 中运行的 Python 3.10 或更高版本。

## 手动安装或更新

1. 确认 PowerShell 中 `python --version` 显示 3.10 或更高。需要安装 Python 时，可从官网安装并加入 `PATH`。 [Python 下载](https://www.python.org/downloads/windows/)
2. 从仓库根目录运行下面的 PowerShell 命令。之前手动安装过时，清除旧版留下的上游元数据。

   ```powershell
   $dest = Join-Path $env:USERPROFILE '.claude-cage\plugins\unreal-mcp'
   New-Item -ItemType Directory -Path $dest -Force | Out-Null
   Copy-Item -Path 'unreal-mcp/*' -Destination $dest -Force
   $legacySource = Join-Path $dest 'source.json'
   if (Test-Path -LiteralPath $legacySource -PathType Leaf) {
       Remove-Item -LiteralPath $legacySource
   }
   ```

3. 在 Cage 的「插件」页重新加载，确认 Unreal Editor 0.1.2 正在运行。同时可以先保持 Unreal Editor 关闭，验证插件能列出工具。
4. 按插件说明在 Unreal Editor 启用原生 MCP 服务。默认使用 `127.0.0.1:8000`，使用其他端口时在插件详情的设置中填写。 [引擎设置与权限](unreal-mcp/README.md)
5. 在默认开启 Tool Search 的编辑器中，通过 `computer` 下的 `unreal_call_tool` 读取视口摄像机位置和旋转。

   ```json
   {
     "toolset_name": "EditorToolset.EditorAppToolset",
     "tool_name": "GetCameraTransform",
     "arguments": {}
   }
   ```

从 0.1.1 升级后，原来的 `call_tool`、`list_toolsets` 和 `describe_toolset` 分别改为 `unreal_call_tool`、`unreal_list_toolsets` 和 `unreal_describe_toolset`。

运行本地协议和连接测试可执行 `python -B -m unittest discover -s tests -v`。
