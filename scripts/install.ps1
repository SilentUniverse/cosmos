param(
  [switch]$DryRun,
  [switch]$Force,
  [switch]$SkipClaudeSkills,
  [switch]$SkillsOnly,
  [switch]$Uninstall,
  [string]$HomeDir = $env:USERPROFILE
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($HomeDir)) {
  $HomeDir = [Environment]::GetFolderPath("UserProfile")
}

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ManagedMarker = "# cosmos:managed-policy"
$ManagedAgentMarker = "<!-- cosmos:managed-agent -->"
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"

$SharedSkillsDir = Join-Path $HomeDir ".agents\skills"
$ClaudeSkillsDir = Join-Path $HomeDir ".claude\skills"
$ClaudeAgentsDir = Join-Path $HomeDir ".claude\agents"
$ZcodeSkillsDir  = Join-Path $HomeDir ".zcode\skills"
$ZcodeAgentsDir  = Join-Path $HomeDir ".zcode\agents"
$CodexSkillsDir  = Join-Path $HomeDir ".codex\skills"
$AgyPluginDir    = Join-Path $HomeDir ".gemini\config\plugins\cosmos"
$AgySkillsDir    = Join-Path $AgyPluginDir "skills"
$AgyAgentsDir    = Join-Path $AgyPluginDir "agents"

