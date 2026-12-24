$ErrorActionPreference = 'Stop'
$srcSkill = Join-Path $PSScriptRoot "skills\premiere-pro-ai-editor"
$dstSkill = Join-Path $HOME ".gemini\config\skills\premiere-pro-ai-editor"

Write-Host "1. Installing skill 'premiere-pro-ai-editor' to $dstSkill ..."
New-Item -ItemType Directory -Force -Path $dstSkill | Out-Null
Copy-Item -Path "$srcSkill\*" -Destination $dstSkill -Recurse -Force

$mcpPath = (Join-Path $PSScriptRoot "mcp_server\premiere_mcp_server.py").Replace('\', '/')
$pyExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pyExe) { $pyExe = "python" } else { $pyExe = $pyExe.Replace('\', '/') }

Write-Host ""
Write-Host "2. Them cau hinh sau vao ~/.gemini/config/mcp_config.json (muc mcpServers):"
Write-Host @"
    "premiere-pro-ai": {
      "command": "$pyExe",
      "args": [
        "$mcpPath"
      ],
      "env": {
        "PREMIERE_BRIDGE_URL": "http://127.0.0.1:8765"
      }
    }
"@
