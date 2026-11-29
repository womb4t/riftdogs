"""Every per-platform detail of the game, in one place: where files live, the instance lock, finding SDL and a
font, notifications, opening files, running the installer and restarting after an update.

Each function takes `system`, defaulting to sys.platform, so any platform's answer can be checked on any machine.
Nothing else in the game asks which platform it runs on."""
import ctypes.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000   # Windows: start a console program without opening a console window
HERE = Path(__file__).resolve().parent


def current(system=None):
    """sys.platform, or the platform a caller asks about ('linux', 'darwin' or 'win32')."""
    return sys.platform if system is None else system


_system = current


def data_home(system=None):
    """The folder holding riftdogs/ (game files and save). The XDG variable wins everywhere, so tests can redirect it."""
    if os.environ.get('XDG_DATA_HOME'): return Path(os.environ['XDG_DATA_HOME'])
    if _system(system) == 'win32': return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData'/'Local')
    return Path.home()/'.local/share'


def config_home(system=None):
    """The folder holding riftdogs/connection.json and the token."""
    if os.environ.get('XDG_CONFIG_HOME'): return Path(os.environ['XDG_CONFIG_HOME'])
    if _system(system) == 'win32': return Path(os.environ.get('APPDATA') or Path.home()/'AppData'/'Roaming')
    return Path.home()/'.config'


def lock(file, system=None):
    """Take an exclusive lock on an open file without waiting; OSError when another process holds it."""
    if _system(system) == 'win32':
        import msvcrt
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)   # byte 0; released when the file closes
    else:
        import fcntl
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _version_key(folder):
    return tuple(int(n) for n in re.findall(r'\d+', folder.name))


def sdl_library(name, system=None, game_dir=None):
    """What to hand ctypes.CDLL for SDL2 or SDL2_ttf."""
    if _system(system) == 'win32':
        # install-windows.ps1 puts the DLLs in runtime/sdl-<SDL version>-ttf-<ttf version>/; take the newest.
        runtime = Path(game_dir or HERE)/'runtime'
        found = sorted((d for d in runtime.glob('sdl-*') if (d/f'{name}.dll').is_file()), key=_version_key)
        return str(found[-1]/f'{name}.dll') if found else f'{name}.dll'
    if _system(system) != 'darwin':
        # Linux. find_library sees a library only through gcc, binutils or a libSDL2.so link, which come with the
        # -dev/-devel packages players don't have: Debian and Fedora ship just the runtime soname, libSDL2-2.0.so.0.
        for candidate in (ctypes.util.find_library(name), f'lib{name}-2.0.so.0', f'lib{name}.so'):
            if candidate and _loads(candidate): return candidate
        return f'lib{name}-2.0.so.0'
    # The macOS app carries its own SDL frameworks; Homebrew installs outside the default dyld path.
    bundled = Path(os.environ.get('RIFTDOGS_FRAMEWORKS', '/nonexistent'))/f'{name}.framework'/name
    if bundled.exists(): return str(bundled)
    found = ctypes.util.find_library(name)
    if found: return found
    for folder in ('/opt/homebrew/lib', '/usr/local/lib'):
        candidate = Path(folder)/f'lib{name}.dylib'
        if candidate.exists(): return str(candidate)
    return f'lib{name}.so'


def _loads(library):
    """Whether the dynamic loader can open this library (it stays loaded: the game opens it next anyway)."""
    try: ctypes.CDLL(library)
    except OSError: return False
    return True


def font_candidates(system=None):
    """Monospace fonts to try, in order."""
    if _system(system) == 'win32':
        windir = os.environ.get('WINDIR', 'C:/Windows').replace('\\', '/')
        return list(dict.fromkeys([f'{windir}/Fonts/consola.ttf', 'C:/Windows/Fonts/consola.ttf']))
    return ['/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf',      # Omarchy
            '/usr/share/fonts/TTF/DejaVuSansMono.ttf',                      # Arch, Manjaro, EndeavourOS
            '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',          # Debian, Ubuntu, Mint, Pop!_OS
            '/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf',   # Fedora
            '/usr/share/fonts/dejavu/DejaVuSansMono.ttf',                   # older Fedora and others
            '/usr/share/fonts/truetype/DejaVuSansMono.ttf',                 # openSUSE
            '/System/Library/Fonts/Menlo.ttc', '/System/Library/Fonts/Monaco.ttf', '/Library/Fonts/Andale Mono.ttf', '/System/Library/Fonts/Supplemental/Andale Mono.ttf']


# Where Linux keeps fonts, searched for DejaVu Sans Mono when fontconfig's fc-list isn't there to ask.
FONT_FOLDERS = ('/usr/share/fonts', '/usr/local/share/fonts', str(Path.home()/'.local/share/fonts'), str(Path.home()/'.fonts'))
_SCALABLE = ('.ttf', '.otf', '.ttc')
_STYLED = re.compile(r'(?i)bold|italic|oblique|light|thin|black|condensed')


