import re, subprocess, sys
from pathlib import Path
from typing import Tuple

FORBIDDEN_PATTERNS = [r":\\", r"^\\\\", r"\.\.[/\\]"]

def _is_safe_command(cmd: str) -> bool:
    if not cmd: return True
    for pat in FORBIDDEN_PATTERNS:
        if re.search(pat, cmd, flags=re.IGNORECASE|re.MULTILINE): return False
    return True

def run_powershell(code: str, base_dir: Path) -> Tuple[int, str]:
    if not _is_safe_command(code): return 1, "Blocked: unsafe absolute paths or parent traversal detected."
    ps_header = """$ErrorActionPreference = 'Stop'
$Base = [IO.Path]::GetFullPath('{{BASE}}')
function Assert-InSandbox([string]$p) {
  if (-not $p) { return }
  try { $full = [IO.Path]::GetFullPath((Join-Path (Get-Location) $p)) } catch { $full = $p }
  if (-not $full.StartsWith($Base, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Path outside sandbox: $full"
  }
}
Set-Location -Path "$Base"
Set-Alias -Name __SetContent -Value Set-Content
function Set-Content { param([Parameter(ValueFromRemainingArguments=$true)] $args) if ($args.Count -gt 0) { Assert-InSandbox $args[-1]; } __SetContent @args }
Set-Alias -Name __NewItem -Value New-Item
function New-Item { param([Parameter(ValueFromRemainingArguments=$true)] $args) if ($args.Count -gt 0) { Assert-InSandbox $args[-1]; } __NewItem @args }
Set-Alias -Name __RemoveItem -Value Remove-Item
function Remove-Item { param([Parameter(ValueFromRemainingArguments=$true)] $args) if ($args.Count -gt 0) { Assert-InSandbox $args[-1]; } __RemoveItem @args }
Set-Alias -Name __MoveItem -Value Move-Item
function Move-Item { param([Parameter(ValueFromRemainingArguments=$true)] $args) if ($args.Count -gt 0) { Assert-InSandbox $args[-1]; } __MoveItem @args }
Set-Alias -Name __CopyItem -Value Copy-Item
function Copy-Item { param([Parameter(ValueFromRemainingArguments=$true)] $args) if ($args.Count -gt 0) { Assert-InSandbox $args[-1]; } __CopyItem @args }""".replace("{{BASE}}", str(base_dir))
    ps_cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_header + "\n" + (code or "")]
    proc = subprocess.Popen(ps_cmd, cwd=str(base_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out, _ = proc.communicate()
    return proc.returncode, out

def run_python(code: str, base_dir: Path) -> Tuple[int, str]:
    base_dir_str = str(base_dir)
    prelude = f"""
import builtins, os, shutil, io, sys
from pathlib import Path
BASE = Path(r"{base_dir_str}").resolve()
def _assert(path):
    p = (BASE / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    if not str(p).lower().startswith(str(BASE).lower()):
        raise PermissionError("Path outside sandbox: " + str(p))
    return p
_open = builtins.open
def safe_open(file, *a, **kw):
    p = _assert(file)
    return _open(p, *a, **kw)
builtins.open = safe_open
def _wrap1(fn):
    def inner(src, *a, **kw): return fn(_assert(src), *a, **kw)
    return inner
def _wrap2(fn):
    def inner(src, dst, *a, **kw): return fn(_assert(src), _assert(dst), *a, **kw)
    return inner
shutil.copy = _wrap2(shutil.copy); shutil.copy2 = _wrap2(shutil.copy2); shutil.copytree = _wrap2(shutil.copytree)
shutil.move = _wrap2(shutil.move); shutil.rmtree = _wrap1(shutil.rmtree)
os.remove = _wrap1(os.remove); os.unlink = _wrap1(os.unlink); os.replace = _wrap2(os.replace); os.rename = _wrap2(os.rename)
os.chdir(str(BASE)); sys.path.insert(0, str(BASE))
"""
    proc = subprocess.Popen([sys.executable, "-c", prelude + "\n# User code\n" + (code or "") + "\n"],
                            cwd=str(base_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out, _ = proc.communicate()
    return proc.returncode, out
