#!/usr/bin/env bash
# Install Riftdogs on Linux, for this user:
#   curl -fsSL https://raw.githubusercontent.com/womb4t/riftdogs/main/install-linux.sh | bash
# It needs Python 3, SDL2, SDL2_ttf and a monospace font from the distribution. When one is missing it installs them
# with the distribution's own package tool (the only step that uses sudo), then checks the game can load each one.
# Running it again repairs or updates the install; the saved game and settings are kept.
#
# Everything is inside main, so bash has read the whole script before anything runs: under `curl | bash` a
# command that reads its input (a package tool asking a question) would otherwise eat the rest of the script.
set -euo pipefail

main() {
  if [[ "$(uname -s)" != Linux ]]; then
    echo 'This installer is for Linux. On a Mac, use install-mac.sh; on Windows, install-windows.ps1.' >&2
    exit 1
  fi
  if [[ "$(id -u)" == 0 ]]; then
    echo 'Run this as yourself, not as root (and without sudo in front). Riftdogs installs for your user,' >&2
    echo 'and asks for your password only if your system needs a package for it.' >&2
    exit 1
  fi

  work="$(mktemp -d)"   # global: the EXIT trap runs after main has returned
  trap 'rm -rf "$work"' EXIT

  # 1. Game files: RIFTDOGS_SOURCE, or this script's folder when it holds the game (a checkout or an unpacked
  #    release, and the game's updater), otherwise the latest release.
  local script_dir source_dir
  script_dir=''   # piped into bash there is no script file, and the folder bash runs in is no guide
  if [[ -n "${BASH_SOURCE[0]:-}" ]]; then script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"; fi
  if [[ -n "${RIFTDOGS_SOURCE:-}" ]]; then
    source_dir="$RIFTDOGS_SOURCE"
  elif [[ -n "$script_dir" && -f "$script_dir/riftdogs.py" && -f "$script_dir/install.py" ]]; then
    source_dir="$script_dir"
  else
    local repo=womb4t/riftdogs tag
    tag="$(curl -fsSL "https://api.github.com/repos/$repo/releases/latest" 2>/dev/null | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -n 1)" || tag=''
    [[ "$tag" =~ ^v[0-9]+(\.[0-9]+)*$ ]] || { echo 'Could not find the latest Riftdogs release.' >&2; exit 1; }
    echo "Downloading Riftdogs $tag..."
    curl -fsSL --retry 3 -o "$work/game.tar.gz" "https://github.com/$repo/archive/refs/tags/$tag.tar.gz"
    tar -xzf "$work/game.tar.gz" -C "$work"
    source_dir="$(find "$work" -maxdepth 1 -type d -name 'riftdogs-*' | head -n 1)"
    [[ -n "$source_dir" && -f "$source_dir/install.py" ]] || { echo 'The release download does not hold a Riftdogs release.' >&2; exit 1; }
    export RIFTDOGS_FROM_RELEASE=1   # the download folder is temporary; don't record it as the update source
  fi

  # 2. Python 3, SDL2, SDL2_ttf and a font, from the distribution, only when the game can't load one already.
  local missing
  missing="$(check_missing "$source_dir")"
  if [[ -n "$missing" ]]; then
    install_packages "$missing"
    missing="$(check_missing "$source_dir")"
    if [[ -n "$missing" ]]; then
      echo "Riftdogs still can't find: $(describe "$missing")." >&2
      echo 'The packages were installed, but the game cannot load them. Please tell us which Linux you use: hello@riftdogs.com' >&2
      exit 1
    fi
  fi

  # 3. Game files and the app launcher entry, into ${XDG_DATA_HOME:-~/.local/share}.
  python3 "$source_dir/install.py"
}

# What the game can't load yet, one per line: python3, SDL2, SDL2_ttf, font. It asks the game's own lookups
# (platforms.py from the files being installed), so what passes here is what the game will find.
check_missing() {
  if ! command -v python3 >/dev/null 2>&1; then printf '%s\n' python3 SDL2 SDL2_ttf font; return; fi
  python3 - "$1" <<'PY' 2>/dev/null || printf '%s\n' python3
import ctypes, sys
from pathlib import Path
if sys.version_info < (3, 9):
    print('python3'); sys.exit()
sys.path.insert(0, sys.argv[1])
import platforms
for name in ('SDL2', 'SDL2_ttf'):
    try: ctypes.CDLL(platforms.sdl_library(name))
    except OSError: print(name)
find = getattr(platforms, 'find_font', None)   # releases before 0.20 only had the list of paths
font = find() if find else next((p for p in platforms.font_candidates() if Path(p).is_file()), None)
if not font: print('font')
PY
}