def find_font(system=None):
    """The monospace font the game draws with, or None. The known paths first; then, on Linux, fontconfig's
    scalable monospace fonts (DejaVu Sans Mono if it's among them), or a search of the font folders without it."""
    found = next((p for p in font_candidates(system) if Path(p).is_file()), None)
    if found or _system(system) in ('win32', 'darwin'): return found
    fc_list = shutil.which('fc-list')
    if fc_list:
        try:
            listing = subprocess.run([fc_list, ':spacing=mono:scalable=true', 'file', '--format=%{file}\\n'], capture_output=True,
                                     text=True, timeout=20, check=False).stdout
        except (OSError, subprocess.SubprocessError): listing = ''
        fonts = [f for f in listing.splitlines() if f.lower().endswith(_SCALABLE) and Path(f).is_file()]
        # DejaVu Sans Mono if it's there, else a plain (not bold or italic) face.
        fonts.sort(key=lambda f: (Path(f).name != 'DejaVuSansMono.ttf', bool(_STYLED.search(Path(f).name)), f))
        return fonts[0] if fonts else None
    for folder in FONT_FOLDERS:
        for root, _, files in os.walk(folder):
            if 'DejaVuSansMono.ttf' in files: return str(Path(root)/'DejaVuSansMono.ttf')
    return None


def notify(title, text, system=None):
    """A desktop notification where there is a simple way to send one; nothing on Windows."""
    system = _system(system)
    if system == 'win32': return
    if shutil.which('notify-send'): subprocess.run(['notify-send', title, text], check=False)
    elif system == 'darwin':
        subprocess.run(['osascript', '-e', 'on run argv', '-e', 'display notification (item 1 of argv) with title "Riftdogs"', '-e', 'end run', text], check=False)


def open_path(path, system=None):
    """Open a file with the system's own viewer. OSError when there is none."""
    system = _system(system)
    if system == 'win32': os.startfile(str(path))
    else: subprocess.Popen(['open' if system == 'darwin' else 'xdg-open', str(path)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def installer_command(source, system=None):
    """The command that reinstalls the game from the folder `source`."""
    system, source = _system(system), Path(source)
    if system == 'win32':
        return ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(source/'install-windows.ps1')]
    return ['bash', str(source/('install-mac.sh' if system == 'darwin' else 'install.sh'))]


def private_file(info, system=None):
    """Whether os.lstat `info` is a regular file only this user can read. On POSIX: owned by this user, mode 600.
    Windows has no owner uid or mode bits to check (st_mode is always 666 or 444); a file there is private by
    its folder's per-user ACL (the profile, %APPDATA% or %LOCALAPPDATA%, lets in only the user, SYSTEM and
    Administrators), so only regular is checked."""
    import stat
    if not stat.S_ISREG(info.st_mode): return False
    if _system(system) == 'win32': return True
    return info.st_uid == os.geteuid() and not info.st_mode & 0o077


def sync_folder(path, system=None):
    """fsync a folder, so a file just linked or renamed into it survives a crash. Windows cannot open a folder
    for this; NTFS journals the rename itself."""
    if _system(system) == 'win32': return
    fd = os.open(path, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)


def pure_python_signatures(system=None):
    """Whether release signatures are checked by sshsig.py instead of ssh-keygen: on Windows, whose OpenSSH may
    predate `ssh-keygen -Y verify` (Windows 10 shipped 8.1 for years) or be missing."""
    return _system(system) == 'win32'


def quiet_process(system=None):
    """Popen keyword arguments so a child process opens no window."""
    return {'creationflags': CREATE_NO_WINDOW} if _system(system) == 'win32' else {}


def restart(argv, system=None):
    """Replace this game with a fresh copy given argv (argv[0] is the interpreter's name)."""
    if _system(system) == 'win32':
        # os.execv on Windows starts the new process and exits without waiting, which loses its window: start it plainly.
        subprocess.Popen([sys.executable, *argv[1:]], **quiet_process(system))
        sys.exit(0)
    os.execv(sys.executable, argv)


class _CrashLog:
    """A stand-in for a missing stderr: opens crash.log only when something is written."""
    def __init__(self, path):
        self.path, self.file = path, None

    def write(self, text):
        if self.file is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.file = self.path.open('a', encoding='utf-8')
        return self.file.write(text)

    def flush(self):
        if self.file: self.file.flush()

    def close(self):
        if self.file: self.file.close()
        self.file = None


def prepare(system=None):
    """Called first by the game. On Windows: UTF-8 for the processes it starts, and, under pythonw.exe (no console),
    errors written to crash.log beside the save instead of nowhere."""
    if _system(system) != 'win32': return
    os.environ['PYTHONUTF8'] = '1'
    if sys.stderr is None: sys.stderr = _CrashLog(data_home(system)/'riftdogs'/'crash.log')


def manual_update_hint(system=None):
    """The lines the Updates screen gives for updating by hand."""
    if _system(system) == 'win32':
        return ('Saved games are preserved. To update by hand:\n'
                '    Run the install line from your invite again in PowerShell.')
    return ('Saved games are preserved. To update by hand, in a terminal:\n'
            '    python3 update.py\n'
            '\n'
            'Or run the installed updater:\n'
            '    python3 "${XDG_DATA_HOME:-$HOME/.local/share}/riftdogs/update.py"\n'
            '\n'
            'The updater requires a clean main branch and stops on local edits.\n'
            'It fetches the official repository, then reruns the installer.')
