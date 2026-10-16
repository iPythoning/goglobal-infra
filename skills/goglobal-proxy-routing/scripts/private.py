#!/usr/bin/env python3
"""Private config directory shared by every script: ~/.config/goglobal-proxy (or $GGPR_HOME).

Layout (dir 0700; files 0600; Windows: current-user-only NTFS ACL via vps/windows.py):
  answers.yaml   values.env   state.json   vps/<name>/   keys/   cfg-hub/   reports/
Never inside the skill directory or a Git work tree. Never prints secret values.
"""
import os, re, shutil, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
if os.name == "nt":
    sys.path.insert(0, str(HERE / "vps"))
    import windows as win  # noqa: E402
SUBDIRS = ("vps", "keys", "cfg-hub", "reports")


def config_dir():
    return Path(os.environ.get("GGPR_HOME") or Path.home() / ".config" / "goglobal-proxy").expanduser().absolute()


def assert_outside_repo(path):
    """Refuse private files inside the skill directory or any Git work tree."""
    p = Path(path).expanduser().absolute()
    try:
        r = p.resolve()
    except OSError:
        r = p
    if r == SKILL or SKILL in r.parents:
        raise ValueError("refusing to store private data inside the skill directory")
    for parent in [r, *r.parents]:
        if (parent / ".git").exists():
            raise ValueError(f"refusing to store private data inside a Git work tree ({parent})")
    if p.is_symlink() or p.parent.is_symlink():
        raise ValueError(f"refusing a linked path: {p}")
    return p


def ensure_dir(path=None):
    d = assert_outside_repo(path or config_dir())
    new = not d.exists()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "nt":
        if new:
            win.protect(d)
    else:
        os.chmod(d, 0o700)
    return d


def ensure_layout():
    root = ensure_dir()
    for s in SUBDIRS:
        ensure_dir(root / s)
    return root


def private_write(path, content, backup=True):
    """Atomically write a private file (0600 / user-only ACL). Keeps <file>.bak-<ts> of a previous version."""
    path = assert_outside_repo(path)
    ensure_dir(path.parent)
    if path.exists() and backup:
        shutil.copy2(path, path.with_name(path.name + ".bak-" + time.strftime("%Y%m%d-%H%M%S")))
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        if os.name == "nt":
            win.protect(tmp)
        else:
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            fd = None
            f.write(content)
        os.replace(tmp, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    except BaseException:
        if fd is not None:
            os.close(fd)
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return path


def assert_private(path):
    p = Path(path)
    if os.name == "nt":
        win.assert_private(p)
    else:
        st = p.stat()
        if st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise ValueError(f"{p} must be owned by you with mode 0600")


def read_env(path):
    vals = {}
    if not Path(path).exists():
        return vals
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        vals[k.strip()] = v
    return vals


KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def merge_env(path, updates, backup=True):
    """Set/replace KEY=value lines in a private env file, keeping comments and other keys. Returns changed keys."""
    for k, v in updates.items():
        if not KEY_RE.match(k):
            raise ValueError(f"bad env key {k!r}")
        if any(c in str(v) for c in "\r\n"):
            raise ValueError(f"value for {k} contains a newline")
    path = Path(path)
    lines = open(path, encoding="utf-8").read().splitlines() if path.exists() else []
    seen, changed, out = set(), [], []
    for line in lines:
        k = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if k in updates:
            seen.add(k)
            new = f"{k}={updates[k]}"
            if line != new:
                changed.append(k)
            out.append(new)
        else:
            out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
            changed.append(k)
    if changed or not path.exists():
        private_write(path, "\n".join(out) + "\n", backup=backup and path.exists())
    return changed


def generated_secrets():
    """Values the user never needs to type: generated locally when missing from values.env."""
    import secrets
    return {"CONTROLLER_SECRET": secrets.token_urlsafe(24), "CONTROLLER_PORT": "9090"}


def ensure_generated(values_path):
    have = read_env(values_path)
    add = {k: v for k, v in generated_secrets().items() if not have.get(k)}
    if add:
        merge_env(values_path, add)
    return sorted(add)
