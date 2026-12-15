# SPDX-License-Identifier: Apache-2.0
# Windows 10/11 desktop installer. Run in PowerShell; no tests are run.
[CmdletBinding()]
param(
    [string]$Prefix = "$env:LOCALAPPDATA\CRAW\bin",
    [string]$SourceRoot = "$env:LOCALAPPDATA\CRAW\src",
    [string]$Owner = 'matthew777777',
    [string]$Ref = 'main',
    [switch]$NoDeps,
    [switch]$NoMount
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
# PowerShell 7 can make every non-zero native exit a terminating error (a
# profile may enable this). The checks below read $LASTEXITCODE themselves and
# expect non-zero codes (merge-base, WinGet no-ops), so turn it off here.
$PSNativeCommandUseErrorActionPreference = $false
function Invoke-Checked([string]$Program, [string[]]$Arguments, [int[]]$Success = @(0)) {
    # Native tools write progress and diagnostics to stderr. Redirecting that
    # stream (as the cmake log below does) turns each line into an error
    # record, which the caller's $ErrorActionPreference='Stop' escalates into
    # a terminating error before $LASTEXITCODE can be checked. Treat stderr as
    # data here and decide success by the exit code only.
    $ErrorActionPreference = 'Continue'
    if ($Program -eq 'cmake' -and $script:BuildLog) {
        & $Program @Arguments *>> $script:BuildLog
    } else {
        & $Program @Arguments
    }
    if ($LASTEXITCODE -notin $Success) {
        $detail = if ($script:BuildLog) { " Build details: $script:BuildLog." } else { "" }
        throw "$Program failed (exit $LASTEXITCODE).$detail Fix the reported problem, then rerun this command."
    }
}
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Install-Package([string]$Id, [string[]]$Extra = @()) {
    Write-Host "Installing $Id ..."
    & winget install --exact --id $Id --accept-package-agreements --accept-source-agreements --disable-interactivity @Extra
    # WinGet may report a no-op as an error; check required tools below.
    if ($LASTEXITCODE -notin @(0, -1978335189, 3010)) {
        throw "Could not install $Id (exit $LASTEXITCODE). Complete any Windows installation prompts, then rerun."
    }
    Refresh-Path
}
try {
    if (-not $env:LOCALAPPDATA) { throw 'This installer needs Windows. On Mac or Linux, use install.sh.' }
    $localSource = $false
    if ($PSScriptRoot -and -not $PSBoundParameters.ContainsKey('SourceRoot')) {
        $candidate = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
        if ((Test-Path "$candidate\CinematicRAWStudio-Encoder") -and (Test-Path "$candidate\CinematicRAWStudio-Decoder") -and (Test-Path "$candidate\CinematicRAWStudio-TUI")) {
            $SourceRoot = $candidate; $localSource = $true
        }
    }
    if (-not $NoDeps) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw 'Install App Installer from the Microsoft Store (https://aka.ms/getwinget), then run this same command again.'
        }
        foreach ($item in @(@('git','Git.Git'), @('cmake','Kitware.CMake'), @('ffmpeg','Gyan.FFmpeg'), @('adb','Google.PlatformTools'))) {
            if (-not (Get-Command $item[0] -ErrorAction SilentlyContinue)) { Install-Package $item[1] }
        }
        $python = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
        if (-not (Test-Path $python)) { Install-Package 'Python.Python.3.13' @('--scope','user') }
        $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
        $vs = if (Test-Path $vswhere) { & $vswhere -version '[17.0,18.0)' -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath }
        if (-not $vs) {
            $existingVs = if (Test-Path $vswhere) { & $vswhere -latest -version '[17.0,18.0)' -products '*' -property installationPath }
            if ($existingVs) {
                $setup = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\setup.exe"
                Invoke-Checked $setup @('modify','--installPath',"$existingVs",'--passive','--norestart','--add','Microsoft.VisualStudio.Workload.VCTools','--includeRecommended') @(0, 3010)  # 3010: done, reboot pending
            } else {
                Install-Package 'Microsoft.VisualStudio.2022.BuildTools' @('--override', '--wait --passive --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended')
            }
        }
        if (-not $NoMount -and -not (Test-Path "${env:ProgramFiles(x86)}\WinFsp\inc\fuse\fuse.h")) {
            Install-Package 'WinFsp.WinFsp' @('--force', '--override', '/passive /norestart ADDLOCAL=ALL')
        }
    }
    $python = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
    if (-not (Test-Path $python)) {
        $python = (Get-Command python -ErrorAction SilentlyContinue).Source
        if (-not $python -or $python -like '*WindowsApps*') { throw 'Python 3 is missing. Rerun without -NoDeps.' }
    }
    foreach ($program in @('git','cmake')) {
        if (-not (Get-Command $program -ErrorAction SilentlyContinue)) { throw "$program is missing. Rerun without -NoDeps." }
    }
    New-Item -ItemType Directory -Force $Prefix | Out-Null
    New-Item -ItemType Directory -Force $SourceRoot | Out-Null
    if (-not $localSource) {
        foreach ($part in @('Spec','Encoder','Decoder','TUI')) {
            $repo = Join-Path $SourceRoot "CinematicRAWStudio-$part"
            if (Test-Path $repo) {
                if (-not (Test-Path "$repo\.git")) { throw "$repo already exists. Choose another -SourceRoot." }
                $dirty = & git -C $repo status --porcelain
                if ($LASTEXITCODE -ne 0 -or $dirty) { throw "$repo has local changes. Choose another -SourceRoot to keep them safe." }
                # Older clones are shallow (--depth 1): their FETCH_HEAD is a
                # parentless root, so --ff-only merge fails with "refusing to
                # merge unrelated histories" once upstream moves. Unshallow
                # those first (these repos are a few MB of history).
                if ((& git -C $repo rev-parse --is-shallow-repository) -eq 'true') {
                    Invoke-Checked git @('-C',$repo,'fetch','--unshallow','origin',$Ref)
                } else {
                    Invoke-Checked git @('-C',$repo,'fetch','origin',$Ref)
                }
                # Test ancestry instead of attempting the merge: a failing
                # `git merge` writes "refusing to merge unrelated histories"
                # to stderr, and redirecting that stream under
                # $ErrorActionPreference='Stop' throws before the fallback can
                # run (the actual failure users saw). merge-base is silent and
                # returns 0 exactly when --ff-only would succeed.
                & git -C $repo merge-base --is-ancestor HEAD FETCH_HEAD
                if ($LASTEXITCODE -eq 0) {
                    Invoke-Checked git @('-C',$repo,'merge','--ff-only','FETCH_HEAD')
                } else {
                    # Upstream history was rewritten (or the clone has local
                    # commits), so FETCH_HEAD shares no ancestry with HEAD.
                    # The tree was verified clean above and this clone is
                    # managed by this installer, so move it to the fetched tip.
                    Write-Host "Updating $part to the fetched tip (upstream history changed)."
                    Invoke-Checked git @('-C',$repo,'reset','--hard','FETCH_HEAD')
                }
            } else {
                Invoke-Checked git @('clone','--branch',$Ref,"https://github.com/$Owner/CinematicRAWStudio-$part.git",$repo)
            }
        }
    }
    $script:BuildLog = Join-Path $env:LOCALAPPDATA 'CRAW\install.log'
    New-Item -ItemType Directory -Force (Split-Path $script:BuildLog -Parent) | Out-Null
    # *>> appends UTF-16LE on Windows PowerShell 5.1 and UTF-8 (no BOM) on
    # PowerShell 7; seed the log (with BOM) in the matching encoding so
    # cmake's output appended below does not corrupt it (mixed-encoding log).
    $logEncoding = if ($PSVersionTable.PSVersion.Major -ge 7) { [Text.Encoding]::UTF8 } else { [Text.Encoding]::Unicode }
    [IO.File]::WriteAllText($script:BuildLog, "CRAW desktop build`r`n", $logEncoding)
    $spec = Join-Path $SourceRoot 'CinematicRAWStudio-Spec'
    if (-not (Test-Path "$spec\scripts\desktop\craw.py")) { throw 'The selected branch does not contain the desktop installer. Use the published branch or a local checkout.' }
    $mount = if ($NoMount) { 'OFF' } else { 'ON' }
    foreach ($part in @('Encoder','Decoder','TUI')) {
        Write-Host "Building CRAW $part. The first installation takes a few minutes."
        $repo = Join-Path $SourceRoot "CinematicRAWStudio-$part"
        $build = Join-Path $repo 'build-desktop-install-windows'
        $options = @('-S',$repo,'-B',$build,'-G','Visual Studio 17 2022','-A','x64','-DCRAW_BUILD_TESTS=OFF')
        if ($part -eq 'Decoder') { $options += @("-DCRAW_BUILD_MOUNT=$mount", "-DCRAW_REQUIRE_MOUNT=$mount") }
        Invoke-Checked cmake $options
        $targets = switch ($part) {
            Encoder { @('craw_enc','craw_bench') }
            Decoder { @('craw_dec','craw2dng','craw_compact'); if (-not $NoMount) { 'craw_mount' } }
            TUI { @('craw-tui') }
        }
        Invoke-Checked cmake (@('--build',$build,'--config','Release','--parallel','4','--target') + $targets)
        foreach ($binary in $targets) { Copy-Item -Force "$build\Release\$binary.exe" $Prefix }
    }
    # The WinFsp DLL must be beside the executable when delay-loaded.
    if (-not $NoMount) {
        $dll = "${env:ProgramFiles(x86)}\WinFsp\bin\winfsp-x64.dll"
        if (-not (Test-Path $dll)) { throw 'WinFsp runtime is missing. Repair WinFsp, then rerun.' }
        Copy-Item -Force $dll $Prefix
    }
    Copy-Item -Force "$spec\scripts\desktop\craw.py" $Prefix
    # cmd.exe reads a batch file in the console code page, not the encoding it
    # is written in, so a non-ASCII user name in the path breaks it. Refer to
    # the profile folders through their variables instead of spelling them out.
    $pythonBatch = $python.Replace('%','%%')
    foreach ($var in @('LOCALAPPDATA','USERPROFILE')) {
        $root = [Environment]::GetEnvironmentVariable($var)
        if ($root -and $python.StartsWith($root.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
            $pythonBatch = "%$var%" + $python.Substring($root.TrimEnd('\').Length).Replace('%','%%'); break
        }
    }
    foreach ($name in @('craw','craw-mount','craw-unmount','craw-pull')) {
        $action = switch ($name) { 'craw-mount' { 'mount ' }; 'craw-unmount' { 'unmount ' }; 'craw-pull' { 'pull ' }; default { '' } }
        $body = "@echo off`r`n`"$pythonBatch`" `"%~dp0craw.py`" $action%*`r`nexit /b %errorlevel%`r`n"
        [IO.File]::WriteAllText((Join-Path $Prefix "$name.cmd"), $body, [Text.Encoding]::Default)
    }
    $userPath = [Environment]::GetEnvironmentVariable('Path','User')
    if ($Prefix -notin ($userPath -split ';')) { [Environment]::SetEnvironmentVariable('Path', "$Prefix;$userPath", 'User') }
    Refresh-Path
    $menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'CRAW Studio.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($menu)
    $shortcut.TargetPath = $env:ComSpec
    $shortcut.Arguments = '/k ""' + (Join-Path $Prefix 'craw.cmd') + '" tui"'
    $shortcut.WorkingDirectory = [Environment]::GetFolderPath('UserProfile')
    $shortcut.Save()
    # Offer Open With without replacing the user's default application.
    $classes = 'HKCU:\Software\Classes'
    New-Item -Force "$classes\CRAW.Take\shell\open\command" | Out-Null
    Set-Item "$classes\CRAW.Take" -Value 'CRAW Studio'
    Set-Item "$classes\CRAW.Take\shell\open\command" -Value ('"' + $python + '" "' + (Join-Path $Prefix 'craw.py') + '" mount "%1"')
    New-Item -Force "$classes\.craw\OpenWithProgids" | Out-Null
    New-ItemProperty -Force "$classes\.craw\OpenWithProgids" -Name 'CRAW.Take' -PropertyType String -Value '' | Out-Null
    Write-Host "`nInstalled. Open a new terminal and type: craw"
    Write-Host 'Or open CRAW Studio from the Start menu.'
    Write-Host 'craw mount "take.craw"     Open for Resolve'
    Write-Host 'craw unmount               Close mounted takes'
    Write-Host 'craw export "take.craw"    Save CinemaDNG and audio'
    Write-Host 'craw pull --mount          Copy and open the newest phone take'
} catch {
    Write-Error "CRAW: $_"
    exit 1
}
