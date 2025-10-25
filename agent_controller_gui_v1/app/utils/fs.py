
import os
import shutil
from glob import glob

FOLDERS = ["tasks","in_progress","in_review","review_progress","manual_review","completed"]

def ensure_hierarchy(root: str):
    os.makedirs(root, exist_ok=True)
    for f in FOLDERS:
        os.makedirs(os.path.join(root, f), exist_ok=True)
    os.makedirs(os.path.join(root, ".state"), exist_ok=True)
    os.makedirs(os.path.join(root, "templates"), exist_ok=True)

def scan_hierarchy(root: str):
    out = {}
    for f in FOLDERS:
        d = os.path.join(root, f)
        try:
            files = [x for x in os.listdir(d) if os.path.isfile(os.path.join(d,x))]
        except FileNotFoundError:
            files = []
        out[f] = files
    return out

def _norm(p: str) -> str:
    return p.replace('\\','/')

def pick_next_file(directory: str, ext=(".yml",".yaml")):
    if not os.path.isdir(directory):
        return None
    for name in sorted(os.listdir(directory)):
        if name.lower().endswith(ext):
            # try to claim via .lock create
            lock_path = os.path.join(directory, name + ".lock")
            try:
                fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                return os.path.join(directory, name)
            except FileExistsError:
                continue
    return None

def release_lock(path: str):
    lock = path + ".lock"
    try:
        os.remove(lock)
    except FileNotFoundError:
        pass

def move_file(src_path: str, dst_dir: str):
    os.makedirs(dst_dir, exist_ok=True)
    base = os.path.basename(src_path)
    dst_path = os.path.join(dst_dir, base)
    if os.path.exists(dst_path):
        root, ext = os.path.splitext(base)
        i = 1
        while True:
            candidate = os.path.join(dst_dir, f"{root}_{i}{ext}")
            if not os.path.exists(candidate):
                dst_path = candidate
                break
            i += 1
    shutil.move(src_path, dst_path)
    # release lock in new location name
    release_lock(os.path.join(os.path.dirname(src_path), base))
    return dst_path

def norm_json_path(p: str) -> str:
    return _norm(p)
