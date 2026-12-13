# -*- coding: utf-8 -*-
"""希沃白板 5 启动闪屏替换工具 —— Tkinter 图形界面（非网页程序）

界面只是把 one.py 的逻辑包装起来，替换逻辑本身保持不变：
   把一张图片复制到希沃白板的启动图位置，然后把目标文件设为只读。

两个操作按钮（对应需求）：
  * 「不更改」：完全按 one.py 原来的行为运行，源图片固定为程序目录下的 Banner02.png；
               界面上填写的路径不参与这次运行。
  * 「替换」  ：使用界面上“提供的图片”路径里指定的图片来替换。

“提供的图片”路径可以在界面上随时修改（浏览/手填/恢复默认），它只影响源图片；
替换目标固定为 %APPDATA%\\Seewo\\EasiNote5\\Resources\\Banner\\Banner.png，
界面上以只读方式展示，不可修改。

依赖：仅 Python 3 标准库（tkinter），无需安装第三方包。
运行：python gui.py
"""

import math
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "希沃启动图替换工具 · KQSM"
APP_NAME = "希沃白板启动图替换工具"
DEFAULT_SOURCE_NAME = "Banner02.png"
TARGET_RELATIVE_PATH = os.path.join(
    "Seewo", "EasiNote5", "Resources", "Banner", "Banner.png"
)
UI_FONT = "Microsoft YaHei UI"
MONO_FONT = "Consolas"

# ---------------------------------------------------------------- 配色主题 --
BG = "#eef2f7"          # 窗口底色
CARD = "#ffffff"        # 卡片底色
BORDER = "#dbe3ee"      # 描边
TEXT = "#1e293b"        # 主文字
MUTED = "#64748b"       # 次要文字
ACCENT = "#2f6fed"      # 主色
ACCENT_DK = "#1e56c8"   # 主色（悬停/按下）
SUCCESS = "#16a34a"
DANGER = "#dc2626"
WARN = "#d97706"
HEAD_A = "#101a3a"      # 顶部渐变起点
HEAD_B = "#274bb5"      # 顶部渐变终点
LOG_BG = "#0f172a"      # 日志底色
LOG_FG = "#cbd5e1"


# --------------------------------------------------------------------------- #
# 核心替换逻辑：与 one.py 保持一致（命令、提示文字都没变），
# 只是额外接受一个日志回调，并把复制失败转成返回值而不是抛异常。
# --------------------------------------------------------------------------- #
def _attrib(src, dst, flag, log):
    """调用 attrib 设置/取消只读；打包成无控制台窗口的 exe 时避免闪黑窗。"""
    cmd = f'attrib {flag} "{dst}"'
    creationflags = 0
    if sys.platform == "win32":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        return subprocess.call(
            cmd, shell=True, creationflags=creationflags,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        log(f"❌ 无法调用 attrib：{exc}")
        return 1


def replace_and_set_readonly(src, dst, log=print):
    """把 src 复制到 dst，并把 dst 设为只读。

    参数:
        src: 源图片路径
        dst: 目标图片路径（希沃白板启动图）
        log: 日志输出回调，默认 print
    返回:
        True  替换成功且已设置只读
        False 前置检查不通过，或复制/设置只读过程出错
    """
    if not os.path.isfile(src):
        log("源文件不存在，退出")
        return False

    dst_folder = os.path.dirname(dst)
    if not os.path.isdir(dst_folder):
        log(f"目标文件夹不存在！{dst_folder}")
        return False

    # 如果目标文件存在，先去掉只读属性，才能覆盖
    if os.path.exists(dst):
        log("正在取消目标文件只读属性")
        _attrib(src, dst, "-r", log)

    log("开始复制替换图片")
    try:
        shutil.copy2(src, dst)
    except PermissionError as exc:
        # 最常见的原因：希沃白板正在运行，占用了目标文件
        log(f"❌ 复制失败：{exc}")
        log("   目标文件可能正被希沃白板占用，请先退出希沃白板（含托盘图标）后重试。")
        return False
    except OSError as exc:
        log(f"❌ 复制失败：{exc}")
        return False

    log("设置文件为只读")
    result = _attrib(src, dst, "+r", log)

    if result == 0:
        log("✅替换成功，已设置只读")
        return True

    log("❌设置只读失败")
    return False


def app_base_dir():
    """程序所在目录：兼容源码运行与打包成 exe 运行。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def bundled_dir():
    """打包后 PyInstaller 解包资源所在目录（--onefile 时为临时目录）。"""
    return getattr(sys, "_MEIPASS", "")


def default_source_path():
    """定位默认图片 Banner02.png。

    查找顺序：
      1) exe / 脚本所在目录的 Banner02.png（用户可替换它，优先使用）；
      2) 打包时内嵌的 Banner02.png；首次运行时自动释放到 exe 旁边，
         这样用户看到一个真实存在、可直接替换的路径，而不是临时解包目录。
      3) 都不行则返回 exe 旁边的路径，由界面提示文件不存在。
    """
    beside = os.path.join(app_base_dir(), DEFAULT_SOURCE_NAME)
    if os.path.isfile(beside):
        return beside

    embed = os.path.join(bundled_dir(), DEFAULT_SOURCE_NAME) if bundled_dir() else ""
    if not embed or not os.path.isfile(embed):
        return beside

    # 释放内嵌图片到 exe 旁边（目录不可写时退回内嵌路径）
    try:
        if not os.path.exists(beside):
            shutil.copyfile(embed, beside)
            os.chmod(beside, 0o666)
        return beside if os.path.isfile(beside) else embed
    except OSError:
        return embed


def target_path():
    """希沃白板启动图的绝对路径（固定，不可从界面修改）。"""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise RuntimeError(
            "未检测到 APPDATA 环境变量，本工具只能在已安装希沃白板的 Windows 上使用。"
        )
    return os.path.join(appdata, TARGET_RELATIVE_PATH)


def enable_dpi_awareness():
    """让界面在高分屏上不发虚（失败也不影响功能）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


