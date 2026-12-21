"""Build a versioned ZIP from a clean Git checkout and verify it against the commit."""
import hashlib
import io
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
PREFIX = "checkmate/"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def build():
    if git("status", "--porcelain", "--untracked-files=normal").strip():
        raise SystemExit("工作区有未提交的改动，请先核对文件，再按需提交。")
    revision = git("rev-parse", "HEAD").decode().strip()
    names = git("ls-tree", "-r", "--name-only", "-z", revision).decode().split("\0")
    expected = {PREFIX + name for name in names if name}
    data = git("archive", "--format=zip", "--prefix=" + PREFIX, revision)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = [item.filename for item in archive.infolist() if not item.is_dir()]
        if set(files) != expected or len(files) != len(expected):
            raise SystemExit("压缩包清单与提交不一致。")
        for filename in files:
            content = git("cat-file", "blob", revision + ":" + filename[len(PREFIX):])
            if content != archive.read(filename):
                raise SystemExit("压缩包内容不一致，文件为 " + filename)
    target = ROOT.parent / ("checkmate-" + revision[:7] + ".zip")
    try:
        with target.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        if target.read_bytes() != data:
            raise SystemExit("同名文件内容不同，已保留原件。请先移走同名文件。")
    print(f"{target.name}  {len(files)} 个文件\ncommit  {revision}")
    print("SHA-256 ", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    build()
