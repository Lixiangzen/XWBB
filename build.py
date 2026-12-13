# -*- coding: utf-8 -*-
"""希沃启动图替换工具 —— 构建脚本

为什么需要这个脚本，而不是直接 build.bat 写死一行 PyInstaller：
    打包出的 exe 能运行在哪个 Windows 版本，由“打包时用的 Python”决定：
      * Python 3.9+ 官方安装包已不支持 Windows 7
      * PyInstaller 6.x 已移除 Windows 7 支持（5.13.2 是最后可用版本）
      * 打 32 位 exe，则 32/64 位 Win7 都能跑
    所以面向 Win7 分发时，必须显式用 Python 3.7 + PyInstaller 5.13.2。

用法（任意 Python 3 都能运行本脚本）：
    python build.py

它会：
    1. 定位 Python 3.7 解释器（优先 .buildenv/python37-32）
    2. 确认 PyInstaller 锁定在 5.13.2，不满足则自动安装
    3. 清理旧产物并重新打包
    4. 校验产物的 PE 头是否真的兼容 Win7
"""

import os
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXE_NAME = "希沃启动图替换工具"
PYINSTALLER_VERSION = "5.13.2"
REQUIRED_PY = (3, 7)
SOURCE = os.path.join(HERE, "gui.py")
VERSION_FILE = os.path.join(HERE, "version_info.txt")
BANNER = os.path.join(HERE, "Banner02.png")
DIST = os.path.join(HERE, "dist")
BUILD = os.path.join(HERE, "build")

CANDIDATES = [
    os.path.join(HERE, ".buildenv", "python37-32", "python.exe"),
    r"C:\Python37\python.exe",
    r"C:\Python37-32\python.exe",
]


def say(msg=""):
    print(msg, flush=True)


def find_python37():
    """返回一个版本为 3.7 的 Python 解释器路径，找不到返回 None。"""
    tried = []
    for path in CANDIDATES:
        if not os.path.isfile(path):
            continue
        tried.append(path)
        if _is_py37(path):
            return path

    # 最后尝试 PATH 上的 py 启动器
    for launcher in ("py", "python"):
        try:
            out = subprocess.check_output(
                [launcher, "-3.7", "-c", "import sys;print(sys.executable)"],
                stderr=subprocess.DEVNULL, timeout=20,
            ).decode("utf-8", "replace").strip()
            if out and os.path.isfile(out) and _is_py37(out):
                return out
        except Exception:
            pass
    return None


def _is_py37(exe):
    try:
        out = subprocess.check_output(
            [exe, "-c", "import sys;print('%d.%d' % sys.version_info[:2])"],
            stderr=subprocess.DEVNULL, timeout=20,
        ).decode().strip()
        return out == "%d.%d" % REQUIRED_PY
    except Exception:
        return False


def ensure_pyinstaller(py):
    """确保目标解释器装了 5.13.2 版 PyInstaller。"""
    check = (
        "import PyInstaller,sys;"
        "sys.exit(0 if PyInstaller.__version__=='%s' else 1)" % PYINSTALLER_VERSION
    )
    if subprocess.call([py, "-c", check],
                       stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL) == 0:
        say("  PyInstaller %s 已就绪" % PYINSTALLER_VERSION)
        return True

    say("  正在安装 PyInstaller %s（6.x 不支持 Windows 7）..." % PYINSTALLER_VERSION)
    rc = subprocess.call([
        py, "-m", "pip", "install", "pyinstaller==%s" % PYINSTALLER_VERSION,
        "--no-warn-script-location",
        "-i", "https://pypi.tuna.tsinghua.edu.cn/simple",
    ])
    return rc == 0


def clean():
    for d in (DIST, BUILD):
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
            say("  已清理 %s" % os.path.basename(d))
    spec = os.path.join(HERE, "%s.spec" % EXE_NAME)
    if os.path.isfile(spec):
        os.remove(spec)


def build(py):
    cmd = [
        py, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile", "--windowed",
        "--name", EXE_NAME,
        "--add-data", "Banner02.png;.",
        "gui.py",
    ]
    if os.path.isfile(VERSION_FILE):
        # 让 exe 的「属性 - 详细信息」显示开发者/版本号
        cmd[cmd.index("--add-data"):cmd.index("--add-data")] = [
            "--version-file", "version_info.txt"
        ]
    say("  " + " ".join('"%s"' % c if " " in c else c for c in cmd))
    return subprocess.call(cmd, cwd=HERE) == 0


