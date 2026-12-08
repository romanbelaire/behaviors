# Install project skill junctions for Cursor / Claude Code / Codex.
# Run from the repo root (behavior-scan-trial or reasoning-cot):
#   powershell -File agent-skills\install-skills.ps1
# Host skill paths are local (gitignored). Windows junctions are not durable in git.
# Fail loud: unknown -Hosts values stop; missing SKILL.md after install stops.

[CmdletBinding()]
param(
  [string[]]$Hosts = @('cursor', 'claude', 'codex')
)

$ErrorActionPreference = 'Stop'

$skills = @('behavior-interview', 'behavior-measure', 'behavior-report')
$hostRoots = @{
  'cursor' = '.cursor\skills'
  'claude' = '.claude\skills'
  'codex'  = '.agents\skills'
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $repoRoot

foreach ($h in $Hosts) {
  $key = $h.ToLowerInvariant()
  if (-not $hostRoots.ContainsKey($key)) {
    throw "Unknown host '$h'. Documented hosts: cursor, claude, codex. See agent-skills/INSTALL.md — do not invent a path."
  }
}

foreach ($h in $Hosts) {
  $key = $h.ToLowerInvariant()
  $root = $hostRoots[$key]
  New-Item -ItemType Directory -Force $root | Out-Null

  foreach ($s in $skills) {
    $src = Join-Path $repoRoot "agent-skills\$s"
    if (-not (Test-Path -LiteralPath $src)) {
      throw "Missing skill folder: $src"
    }
    $dest = Join-Path $repoRoot "$root\$s"
    if (Test-Path -LiteralPath $dest) {
      throw "refusing to overwrite $dest"
    }
    New-Item -ItemType Junction -Path $dest -Target (Resolve-Path -LiteralPath $src).Path | Out-Null
    $skillMd = Join-Path $dest 'SKILL.md'
    if (-not (Test-Path -LiteralPath $skillMd)) {
      throw "After install, missing SKILL.md at $skillMd (discovery would silently skip)"
    }
    Write-Host "OK $key -> $dest -> $((Get-Item -LiteralPath $dest).Target)"
  }
}

Write-Host "Installed hosts: $($Hosts -join ', '). Paths under .cursor/skills, .claude/skills, .agents/skills are local — not committed."
