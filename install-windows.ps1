# Install Riftdogs on Windows 10 or 11 (64-bit) for this user: no admin rights, nothing to install first.
#   irm https://raw.githubusercontent.com/womb4t/riftdogs/main/install-windows.ps1 | iex
# Everything the game needs (a private Python, SDL2 and SDL2_ttf) goes in %LOCALAPPDATA%\riftdogs\runtime.
# Running it again repairs the install in place; the saved game and settings are kept.
#
# Pasted into PowerShell this runs in the player's own window, so it lives in a script block (its variables and
# settings stay inside) and stops with `throw`, never `exit`, which would close that window. Run with -File (as
# the game's updater does), a `throw` ends it with exit code 1.
& {
  param($scriptPath)
  $ErrorActionPreference = 'Stop'
  $ProgressPreference = 'SilentlyContinue'   # the progress bar makes downloads many times slower in PowerShell 5.1

  if ($env:OS -ne 'Windows_NT') { throw 'This installer is for Windows. On Linux, use install-linux.sh; on a Mac, install-mac.sh.' }
  if (-not [Environment]::Is64BitOperatingSystem) { throw 'Riftdogs needs 64-bit Windows 10 or 11.' }
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

  # The pinned runtime. Folders are named by version: Windows locks files in use, so an update never
  # overwrites a runtime the running game has open; it reuses a matching one or adds a new one beside it.
  $pythonBuild = 'python-3.12.15-20261003'
  $pythonUrl = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261003/cpython-3.12.15%2B20261003-x86_64-pc-windows-msvc-install_only.tar.gz'
  $pythonSha = '4b6f0beebbb695a0f3ea237b8c3eaa5bd424f47a7bc25b2fbe3a43390c770f08'
  $sdlBuild = 'sdl-2.32.10-ttf-2.24.0'
  $sdlUrl = 'https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-2.32.10-win32-x64.zip'
  $sdlSha = '6cf9706eefd0a4a06dc764007934d428afaf029fabdd408a9e646048c91e18fb'
  $ttfUrl = 'https://github.com/libsdl-org/SDL_ttf/releases/download/release-2.24.0/SDL2_ttf-2.24.0-win32-x64.zip'
  # GitHub lists no digest for this file, so it was measured by Windows CI run 46168937276 (Get-FileHash).
  $ttfSha = '8d72240aafc783d37d6cf960b1a2138e6ca4eb0c1b5b9a9e71ea299d1ef27ef9'

  $root = Join-Path $env:LOCALAPPDATA 'riftdogs'
  $runtime = Join-Path $root 'runtime'
  $work = Join-Path $root '.install-work'
  $tar = Join-Path $env:SystemRoot 'System32\tar.exe'   # Windows' own bsdtar, not another tar on PATH

  function Get-Checked($url, $file, $sha) {
    if (-not $sha) { throw "No checksum is pinned for $url, so it was not downloaded." }
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $sha) {
      Remove-Item -LiteralPath $file -Force
      throw "Download did not match its checksum: $url"
    }
  }

  # tar.exe reads its arguments in the system code page, which may not hold every letter of a user name
  # (an accented or non-Latin name in C:\Users). So it is only given plain relative names, run from inside the folder.
  function Expand-Tar($folder, $archive) {
    Push-Location -LiteralPath $folder
    try {
      & $tar -xzf $archive
      if ($LASTEXITCODE -ne 0) { throw "Could not unpack $archive." }
    } finally { Pop-Location }
  }

  function New-Empty($folder) {
    if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
    New-Item -ItemType Directory -Path $folder | Out-Null
  }

  New-Item -ItemType Directory -Force -Path $runtime | Out-Null
  New-Empty $work
  $savedFromRelease = $env:RIFTDOGS_FROM_RELEASE
  $savedDataHome = $env:XDG_DATA_HOME
  try {
    # 1. Game files: RIFTDOGS_SOURCE, or this script's folder when it holds the game, or else the latest release.
    $here = if ($scriptPath) { Split-Path -Parent $scriptPath } else { '' }
    if ($env:RIFTDOGS_SOURCE) {
      $source = $env:RIFTDOGS_SOURCE
    } elseif ($here -and (Test-Path -LiteralPath (Join-Path $here 'riftdogs.py')) -and (Test-Path -LiteralPath (Join-Path $here 'install.py'))) {
      $source = $here
    } else {
      $tag = (Invoke-RestMethod -UseBasicParsing -Uri 'https://api.github.com/repos/womb4t/riftdogs/releases/latest').tag_name
      if ($tag -notmatch '^v[0-9]+(\.[0-9]+)*$') { throw 'Could not find the latest Riftdogs release.' }
      Write-Host "Downloading Riftdogs $tag..."
      Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/womb4t/riftdogs/archive/refs/tags/$tag.tar.gz" -OutFile (Join-Path $work 'game.tar.gz')
      Expand-Tar $work 'game.tar.gz'
      $found = @(Get-ChildItem -LiteralPath $work -Directory -Filter 'riftdogs-*')
      if ($found.Count -ne 1) { throw 'The release download does not hold a Riftdogs release.' }
      $source = $found[0].FullName
      $env:RIFTDOGS_FROM_RELEASE = '1'   # the download folder is temporary; don't record it as the update source
    }

    # 2. A private Python (python-build-standalone), unless this version is already there.
    $pythonHome = Join-Path $runtime $pythonBuild
    if (-not ((Test-Path -LiteralPath (Join-Path $pythonHome 'python.exe')) -and (Test-Path -LiteralPath (Join-Path $pythonHome 'pythonw.exe')))) {
      Write-Host 'Downloading Python for Riftdogs...'
      $partial = Join-Path $runtime ".partial-$pythonBuild"
      New-Empty $partial
      Get-Checked $pythonUrl (Join-Path $partial 'python.tar.gz') $pythonSha
      Expand-Tar $partial 'python.tar.gz'
      if (-not (Test-Path -LiteralPath (Join-Path $partial 'python\pythonw.exe'))) { throw 'The Python download has no pythonw.exe.' }
      if (Test-Path -LiteralPath $pythonHome) { Remove-Item -LiteralPath $pythonHome -Recurse -Force }
      Move-Item -LiteralPath (Join-Path $partial 'python') -Destination $pythonHome
      Remove-Item -LiteralPath $partial -Recurse -Force
    }
    $python = Join-Path $pythonHome 'python.exe'
    $pythonw = Join-Path $pythonHome 'pythonw.exe'

    # 3. SDL2 and SDL2_ttf: the official 64-bit DLLs from libsdl-org, unless this pair is already there.
    $sdlHome = Join-Path $runtime $sdlBuild
    if (-not ((Test-Path -LiteralPath (Join-Path $sdlHome 'SDL2.dll')) -and (Test-Path -LiteralPath (Join-Path $sdlHome 'SDL2_ttf.dll')))) {
      Write-Host 'Downloading SDL2 and SDL2_ttf...'
      $partial = Join-Path $runtime ".partial-$sdlBuild"
      New-Empty $partial
      foreach ($part in @(@{ url = $sdlUrl; sha = $sdlSha; dll = 'SDL2.dll' }, @{ url = $ttfUrl; sha = $ttfSha; dll = 'SDL2_ttf.dll' })) {
        $zip = Join-Path $work "$($part.dll).zip"
        $unpacked = Join-Path $work $part.dll
        Get-Checked $part.url $zip $part.sha
        Expand-Archive -LiteralPath $zip -DestinationPath $unpacked -Force
        $dll = @(Get-ChildItem -LiteralPath $unpacked -Recurse -File -Filter $part.dll)
        if ($dll.Count -ne 1) { throw "$($part.dll) was not found in the download." }
        Copy-Item -LiteralPath $dll[0].FullName -Destination $partial
      }
      if (Test-Path -LiteralPath $sdlHome) { Remove-Item -LiteralPath $sdlHome -Recurse -Force }
      Move-Item -LiteralPath $partial -Destination $sdlHome
    }

    # 4. Game files into %LOCALAPPDATA%\riftdogs (XDG_DATA_HOME unset, so the game's data home is LOCALAPPDATA).
    $env:XDG_DATA_HOME = $null
    & $python -X utf8 (Join-Path $source 'install.py')
    if ($LASTEXITCODE -ne 0) { throw 'Installing the game files failed.' }

    # 5. The Start menu shortcut (saved over any earlier one, so there is only ever one).
    $shortcut = Join-Path ([Environment]::GetFolderPath('Programs')) 'Riftdogs.lnk'
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
    $link.TargetPath = $pythonw
    $link.Arguments = '-X utf8 "' + (Join-Path $root 'riftdogs.py') + '"'
    $link.WorkingDirectory = $root
    $link.IconLocation = (Join-Path $root 'assets\riftdogs.ico') + ',0'
    $link.Description = 'Trade, haul and fight across a living galaxy'
    $link.Save()

    # 6. Older runtimes. A folder still in use (the game that started this update) can't be renamed, so it is
    # left whole for a later install to remove, never half deleted.
    foreach ($old in @(Get-ChildItem -LiteralPath $runtime -Directory)) {
      if ($old.Name -eq $pythonBuild -or $old.Name -eq $sdlBuild) { continue }
      try {
        $trash = $old.FullName
        if (-not $old.Name.StartsWith('.trash-')) {
          $trash = Join-Path $runtime ('.trash-' + [guid]::NewGuid().ToString('N'))
          Rename-Item -LiteralPath $old.FullName -NewName (Split-Path -Leaf $trash)
        }
        Remove-Item -LiteralPath $trash -Recurse -Force
      } catch { }
    }
  } finally {
    $env:RIFTDOGS_FROM_RELEASE = $savedFromRelease
    $env:XDG_DATA_HOME = $savedDataHome
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
  }
  Write-Host 'Riftdogs is installed. Open it from the Start menu.'
} $PSCommandPath