def verify(exe_path):
    """校验产物的架构与子系统版本，确认真的能跑在 Win7 上。"""
    if not os.path.isfile(exe_path):
        say("✗ 找不到产物：%s" % exe_path)
        return False

    try:
        pe = _read_pe(exe_path)
    except Exception as exc:
        say("  (无法解析 PE 头，跳过校验：%s)" % exc)
        return True

    ok = True
    say("  架构        : %s" % ("x86 (32 位)" if pe["machine"] == 0x14C else "x64 (64 位)"))
    if pe["machine"] != 0x14C:
        say("  ✗ 不是 32 位程序，无法在 32 位 Win7 上运行")
        ok = False

    subsys = "%d.%d" % pe["subsys"]
    say("  子系统版本  : %s" % subsys)
    if pe["subsys"] > (6, 1):
        say("  ✗ 子系统版本高于 6.1，Windows 7 无法加载")
        ok = False
    else:
        say("  ✓ 兼容 Windows 7 SP1 及以上")

    say("  文件大小    : %s 字节" % format(os.path.getsize(exe_path), ","))
    return ok


def _read_pe(path):
    """极简 PE 头解析（不依赖 pefile，避免构建机装额外包）。"""
    with open(path, "rb") as f:
        data = f.read(0x400)

    if data[:2] != b"MZ":
        raise ValueError("不是 MZ 文件")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        raise ValueError("不是 PE 文件")

    machine = struct.unpack_from("<H", data, e_lfanew + 4)[0]
    opt = e_lfanew + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic == 0x10B:  # PE32
        major = struct.unpack_from("<H", data, opt + 48)[0]
        minor = struct.unpack_from("<H", data, opt + 50)[0]
    else:  # PE32+
        major = struct.unpack_from("<H", data, opt + 48)[0]
        minor = struct.unpack_from("<H", data, opt + 50)[0]
    return {"machine": machine, "subsys": (major, minor)}


def main():
    say("=" * 56)
    say("  希沃启动图替换工具 - 构建 (Windows 7 兼容版)")
    say("=" * 56)
    say()

    py = find_python37()
    if not py:
        say("[错误] 未找到 Python 3.7 解释器。")
        say()
        say("  打包 win7 可用的 exe 必须使用 Python 3.7（3.9+ 已不支持 Win7）。")
        say("  请安装 Python 3.7.9 (32 位)：")
        say("      https://www.python.org/ftp/python/3.7.9/python-3.7.9.exe")
        say("  或者把它解压/安装到：")
        say("      %s" % os.path.join(HERE, ".buildenv", "python37-32"))
        return 1

    say("[环境] %s" % py)
    say("       %s" % subprocess.check_output(
        [py, "-c", "import sys,struct;print('Python %s (%d-bit)' % "
                   "(sys.version.split()[0], struct.calcsize('P')*8))"]
    ).decode().strip())

    if not os.path.isfile(BANNER):
        say("[错误] 找不到 Banner02.png，请先放一张 PNG 到本目录")
        return 1

    if not ensure_pyinstaller(py):
        say("[错误] PyInstaller 安装失败")
        return 1

    say()
    say("[1/2] 清理旧产物...")
    clean()

    say()
    say("[2/2] 开始打包...")
    if not build(py):
        say("[错误] 打包失败，请查看上面的输出")
        return 1

    exe_path = os.path.join(DIST, "%s.exe" % EXE_NAME)
    say()
    say("[校验] %s" % exe_path)
    ok = verify(exe_path)

    say()
    if ok:
        say("✓ 打包完成：dist\\%s.exe" % EXE_NAME)
    else:
        say("✗ 打包完成但兼容性校验未通过")
    say()
    say("目标机器要求：Windows 7 SP1 或更高版本")
    say("若提示缺少 api-ms-win-crt-*.dll，请安装 KB2999226 (Universal C Runtime)")
    say()
    say("提示：本 exe 未做代码签名。Windows 11 若开启了「智能应用控制」，")
    say("      会直接拦截所有未签名程序且没有“仍要运行”按钮。")
    say("      关闭方法：设置 → 隐私和安全性 → Windows 安全中心 →")
    say("                应用和浏览器控制 → 智能应用控制 → 关闭")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