function Resolve-NormalizedPath([string]$PathValue) {
  return [System.IO.Path]::GetFullPath($PathValue).TrimEnd('\', '/')
}

function Test-PathUnderRepo([string]$TargetPath) {
  if ([string]::IsNullOrWhiteSpace($TargetPath)) { return $false }
  $repoNorm = (Resolve-NormalizedPath $RootDir).ToLowerInvariant()
  try {
    $targetNorm = (Resolve-NormalizedPath $TargetPath).ToLowerInvariant()
  } catch {
    return $false
  }
  return ($targetNorm -eq $repoNorm) -or $targetNorm.StartsWith($repoNorm + [System.IO.Path]::DirectorySeparatorChar)
}

function Get-ReparseTarget([System.IO.FileSystemInfo]$Item) {
  if (-not ($Item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
    return $null
  }
  try {
    $t = $Item.Target
    if ($t -is [array]) { $t = $t[0] }
    if ([string]::IsNullOrWhiteSpace($t)) { return $null }
    if (-not [System.IO.Path]::IsPathRooted($t)) {
      $t = Join-Path (Split-Path $Item.FullName -Parent) $t
    }
    return $t
  } catch {
    return $null
  }
}

function Ensure-Directory([string]$PathValue) {
  if (-not (Test-Path -LiteralPath $PathValue)) {
    if ($DryRun) {
      Write-Host "[dry-run] mkdir $PathValue"
    } else {
      New-Item -ItemType Directory -Path $PathValue -Force | Out-Null
    }
  }
}

function Ensure-Junction([string]$Src, [string]$Dst) {
  $srcNorm = Resolve-NormalizedPath $Src
  if (Test-Path -LiteralPath $Dst) {
    $item = Get-Item -LiteralPath $Dst -Force
    $target = Get-ReparseTarget $item
    if ($null -ne $target) {
      if ((Resolve-NormalizedPath $target).ToLowerInvariant() -eq $srcNorm.ToLowerInvariant()) {
        return
      }
      if ((Test-PathUnderRepo $target) -or $Force) {
        if ($DryRun) {
          Write-Host "[dry-run] remove link $Dst"
        } else {
          if ($item.PSIsContainer) {
            [System.IO.Directory]::Delete($Dst)
          } else {
            Remove-Item -LiteralPath $Dst -Force
          }
        }
      } else {
        Write-Host "skip: existing link not owned by cosmos: $Dst -> $target"
        return
      }
    } else {
      if ($Force) {
        $backup = "$Dst.cosmos-backup-$Timestamp"
        Write-Host "backup: $Dst -> $backup"
        if (-not $DryRun) { Move-Item -LiteralPath $Dst -Destination $backup }
      } else {
        Write-Host "skip: existing path not owned by cosmos: $Dst (use -Force to backup & replace)"
        return
      }
    }
  }

  if ($DryRun) {
    Write-Host "[dry-run] junction $Dst -> $Src"
  } else {
    New-Item -ItemType Junction -Path $Dst -Target $Src | Out-Null
    Write-Host "link: $Dst -> $Src"
  }
}

function Prune-OwnedLinks([string]$TargetDir, [string[]]$KeepNames) {
  if (-not (Test-Path -LiteralPath $TargetDir)) { return }
  $entries = Get-ChildItem -LiteralPath $TargetDir -Force
  foreach ($entry in $entries) {
    $target = Get-ReparseTarget $entry
    if ($null -ne $target -and (Test-PathUnderRepo $target)) {
      if ($KeepNames -notcontains $entry.Name) {
        if ($DryRun) {
          Write-Host "[dry-run] prune $($entry.FullName)"
        } else {
          if ($entry.PSIsContainer) {
            [System.IO.Directory]::Delete($entry.FullName)
          } else {
            Remove-Item -LiteralPath $entry.FullName -Force
          }
          Write-Host "prune: $($entry.FullName)"
        }
      }
    }
  }
}

function Sync-MarkedFile([string]$Src, [string]$Dst, [string]$Marker, [string]$Label) {
  Ensure-Directory (Split-Path $Dst -Parent)
  if (Test-Path -LiteralPath $Dst) {
    $content = Get-Content -LiteralPath $Dst -Raw -Encoding UTF8
    if ($content -and $content.Contains($Marker)) {
      $srcContent = Get-Content -LiteralPath $Src -Raw -Encoding UTF8
      if ($content -eq $srcContent) { return }
      if ($DryRun) {
        Write-Host "[dry-run] update $Label $Dst"
      } else {
        Copy-Item -LiteralPath $Src -Destination $Dst -Force
        Write-Host "${Label}: updated $Dst"
      }
      return
    }
    if ($Force) {
      $backup = "$Dst.cosmos-backup-$Timestamp"
      Write-Host "backup: $Dst -> $backup"
      if (-not $DryRun) {
        Copy-Item -LiteralPath $Dst -Destination $backup -Force
        Copy-Item -LiteralPath $Src -Destination $Dst -Force
        Write-Host "${Label}: replaced $Dst"
      }
    } else {
      Write-Host "skip: existing user $Label preserved: $Dst (use -Force to backup & replace)"
    }
    return
  }

  if ($DryRun) {
    Write-Host "[dry-run] install $Label $Dst"
  } else {
    Copy-Item -LiteralPath $Src -Destination $Dst -Force
    Write-Host "${Label}: installed $Dst"
  }
}

function Prune-OwnedAgents([string]$TargetDir, [string[]]$KeepNames) {
  if (-not (Test-Path -LiteralPath $TargetDir)) { return }
  $entries = Get-ChildItem -LiteralPath $TargetDir -File -Force
  foreach ($entry in $entries) {
    if ($KeepNames -contains $entry.Name) { continue }
    $content = Get-Content -LiteralPath $entry.FullName -Raw -Encoding UTF8
    if ($content -and $content.Contains($ManagedAgentMarker)) {
      if ($DryRun) {
        Write-Host "[dry-run] prune $($entry.FullName)"
      } else {
        Remove-Item -LiteralPath $entry.FullName -Force
        Write-Host "prune: $($entry.FullName)"
      }
    }
  }
}

function Write-AgyManifest {
  $manifest = Join-Path $AgyPluginDir "plugin.json"
  if ($DryRun) {
    Write-Host "[dry-run] write $manifest"
    return
  }
  $json = @'
{
  "name": "cosmos",
  "displayName": "Cosmos",
  "description": "Multi-harness engineering workflow skills adapted from pstack for Codex, Claude Code, ZCode, Cindy, Deepseek Harness, and AGY.",
  "version": "0.1.0",
  "repository": "https://github.com/SilentUniverse/cosmos",
  "suggestedPrompts": [
    "/cosmos-mode 复现并根因修复一个问题，附带验证证据",
    "/interrogate 对当前分支改动执行实跑对抗审查",
    "/setup-cosmos 配置各角色的模型与推理预算"
  ]
}
'@
  [System.IO.File]::WriteAllText($manifest, $json + "`n", (New-Object System.Text.UTF8Encoding($false)))
  Write-Host "manifest: $manifest"
}

if ($Uninstall) {
  Prune-OwnedLinks $SharedSkillsDir @()
  Prune-OwnedLinks $ClaudeSkillsDir @()
  Prune-OwnedLinks $ZcodeSkillsDir @()
  Prune-OwnedLinks $CodexSkillsDir @()
  Prune-OwnedLinks $AgySkillsDir @()
  Prune-OwnedAgents $ClaudeAgentsDir @()
  Prune-OwnedAgents $ZcodeAgentsDir @()
  Prune-OwnedAgents $AgyAgentsDir @()
  $resolverDst = Join-Path $HomeDir ".cosmos\cosmos-models.py"
  if (Test-Path -LiteralPath $resolverDst) {
    if ($DryRun) {
      Write-Host "[dry-run] remove $resolverDst"
    } else {
      Remove-Item -LiteralPath $resolverDst -Force
      Write-Host "remove: $resolverDst"
    }
  }
  if (Test-Path -LiteralPath $AgyPluginDir) {
    if ($DryRun) {
      Write-Host "[dry-run] remove $AgyPluginDir"
    } else {
      Remove-Item -LiteralPath $AgyPluginDir -Recurse -Force
      Write-Host "remove: $AgyPluginDir"
    }
  }
  $policyTargets = @(
    (Join-Path $HomeDir ".claude\CLAUDE.md"),
    (Join-Path $HomeDir ".codex\AGENTS.md"),
    (Join-Path $HomeDir ".zcode\AGENTS.md"),
    (Join-Path $HomeDir ".dsh\AGENTS.md")
  )
  foreach ($pf in $policyTargets) {
    if (Test-Path -LiteralPath $pf) {
      $c = Get-Content -LiteralPath $pf -Raw -Encoding UTF8
      if ($c -and $c.Contains($ManagedMarker)) {
        if ($DryRun) {
          Write-Host "[dry-run] remove $pf"
        } else {
          Remove-Item -LiteralPath $pf -Force
          Write-Host "remove: $pf"
        }
      }
    }
  }
  exit 0
}

$skillDirs = Get-ChildItem -LiteralPath (Join-Path $RootDir "skills") -Directory | Where-Object {
  Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md")
}
$skillNames = @($skillDirs | ForEach-Object { $_.Name })
$agentFiles = Get-ChildItem -LiteralPath (Join-Path $RootDir "agents") -Filter "*.md" -File
$agentNames = @($agentFiles | ForEach-Object { $_.Name })

Ensure-Directory $SharedSkillsDir
Ensure-Directory $ZcodeAgentsDir
Ensure-Directory $AgySkillsDir
Ensure-Directory $AgyAgentsDir
Ensure-Directory (Join-Path $AgyPluginDir "rules")
if (-not $SkipClaudeSkills) {
  Ensure-Directory $ClaudeSkillsDir
  Ensure-Directory $ClaudeAgentsDir
}

# Prevent duplicate skill loading in ZCode and Codex
Prune-OwnedLinks $ZcodeSkillsDir @()
Prune-OwnedLinks $CodexSkillsDir @()

Prune-OwnedLinks $SharedSkillsDir $skillNames
Prune-OwnedLinks $AgySkillsDir $skillNames
Prune-OwnedAgents $ZcodeAgentsDir $agentNames
Prune-OwnedAgents $AgyAgentsDir $agentNames
if (-not $SkipClaudeSkills) {
  Prune-OwnedLinks $ClaudeSkillsDir $skillNames
  Prune-OwnedAgents $ClaudeAgentsDir $agentNames
}

foreach ($dir in $skillDirs) {
  Ensure-Junction $dir.FullName (Join-Path $SharedSkillsDir $dir.Name)
  Ensure-Junction $dir.FullName (Join-Path $AgySkillsDir $dir.Name)
  if (-not $SkipClaudeSkills) {
    Ensure-Junction $dir.FullName (Join-Path $ClaudeSkillsDir $dir.Name)
  }
}

foreach ($af in $agentFiles) {
  Sync-MarkedFile $af.FullName (Join-Path $ZcodeAgentsDir $af.Name) $ManagedAgentMarker "agent"
  Sync-MarkedFile $af.FullName (Join-Path $AgyAgentsDir $af.Name) $ManagedAgentMarker "agent"
  if (-not $SkipClaudeSkills) {
    Sync-MarkedFile $af.FullName (Join-Path $ClaudeAgentsDir $af.Name) $ManagedAgentMarker "agent"
  }
}

Ensure-Directory (Join-Path $HomeDir ".cosmos")
$resolverSrc = Join-Path $RootDir "scripts\cosmos-models.py"
$resolverDst = Join-Path $HomeDir ".cosmos\cosmos-models.py"
if ($DryRun) {
  Write-Host "[dry-run] copy $resolverSrc -> $resolverDst"
} else {
  Copy-Item -LiteralPath $resolverSrc -Destination $resolverDst -Force
  Write-Host "resolver: $resolverDst"
}

Write-AgyManifest
$policySrc = Join-Path $RootDir "rules\AGENTS.md"
Sync-MarkedFile $policySrc (Join-Path $AgyPluginDir "rules\AGENTS.md") $ManagedMarker "policy"

if (-not $SkillsOnly) {
  $targets = @(
    (Join-Path $HomeDir ".claude\CLAUDE.md"),
    (Join-Path $HomeDir ".codex\AGENTS.md"),
    (Join-Path $HomeDir ".zcode\AGENTS.md"),
    (Join-Path $HomeDir ".dsh\AGENTS.md")
  )
  foreach ($dst in $targets) {
    Sync-MarkedFile $policySrc $dst $ManagedMarker "policy"
  }
}

Write-Host ""
Write-Host "Installed $($skillNames.Count) skills and $($agentNames.Count) agents from $RootDir"
Write-Host "  Shared skills (Codex/ZCode/Cindy/DSH): $SharedSkillsDir"
Write-Host "  ZCode agents:                          $ZcodeAgentsDir"
if (-not $SkipClaudeSkills) {
  Write-Host "  Claude Code skills & agents:           $ClaudeSkillsDir, $ClaudeAgentsDir"
} else {
  Write-Host "  Claude Code skills & agents:           skipped (-SkipClaudeSkills)"
}
Write-Host "  AGY plugin bundle:                     $AgyPluginDir"
Write-Host "  Model resolver CLI:                    $resolverDst"
$modelsFile = Join-Path $HomeDir ".cosmos\models.toml"
if (Test-Path -LiteralPath $modelsFile) {
  Write-Host "  Multi-model config:                    $modelsFile (kept)"
} else {
  Write-Host "  Multi-model config:                    not yet created (run /setup-cosmos or python ~/.cosmos/cosmos-models.py set)"
}