# ------------------------------------------------------------- 绘图小工具 --
def _blend(c1, c2, t):
    """在两个 #rrggbb 颜色之间线性插值。"""
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = round(r1 + (r2 - r1) * t)
    g = round(g1 + (g2 - g1) * t)
    b = round(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def _round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """在 Canvas 上画圆角矩形（用平滑多边形近似）。"""
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class FlatButton(tk.Frame):
    """扁平风格按钮：Frame + Label 组合，可完全控制底色与悬停效果。"""

    _THEME = {
        "primary": (ACCENT, "#ffffff", ACCENT_DK, ACCENT, ACCENT),
        "secondary": (CARD, TEXT, "#e8eefb", BORDER, ACCENT),
        "ghost": (CARD, MUTED, "#f1f5f9", BORDER, BORDER),
    }

    def __init__(self, master, text, command, kind="secondary", padx=20, pady=10,
                 font_size=10, bold=True, parent_bg=CARD):
        bg, fg, hover, border, _ = self._THEME[kind]
        self._bg, self._fg, self._hover, self._border = bg, fg, hover, border
        self._command = command
        self._enabled = True
        self._parent_bg = parent_bg

        super().__init__(master, bg=bg, highlightthickness=1,
                         highlightbackground=border, highlightcolor=border,
                         bd=0, cursor="hand2")
        self._label = tk.Label(
            self, text=text, bg=bg, fg=fg, cursor="hand2",
            font=(UI_FONT, font_size, "bold" if bold else "normal"),
            padx=padx, pady=pady,
        )
        self._label.pack(fill="both", expand=True)

        for w in (self, self._label):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
            w.bind("<Button-1>", self._on_click)
            w.bind("<ButtonRelease-1>", self._on_release)

    def _paint(self, bg, fg):
        self.configure(bg=bg)
        self._label.configure(bg=bg, fg=fg)

    def _on_enter(self, _e=None):
        if self._enabled:
            self._paint(self._hover, self._fg)
            self.configure(highlightbackground=ACCENT if self._border == ACCENT else self._border)

    def _on_leave(self, _e=None):
        if self._enabled:
            self._paint(self._bg, self._fg)
            self.configure(highlightbackground=self._border)

    def _on_click(self, _e=None):
        if self._enabled:
            self._paint(ACCENT_DK if self._bg == ACCENT else "#dbe6fb", self._fg)

    def _on_release(self, _e=None):
        if not self._enabled:
            return
        self._on_enter()
        if callable(self._command):
            self._command()

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        if enabled:
            self._paint(self._bg, self._fg)
            self.configure(cursor="hand2")
            self._label.configure(cursor="hand2")
        else:
            self._paint("#f1f5f9", "#94a3b8")
            self.configure(cursor="")
            self._label.configure(cursor="")

    def set_text(self, text):
        self._label.configure(text=text)


class BannerToolApp:
    # 预览尺寸克制一些，给低分辨率屏幕省出高度
    PREVIEW_MAX_W = 300
    PREVIEW_MAX_H = 130

    def __init__(self, root):
        self.root = root
        self.base_dir = app_base_dir()
        self.default_source = default_source_path()
        self._preview_image = None
        self._busy = False

        root.title(APP_TITLE)
        root.configure(bg=BG)
        # 横向布局：窗口更宽、更矮，低分辨率屏幕也能一眼看到底部按钮
        root.minsize(800, 470)

        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        win_w = min(1040, max(800, screen_w - 120))
        win_h = min(620, max(470, screen_h - 110))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 3)
        root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        try:
            root.option_add("*Font", (UI_FONT, 10))
        except tk.TclError:
            pass

        self.source_var = tk.StringVar(value=self.default_source)
        self.status_var = tk.StringVar(value="准备就绪")

        self._init_style()
        self._build_header()
        self._build_ui()
        self._refresh_target_label()
        self._load_preview(self.default_source)

    # ------------------------------------------------------------- 主题/样式 --
    def _init_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Brand.Vertical.TScrollbar",
            background="#334155", troughcolor=LOG_BG,
            bordercolor=LOG_BG, arrowcolor="#94a3b8",
            lightcolor="#334155", darkcolor="#334155", width=10,
        )
        style.map("Brand.Vertical.TScrollbar", background=[("active", "#475569")])

    # -------------------------------------------------------------- 顶部标题 --
    def _build_header(self):
        self.header = tk.Canvas(
            self.root, height=96, highlightthickness=0, bd=0, bg=HEAD_A
        )
        self.header.pack(fill="x", side="top")
        self.header.bind("<Configure>", self._draw_header)

    def _draw_header(self, _event=None):
        c = self.header
        w = max(c.winfo_width(), 2)
        h = 96
        c.delete("all")

        # 背景渐变（横向绘制、步长更细，避免出现可见条纹）
        for x in range(0, w, 2):
            c.create_line(x, 0, x, h,
                          fill=_blend(HEAD_A, HEAD_B, x / max(w - 1, 1)),
                          width=2)

        # 右上角淡淡的装饰圆（先画，保证不压住文字）
        c.create_oval(w - 130, -80, w + 60, 110, outline="",
                      fill="#ffffff", stipple="gray12")

        # KQSM 徽标
        _round_rect(c, 22, 24, 124, 72, 12, outline="#9db8ff", width=2,
                    fill="#0a1430")
        c.create_text(73, 48, text="KQSM", fill="#ffffff",
                      font=("Segoe UI", 16, "bold"))

        # 标题与副标题
        c.create_text(142, 37, text=APP_NAME, anchor="w", fill="#ffffff",
                      font=(UI_FONT, 15, "bold"))
        c.create_text(143, 63, text="EasiNote5 启动闪屏 · 一键替换 / 还原",
                      anchor="w", fill="#a9c1ee", font=(UI_FONT, 9))

        # 右下角品牌署名
        c.create_text(w - 22, 78, text="by KQSM", anchor="e",
                      fill="#7f9bd6", font=("Segoe UI", 9, "italic"))

    # ------------------------------------------------------------------ 主体 --
    def _build_ui(self):
        # 横向两栏：左 = 选图 / 预览 / 目标路径，右 = 日志 + 按钮 + 状态。
        # 相比原来的纵向堆叠，窗口矮很多，低分辨率屏幕不用滚动就能看到底部。
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=14, pady=12)
        outer.columnconfigure(0, weight=3)
        outer.columnconfigure(1, weight=2)
        outer.rowconfigure(0, weight=1)

        left = tk.Frame(outer, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)

        right = tk.Frame(outer, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)

        # ===== 左栏：卡片一（提供的图片 + 预览） ============================
        card1 = self._card(left, "提供的图片", "这一张会被写进希沃的启动图")
        card1.master.grid(row=0, column=0, sticky="ew")
        card1.columnconfigure(0, weight=1)

        path_row = tk.Frame(card1, bg=CARD)
        path_row.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        path_row.columnconfigure(0, weight=1, minsize=120)

        self.source_entry = tk.Entry(
            path_row, textvariable=self.source_var, font=(UI_FONT, 10),
            bg="#f8fafc", fg=TEXT, relief="flat", bd=0,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT, insertbackground=ACCENT,
        )
        self.source_entry.grid(row=0, column=0, sticky="ew", ipady=7, ipadx=6)

        FlatButton(path_row, "浏览", self._choose_source, kind="secondary",
                   padx=12, pady=7).grid(row=0, column=1, padx=(6, 0))
        FlatButton(path_row, "恢复默认", self._reset_source, kind="ghost",
                   padx=10, pady=7).grid(row=0, column=2, padx=(5, 0))

        # 预览：固定像素容器，避免图片按像素解释后压扁
        preview_wrap = tk.Frame(card1, bg=CARD)
        preview_wrap.grid(row=2, column=0, pady=(10, 0))
        self.preview_holder = tk.Frame(
            preview_wrap, width=self.PREVIEW_MAX_W + 2,
            height=self.PREVIEW_MAX_H + 2, bg="#f8fafc",
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.preview_holder.pack()
        self.preview_holder.grid_propagate(False)
        self.preview_label = tk.Label(
            self.preview_holder, text="（暂无预览）", anchor="center",
            bg="#f8fafc", fg=MUTED, justify="center", font=(UI_FONT, 9),
        )
        self.preview_label.place(relx=0.5, rely=0.5, anchor="center")

        # ===== 左栏：卡片二（参照位置） ====================================
        card2 = self._card(left, "参照位置", "希沃自己的启动图，固定不可修改")
        card2.master.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        card2.columnconfigure(0, weight=1)

        tgt_row = tk.Frame(card2, bg=CARD)
        tgt_row.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        tgt_row.columnconfigure(0, weight=1)

        self.target_entry = tk.Entry(
            tgt_row, font=(UI_FONT, 9), state="readonly", relief="flat", bd=0,
            readonlybackground="#f1f5f9", fg=MUTED,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.target_entry.grid(row=0, column=0, sticky="ew", ipady=7, ipadx=6)

        FlatButton(tgt_row, "打开文件夹", self._open_target_folder, kind="ghost",
                   padx=10, pady=7, font_size=9).grid(row=0, column=1, padx=(6, 0))

        # ===== 右栏：卡片三（运行日志） ====================================
        card3 = self._card(right, "运行日志", "每一步都有记录")
        card3.master.grid(row=0, column=0, sticky="nsew")
        card3.columnconfigure(0, weight=1)
        card3.rowconfigure(1, weight=1)

        log_wrap = tk.Frame(card3, bg=LOG_BG, highlightthickness=1,
                            highlightbackground="#1e293b")
        log_wrap.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        log_wrap.columnconfigure(0, weight=1)
        log_wrap.rowconfigure(0, weight=1)

        self.log_text = tk.Text(
            log_wrap, height=10, wrap="word", state="disabled",
            bg=LOG_BG, fg=LOG_FG, relief="flat", bd=0,
            insertbackground=LOG_FG, font=(MONO_FONT, 9),
            padx=10, pady=8, selectbackground="#334155",
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(log_wrap, orient="vertical", style="Brand.Vertical.TScrollbar",
                           command=self.log_text.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=sb.set)

        # ===== 右栏：操作按钮 ==============================================
        bottom = tk.Frame(right, bg=BG)
        bottom.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        bottom.columnconfigure(2, weight=1)

        self.keep_btn = FlatButton(bottom, "不更改", self._run_default,
                                   kind="secondary", padx=20, pady=9,
                                   font_size=10, parent_bg=BG)
        self.keep_btn.grid(row=0, column=0, sticky="w")

        self.replace_btn = FlatButton(bottom, "替换", self._run_selected,
                                      kind="primary", padx=24, pady=9,
                                      font_size=10, parent_bg=BG)
        self.replace_btn.grid(row=0, column=1, sticky="w", padx=(8, 0))

        FlatButton(bottom, "清空日志", self._clear_log, kind="ghost",
                   padx=10, pady=8, font_size=9, parent_bg=BG).grid(
            row=0, column=3, sticky="e")

        # ===== 右栏：状态条 ================================================
        status = tk.Frame(right, bg=BG)
        status.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self._dot = tk.Canvas(status, width=10, height=10, bg=BG,
                              highlightthickness=0)
        self._dot.pack(side="left", padx=(2, 7))
        self._dot_id = self._dot.create_oval(1, 1, 9, 9, outline="",
                                             fill=SUCCESS)
        tk.Label(status, textvariable=self.status_var, bg=BG, fg=MUTED,
                 font=(UI_FONT, 9), anchor="w").pack(side="left", fill="x",
                                                     expand=True)
        tk.Label(status, text="KQSM", bg=BG, fg="#b6c2d6",
                 font=("Segoe UI", 8, "bold")).pack(side="right")

        # 路径变化时刷新预览
        self.source_entry.bind("<Return>", lambda _e: self._load_preview(self.source_var.get()))
        self.source_entry.bind("<FocusOut>", lambda _e: self._load_preview(self.source_var.get()))

    def _card(self, parent, title, subtitle=""):
        """白色卡片：外面一层描边，里面留白，返回可放内容的内部容器。"""
        shell = tk.Frame(parent, bg=CARD, highlightthickness=1,
                         highlightbackground=BORDER)
        inner = tk.Frame(shell, bg=CARD)
        inner.pack(fill="both", expand=True, padx=16, pady=14)
        inner.columnconfigure(0, weight=1)

        head = tk.Frame(inner, bg=CARD)
        head.grid(row=0, column=0, sticky="ew")
        tk.Label(head, text=title, bg=CARD, fg=TEXT,
                 font=(UI_FONT, 10, "bold")).pack(side="left")
        if subtitle:
            tk.Label(head, text=f"· {subtitle}", bg=CARD, fg="#9aa8bd",
                     font=(UI_FONT, 9)).pack(side="left", padx=(6, 0))
        return inner

    # ------------------------------------------------------------- 辅助方法 --
    def _log(self, message):
        stamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{stamp}] {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _set_status(self, text, color=SUCCESS):
        self.status_var.set(text)
        try:
            self._dot.itemconfigure(self._dot_id, fill=color)
        except tk.TclError:
            pass

    def _refresh_target_label(self):
        try:
            text = target_path()
        except RuntimeError as exc:
            text = f"❌ {exc}"
        self.target_entry.configure(state="normal")
        self.target_entry.delete(0, "end")
        self.target_entry.insert(0, text)
        self.target_entry.configure(state="readonly")

    def _load_preview(self, path):
        self._preview_image = None
        path = (path or "").strip().strip('"')

        if not path or not os.path.isfile(path):
            self.preview_holder.configure(
                width=self.PREVIEW_MAX_W + 2, height=140
            )
            self.preview_label.configure(
                image="", text="（无预览：文件不存在）", fg=DANGER
            )
            return

        try:
            image = tk.PhotoImage(file=path)
        except tk.TclError:
            # 例如 jpg / 损坏文件：仍允许尝试替换，只是不显示预览
            self.preview_holder.configure(
                width=self.PREVIEW_MAX_W + 2, height=140
            )
            self.preview_label.configure(
                image="", text="（该图片格式无法预览，仍可尝试替换）", fg=WARN
            )
            return

        factor = max(
            1,
            math.ceil(image.width() / self.PREVIEW_MAX_W),
            math.ceil(image.height() / self.PREVIEW_MAX_H),
        )
        if factor > 1:
            image = image.subsample(factor, factor)

        self._preview_image = image
        self.preview_holder.configure(
            width=max(image.width(), 200) + 2,
            height=max(image.height(), 120) + 2,
        )
        self.preview_label.configure(image=image, text="", fg=TEXT)

    def _toggle_buttons(self, enabled):
        self.keep_btn.set_enabled(enabled)
        self.replace_btn.set_enabled(enabled)

    # ----------------------------------------------------------- 界面动作 --
    def _choose_source(self):
        current = self.source_var.get().strip().strip('"')
        initial = os.path.dirname(current) if current else self.base_dir
        if not os.path.isdir(initial):
            initial = self.base_dir

        path = filedialog.askopenfilename(
            title="选择要作为启动图的图片",
            initialdir=initial,
            filetypes=[
                ("PNG 图片", "*.png"),
                ("其他图片", "*.jpg *.jpeg *.bmp *.gif"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            self.source_var.set(os.path.normpath(path))
            self._load_preview(self.source_var.get())

    def _reset_source(self):
        self.source_var.set(self.default_source)
        self._load_preview(self.default_source)

    def _open_target_folder(self):
        try:
            folder = os.path.dirname(target_path())
        except RuntimeError as exc:
            messagebox.showerror(APP_TITLE, str(exc), parent=self.root)
            return

        if not os.path.isdir(folder):
            messagebox.showwarning(APP_TITLE, f"目标文件夹不存在：\n{folder}",
                                   parent=self.root)
            return

        if not hasattr(os, "startfile"):
            messagebox.showinfo(APP_TITLE, folder, parent=self.root)
            return

        try:
            os.startfile(folder)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"无法打开文件夹：{exc}",
                                 parent=self.root)

    # 「不更改」：不改动提供的图片，按原程序的默认行为运行
    def _run_default(self):
        self._run(self.default_source, mode="default")

    # 「替换」：使用界面上指定的图片
    def _run_selected(self):
        path = self.source_var.get().strip().strip('"')
        if not path:
            messagebox.showwarning(
                APP_TITLE, "请先填写“提供的图片”路径，或点击「浏览」选择图片。",
                parent=self.root,
            )
            return
        self._run(path, mode="selected")

    def _run(self, src, mode):
        if self._busy:
            return

        log = self._log
        src = os.path.normpath(src)

        log("─" * 46)
        if mode == "default":
            log("「不更改」：使用程序目录下的默认图片，按原程序行为运行")
        else:
            log("「替换」：使用界面中指定的图片")
        log(f"源图片：{src}")

        # 非 PNG 提醒（希沃启动图要求 PNG），选择权仍交给用户
        if os.path.isfile(src) and os.path.splitext(src)[1].lower() != ".png":
            if not messagebox.askyesno(
                APP_TITLE,
                "所选图片不是 PNG 格式。\n"
                "希沃白板的启动图要求为 PNG，其他格式可能无法正常显示。\n\n"
                "仍要继续吗？",
                parent=self.root,
            ):
                log("已取消：用户放弃使用非 PNG 图片")
                self._set_status("已取消", WARN)
                return

        try:
            dst = target_path()
        except RuntimeError as exc:
            log(f"❌ {exc}")
            self._set_status(f"❌ {exc}", DANGER)
            messagebox.showerror(APP_TITLE, str(exc), parent=self.root)
            return

        log(f"目标文件：{dst}")

        self._busy = True
        self._toggle_buttons(False)
        self._set_status("正在替换，请稍候…", WARN)
        self.root.update_idletasks()

        try:
            ok = replace_and_set_readonly(src, dst, log=log)
        except Exception as exc:  # 兜底：任何意外都只提示，不让窗口假死
            log(f"❌ 发生未预期的错误：{exc}")
            ok = False
        finally:
            self._busy = False
            self._toggle_buttons(True)

        if ok:
            self._set_status(
                f"替换完成：{os.path.basename(src)} → Banner.png（已设为只读）",
                SUCCESS,
            )
        else:
            self._set_status("替换失败，请查看运行日志", DANGER)


def main():
    enable_dpi_awareness()
    root = tk.Tk()
    BannerToolApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