describe() {  # the missing names, as a person would say them
  local out=() name
  for name in $1; do
    case "$name" in
      python3) out+=('Python 3.9 or later') ;;
      font) out+=('a monospace font (DejaVu Sans Mono)') ;;
      *) out+=("$name") ;;
    esac
  done
  local IFS=,
  echo "${out[*]}" | sed 's/,/, /g'
}

# The distribution, from /etc/os-release: omarchy, steamos, debian, fedora, arch, suse, or unknown.
distribution() {
  local release="${RIFTDOGS_OS_RELEASE:-/etc/os-release}" id='' like=''
  if [[ -r "$release" ]]; then
    id="$(sed -n 's/^ID=//p' "$release" | tr -d '"' | head -n 1)"
    like="$(sed -n 's/^ID_LIKE=//p' "$release" | tr -d '"' | head -n 1)"
  fi
  local words=" $id $like "
  if [[ "$id" == steamos ]]; then echo steamos
  elif [[ "$id" == omarchy ]] || { [[ "$words" == *" arch "* ]] && command -v omarchy >/dev/null 2>&1; }; then echo omarchy
  elif [[ "$words" == *" debian "* || "$words" == *" ubuntu "* ]]; then echo debian
  elif [[ "$words" == *" fedora "* ]]; then echo fedora
  elif [[ "$words" == *" arch "* ]]; then echo arch
  elif [[ "$words" == *" opensuse"* || "$words" == *" suse "* ]]; then echo suse
  else echo unknown
  fi
}

install_packages() {
  local family packages=()
  family="$(distribution)"
  case "$family" in
    debian) packages=(python3 libsdl2-2.0-0 libsdl2-ttf-2.0-0 fonts-dejavu-core) ;;
    fedora) packages=(python3 SDL2 SDL2_ttf dejavu-sans-mono-fonts) ;;   # Fedora 40+ gives sdl2-compat for SDL2
    arch)
      local sdl=sdl2
      if pacman -Q sdl2-compat >/dev/null 2>&1; then sdl=sdl2-compat; fi
      packages=(python "$sdl" sdl2_ttf ttf-dejavu) ;;
    suse) packages=(python3 libSDL2-2_0-0 libSDL2_ttf-2_0-0 dejavu-fonts) ;;
    omarchy)
      local package
      for package in python sdl2-compat sdl2_ttf ttf-dejavu; do
        pacman -Q "$package" >/dev/null 2>&1 && continue
        # JetBrains Mono is already included with Omarchy.
        [[ "$package" == ttf-dejavu && -f /usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf ]] && continue
        packages+=("$package")
      done ;;
  esac

  if [[ "$family" == steamos ]]; then
    echo "Riftdogs needs $(describe "$1"), and SteamOS's system files are read-only, so this installer can't add them." >&2
    echo 'Nothing was changed. A Flatpak for the Steam Deck is planned.' >&2
    exit 1
  fi
  if [[ "$family" == unknown ]]; then
    echo "Riftdogs needs $(describe "$1"), and this installer doesn't know your Linux's package tool." >&2
    echo 'Nothing was changed. Install these with your package manager, then run this again:' >&2
    echo '  Python 3.9 or later, SDL2, SDL2_ttf, and a monospace font such as DejaVu Sans Mono' >&2
    echo '  (on Debian: python3 libsdl2-2.0-0 libsdl2-ttf-2.0-0 fonts-dejavu-core;' >&2
    echo '   on Fedora: python3 SDL2 SDL2_ttf dejavu-sans-mono-fonts).' >&2
    exit 1
  fi
  if [[ "$family" == omarchy ]]; then
    ((${#packages[@]})) && omarchy pkg add "${packages[@]}"
    return 0
  fi

  if ! command -v sudo >/dev/null 2>&1; then
    echo "Riftdogs needs these packages, and sudo isn't installed to add them: ${packages[*]}" >&2
    echo 'Nothing was changed. Install them as root with your package manager, then run this again as yourself.' >&2
    exit 1
  fi
  echo "Installing what Riftdogs needs from your distribution: ${packages[*]}"
  echo 'This uses sudo, so it may ask for your password.'
  case "$family" in
    debian) sudo apt-get update && sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y "${packages[@]}" ;;
    fedora) sudo dnf install -y "${packages[@]}" ;;
    arch) sudo pacman -S --needed --noconfirm "${packages[@]}" ;;
    suse) sudo zypper --non-interactive install "${packages[@]}" ;;
  esac
}

main "$@"
