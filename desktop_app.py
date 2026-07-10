# VERSION: 2026-07-10-FIXED-SEED-CRASH
#!/usr/bin/env python3
"""
织梦克隆器 Desktop Application — AI语音合成桌面应用
功能: 声音设计 / 可控克隆 / 极致克隆 / 基础TTS
使用 Python 内置 tkinter，无需额外安装
"""

import os
import re
import sys
import time
import random
import subprocess
import threading
import tempfile
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinterdnd2 import TkinterDnD

import imageio_ffmpeg
import soundfile as sf
import sounddevice as sd
import numpy as np
import torch

from voxcpm import VoxCPM
from voxcpm.model.utils import resolve_runtime_device

# 视频文件扩展名
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v", ".mpg", ".mpeg", ".3gp", ".ogv"}
# 音频文件扩展名
AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".aiff"}

_ffmpeg_exe = None

def get_ffmpeg():
    """获取 ffmpeg 可执行文件路径"""
    global _ffmpeg_exe
    if _ffmpeg_exe is None:
        _ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    return _ffmpeg_exe


def extract_audio_from_video(video_path: str, output_dir: str = None) -> str:
    """从视频文件中提取音频，返回 wav 文件路径"""
    if output_dir is None:
        output_dir = tempfile.gettempdir()

    video_name = Path(video_path).stem
    # 输出到临时目录，避免中文路径问题
    output_path = os.path.join(output_dir, f"_zhimeng_extracted_{video_name}.wav")

    # 如果已经提取过，直接返回
    if os.path.exists(output_path):
        return output_path

    ffmpeg = get_ffmpeg()
    cmd = [
        ffmpeg,
        "-i", video_path,
        "-vn",               # 不要视频流
        "-acodec", "pcm_s16le",  # PCM 16-bit
        "-ar", "24000",       # 24kHz 采样率（匹配模型）
        "-ac", "1",           # 单声道
        "-y",                 # 覆盖已有文件
        output_path,
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        return output_path
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"视频音频提取失败：{e.stderr.decode('utf-8', errors='replace')}")


def is_video_file(path: str) -> bool:
    """判断是否为视频文件"""
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


# 需要转码的音频格式（librosa/soundfile 不直接支持）
_CONVERT_AUDIO_EXTENSIONS = {".m4a", ".aac", ".wma", ".opus", ".ogg", ".flac", ".mp3", ".aiff"}


def convert_audio_to_wav(audio_path: str, output_dir: str = None) -> str:
    """将非 WAV 音频文件转码为 WAV，返回 wav 文件路径"""
    ext = Path(audio_path).suffix.lower()
    if ext == ".wav":
        return audio_path  # 已经是 WAV，不需要转换

    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "output")
    os.makedirs(output_dir, exist_ok=True)

    audio_name = Path(audio_path).stem
    # 用 hash 避免文件名冲突
    import hashlib
    path_hash = hashlib.md5(audio_path.encode()).hexdigest()[:8]
    output_path = os.path.join(output_dir, f"{audio_name}_{path_hash}.wav")

    if os.path.exists(output_path):
        return output_path

    ffmpeg = get_ffmpeg()
    cmd = [
        ffmpeg,
        "-i", audio_path,
        "-acodec", "pcm_s16le",  # PCM 16-bit
        "-ar", "24000",           # 24kHz 采样率（匹配 VoxCPM）
        "-ac", "1",               # 单声道
        "-y",                     # 覆盖已有文件
        output_path,
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        return output_path
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"音频转码失败：{e.stderr.decode('utf-8', errors='replace')}")


def resolve_audio_path(path: str, output_dir: str = None) -> str:
    """智能解析音频路径——视频自动提取音频，非WAV自动转码"""
    if not path:
        return path
    if is_video_file(path):
        return extract_audio_from_video(path, output_dir)
    # 非 WAV 音频文件也需要转换为 WAV（如 m4a/aac/wma/ogg/flac/mp3）
    return convert_audio_to_wav(path, output_dir)

# ============================================================================
# 应用配置
# ============================================================================
APP_TITLE = "织梦克隆器 — AI 语音合成工作室"
APP_VERSION = "1.0.0"
MODEL_ID = "openbmb/VoxCPM2"  # 在线模型ID（回退）
LOCAL_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")

# 暗色主题配色
THEME = {
    "bg":         "#0d0d1a",
    "bg_panel":   "#141428",
    "bg_input":   "#1e1e3a",
    "bg_hover":   "#2a2a50",
    "accent":     "#e94560",
    "accent_dim": "#b3334a",
    "text":       "#ffffff",
    "text_dim":   "#9999bb",
    "text_hint":  "#666688",
    "success":    "#2ecc71",
    "border":     "#2a2a4a",
    "progress":   "#3a3a5a",
}

FONT_TITLE  = ("Microsoft YaHei UI", 14, "bold")
FONT_HEADER = ("Microsoft YaHei UI", 12, "bold")
FONT_BODY   = ("Microsoft YaHei UI", 11)
FONT_SMALL  = ("Microsoft YaHei UI", 9)
FONT_MONO   = ("Consolas", 10)

# ============================================================================
# 预设模板
# ============================================================================
VOICE_PRESETS = [
    ("请选择预设…", ""),
    ("温柔甜美女孩", "(A young woman, gentle and sweet voice, speaking at normal speed)"),
    ("沉稳大叔", "(A middle-aged man with a deep, warm, and authoritative voice)"),
    ("活泼少年", "(An energetic teenage boy, fast speaking pace, excited and cheerful tone)"),
    ("慈祥老奶奶", "(A wise old woman, gentle and slow, with a comforting grandmotherly tone)"),
    ("专业播音员", "(A professional broadcaster with clear articulation, calm and trustworthy)"),
    ("高冷御姐", "(A cool, aloof young woman, elegant and slow, slightly sarcastic tone)"),
    ("暴躁老哥", "(An angry middle-aged man, speaking fast and loud, full of frustration)"),
    ("温柔男声", "(温柔男性，声音温暖有磁性，语速适中)"),
    ("甜美少女", "(年轻女孩，声音甜美可爱，语速稍快，充满活力)"),
    ("纪录片旁白", "(深沉男声，纪录片旁白风格，语速缓慢有力量感)"),
    ("粤语大叔", "(Cantonese, middle-aged man, casual and friendly tone)"),
    ("河南话大叔", "(Henan dialect, down-to-earth middle-aged man, everyday casual)"),
]

# ============================================================================
# 全局模型（线程安全懒加载）
# ============================================================================
_model_instance: VoxCPM | None = None
_model_lock = threading.Lock()


def get_model(status_callback=None) -> VoxCPM:
    global _model_instance
    with _model_lock:
        if _model_instance is not None:
            return _model_instance
        if status_callback:
            status_callback("正在检测设备…")
        device = resolve_runtime_device("auto", "cuda")
        if status_callback:
            status_callback(f"使用设备: {device}，加载模型中…")
        # 优先使用本地模型，不存在则自动下载
        model_path = LOCAL_MODEL_PATH if os.path.isdir(LOCAL_MODEL_PATH) else MODEL_ID
        _model_instance = VoxCPM.from_pretrained(
            model_path, load_denoiser=False, device=device
        )
        if status_callback:
            status_callback("✅ 模型加载完成")
        return _model_instance


# ============================================================================
# 自定义现代化控件
# ============================================================================
class ModernButton(tk.Canvas):
    """圆角按钮"""
    def __init__(self, parent, text="", command=None, width=120, height=36,
                 bg=THEME["bg_input"], fg=THEME["text"], hover=THEME["accent"],
                 font=FONT_BODY, state="normal", **kw):
        super().__init__(parent, width=width, height=height,
                         bg=THEME["bg_panel"], highlightthickness=0, **kw)
        self._cmd = command
        self._bg = bg
        self._fg = fg
        self._hover_bg = hover
        self._font = font
        self._text = text
        self._state = state
        self._w = width
        self._h = height
        self._r = 8
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self._draw(bg)

    def _draw(self, color):
        self.delete("all")
        r = self._r; w = self._w; h = self._h
        self.create_arc(0, 0, r*2, r*2, start=90, extent=90, fill=color, outline="")
        self.create_arc(w-r*2, 0, w, r*2, start=0, extent=90, fill=color, outline="")
        self.create_arc(0, h-r*2, r*2, h, start=180, extent=90, fill=color, outline="")
        self.create_arc(w-r*2, h-r*2, w, h, start=270, extent=90, fill=color, outline="")
        self.create_rectangle(r, 0, w-r, h, fill=color, outline="")
        self.create_rectangle(0, r, w, h-r, fill=color, outline="")
        self.create_text(w//2, h//2, text=self._text, font=self._font,
                         fill=self._fg if self._state == "normal" else THEME["text_hint"],
                         anchor="center")

    def _on_enter(self, e):
        if self._state == "normal":
            self._draw(self._hover_bg)

    def _on_leave(self, e):
        if self._state == "normal":
            self._draw(self._bg)

    def _on_click(self, e):
        if self._cmd and self._state == "normal":
            self._cmd()

    def configure_state(self, state):
        self._state = state
        self._draw(self._bg if state == "normal" else THEME["bg_input"])


class ModernEntry(tk.Frame):
    """带占位符的输入框"""
    def __init__(self, parent, placeholder="", font=FONT_BODY, password=False, **kw):
        super().__init__(parent, bg=THEME["bg_input"], **kw)
        self._ph = placeholder
        self._has_placeholder = bool(placeholder)
        show = "*" if password else ""
        self.entry = tk.Entry(self, font=font, bg=THEME["bg_input"],
                              fg=THEME["text"], insertbackground=THEME["text"],
                              relief="flat", bd=0, show=show,
                              highlightthickness=0)
        self.entry.pack(fill="both", expand=True, padx=10, pady=6)
        if placeholder:
            self.entry.insert(0, placeholder)
            self.entry.config(fg=THEME["text_hint"])
            self.entry.bind("<FocusIn>", self._on_focus_in)
            self.entry.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_in(self, e):
        if self._has_placeholder and self.entry.get() == self._ph:
            self.entry.delete(0, "end")
            self.entry.config(fg=THEME["text"])

    def _on_focus_out(self, e):
        if self._has_placeholder and not self.entry.get():
            self.entry.insert(0, self._ph)
            self.entry.config(fg=THEME["text_hint"])

    def get(self):
        val = self.entry.get()
        return "" if val == self._ph else val

    def set(self, value):
        self.entry.delete(0, "end")
        self.entry.insert(0, value)
        self.entry.config(fg=THEME["text"])
        self._has_placeholder = False

    def config(self, **kw):
        self.entry.config(**kw)




# ============================================================================
# 主应用
# ============================================================================
class ZhiMengApp(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)

        # 设置窗口图标（同织梦启动器）
        try:
            icon_path = os.path.join(os.path.dirname(__file__), "assets", "icon.ico")
            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
        except Exception:
            pass
        self.geometry("1100x750")
        self.minsize(960, 680)
        self.configure(bg=THEME["bg"])

        # 居中
        self.update_idletasks()
        sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
        self.geometry(f"1100x750+{(sw-1100)//2}+{max(0,(sh-750)//2)}")

        self._generating = False
        self._cancel_event = threading.Event()
        self._current_gen = None          # 当前正在迭代的 generator
        self._partial_chunks = []         # 已生成的部分音频块
        self._partial_sr = 24000          # 部分音频的采样率
        self._generation_params = None    # 保存生成参数，用于"继续生成"
        self._last_audio: np.ndarray | None = None
        self._last_sr: int = 24000
        self._playing = False
        self._ref_resolved_audio: str | None = None  # 视频提取后的实际音频路径

        self._build_ui()
        self._start_model_loading()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ==================================================================
    # UI 构建
    # ==================================================================
    def _build_ui(self):
        T = THEME

        # ---- 顶部栏 ----
        header = tk.Frame(self, bg=T["bg_panel"], height=52)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        tk.Label(header, text="🎙️  织梦克隆器",
                 font=FONT_TITLE, fg=T["accent"], bg=T["bg_panel"]).pack(
            side="left", padx=18, pady=11)

        self.status_lbl = tk.Label(header, text="⏳ 模型加载中…",
                                   font=FONT_SMALL, fg=T["text_dim"], bg=T["bg_panel"])
        self.status_lbl.pack(side="right", padx=18, pady=11)

        # ---- 主内容区 ----
        main = tk.Frame(self, bg=T["bg"])
        main.pack(fill="both", expand=True, padx=8, pady=(6, 8))

        # 左侧面板
        left = tk.Frame(main, bg=T["bg_panel"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 4))
        self._build_left(left)

        # 右侧面板
        right = tk.Frame(main, bg=T["bg_panel"])
        right.pack(side="right", fill="both", expand=True, padx=(4, 0))
        self._build_right(right)

    def _build_left(self, p):
        T = THEME

        # 标题
        tk.Label(p, text="🎯 语音合成", font=FONT_HEADER,
                 fg=T["text"], bg=T["bg_panel"]).pack(anchor="w", padx=16, pady=(14, 8))

        # ---- 模式选择 ----
        mode_frame = tk.Frame(p, bg=T["bg_input"])
        mode_frame.pack(fill="x", padx=14, pady=(0, 8))

        self.mode_var = tk.StringVar(value="design")

        modes = [
            ("🎨 声音设计", "design"),
            ("🎛️ 可控克隆", "clone"),
            ("🎙️ 极致克隆", "ultimate"),
            ("📝 基础 TTS", "tts"),
        ]
        for label, value in modes:
            rb = tk.Radiobutton(
                mode_frame, text=label, variable=self.mode_var, value=value,
                command=self._on_mode_change, font=FONT_BODY,
                fg=T["text"], bg=T["bg_input"], selectcolor=T["bg_input"],
                activebackground=T["bg_hover"], activeforeground=T["accent"],
                indicatoron=False, padx=10, pady=6,
                cursor="hand2", relief="flat", bd=1,
            )
            rb.pack(anchor="w", padx=6, pady=3)

        # 模式说明
        self.mode_hint = tk.Label(p, text="", font=FONT_SMALL, fg=T["text_dim"],
                                  bg=T["bg_panel"], wraplength=440, justify="left")
        self.mode_hint.pack(anchor="w", padx=16, pady=(0, 6))

        # ---- 可滚动输入区 ----
        canvas = tk.Canvas(p, bg=T["bg_panel"], highlightthickness=0)
        scrollbar = tk.Scrollbar(p, orient="vertical", command=canvas.yview)
        self.input_inner = tk.Frame(canvas, bg=T["bg_panel"])
        self.input_inner.bind("<Configure>",
                              lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.input_inner, anchor="nw", tags="inner")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True, padx=(4, 0))
        scrollbar.pack(side="right", fill="y")

        # 鼠标滚轮
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

        # -- 参考音频/视频（拖拽导入区） --
        self.ref_frame = tk.Frame(self.input_inner, bg=T["bg_panel"])
        tk.Label(self.ref_frame, text="🎤 参考音频/视频", font=FONT_HEADER,
                 fg=T["text"], bg=T["bg_panel"]).pack(anchor="w")

        # 拖拽导入卡片
        self.drop_card = tk.Frame(self.ref_frame, bg=T["bg_input"], cursor="hand2",
                                   highlightthickness=2, highlightbackground=T["border"])
        self.drop_card.pack(fill="x", pady=(4, 0), ipady=18)

        # 未导入状态 — 大图标 + 提示文字
        self.drop_icon = tk.Label(self.drop_card, text="📂",
                                  font=("Segoe UI Emoji", 26),
                                  fg=T["text_dim"], bg=T["bg_input"])
        self.drop_icon.pack(pady=(8, 0))

        self.drop_label = tk.Label(self.drop_card,
                                    text="点击导入 或 拖拽音频/视频文件到此处\n支持 WAV / MP3 / MP4 / AVI / MOV / MKV 等格式",
                                    font=FONT_SMALL, fg=T["text_hint"], bg=T["bg_input"],
                                    justify="center")
        self.drop_label.pack(pady=(2, 8))

        # 已导入状态 — 文件名 + 清除按钮（初始隐藏）
        self.imported_frame = tk.Frame(self.drop_card, bg=T["bg_input"])
        self.imported_icon = tk.Label(self.imported_frame, text="✅",
                                       font=("Segoe UI Emoji", 16),
                                       fg=T["success"], bg=T["bg_input"])
        self.imported_icon.pack(side="left", padx=(8, 6))
        self.imported_label = tk.Label(self.imported_frame, text="",
                                        font=FONT_BODY, fg=T["text"], bg=T["bg_input"],
                                        anchor="w")
        self.imported_label.pack(side="left", fill="x", expand=True)
        self.clear_btn = tk.Button(self.imported_frame, text="✕ 清除",
                                    font=FONT_SMALL, bg=T["bg_input"], fg=T["accent"],
                                    activebackground=T["accent"], activeforeground="white",
                                    relief="flat", cursor="hand2", padx=10, pady=2,
                                    command=self._clear_ref)
        self.clear_btn.pack(side="right", padx=(6, 8))

        # 点击事件（整个卡片可点击）
        self.drop_card.bind("<Button-1>", lambda e: self._browse_ref())
        self.drop_icon.bind("<Button-1>", lambda e: self._browse_ref())
        self.drop_label.bind("<Button-1>", lambda e: self._browse_ref())

        # 拖拽事件
        self.drop_card.drop_target_register("DND_Files")
        self.drop_card.dnd_bind("<<Drop>>", self._on_drop)

        self.ref_path_var = tk.StringVar()
        self._ref_resolved_audio: str | None = None

        # -- 提示文本（极致克隆） --
        self.prompt_frame = tk.Frame(self.input_inner, bg=T["bg_panel"])
        tk.Label(self.prompt_frame, text="📝 参考音频的文字内容", font=FONT_HEADER,
                 fg=T["text"], bg=T["bg_panel"]).pack(anchor="w", pady=(8, 0))

        self.prompt_text_box = tk.Text(self.prompt_frame, font=FONT_BODY,
                                       bg=T["bg_input"], fg=T["text"],
                                       insertbackground=T["text"], relief="flat",
                                       height=3, wrap="word")
        self.prompt_text_box.pack(fill="x", pady=(4, 0))

        # -- 控制指令 --
        self.ctrl_frame = tk.Frame(self.input_inner, bg=T["bg_panel"])

        ctrl_hdr = tk.Frame(self.ctrl_frame, bg=T["bg_panel"])
        ctrl_hdr.pack(fill="x")
        tk.Label(ctrl_hdr, text="🎛️ Control Instruction（声音描述）",
                 font=FONT_HEADER, fg=T["text"], bg=T["bg_panel"]).pack(side="left")

        self.preset_var = tk.StringVar(value="请选择预设…")
        preset_menu = tk.OptionMenu(ctrl_hdr, self.preset_var,
                                    *[v[0] for v in VOICE_PRESETS],
                                    command=self._on_preset)
        preset_menu.config(font=FONT_SMALL, bg=T["bg_input"], fg=T["text"],
                           activebackground=T["bg_hover"], activeforeground=T["text"],
                           relief="flat", highlightthickness=0)
        preset_menu["menu"].config(font=FONT_SMALL, bg=T["bg_panel"], fg=T["text"],
                                   activebackground=T["accent"], activeforeground="white")
        preset_menu.pack(side="right", padx=(4, 0))

        self.ctrl_text_box = tk.Text(self.ctrl_frame, font=FONT_BODY,
                                     bg=T["bg_input"], fg=T["text"],
                                     insertbackground=T["text"], relief="flat",
                                     height=3, wrap="word")
        self.ctrl_text_box.pack(fill="x", pady=(4, 0))
        self.ctrl_text_box.insert(
            "1.0", "(A young woman, gentle and sweet voice, speaking at normal speed)")

        # -- 目标文本 --
        target_header = tk.Frame(self.input_inner, bg=T["bg_panel"])
        target_header.pack(fill="x", pady=(12, 0))
        tk.Label(target_header, text="✍️ Target Text（要说的内容）",
                 font=FONT_HEADER, fg=T["text"], bg=T["bg_panel"]).pack(side="left")
        self.text_count_label = tk.Label(target_header, text="0字", font=FONT_SMALL,
                                          fg=T["text_hint"], bg=T["bg_panel"])
        self.text_count_label.pack(side="right")

        self.target_text_box = tk.Text(self.input_inner, font=("Microsoft YaHei UI", 12),
                                       bg=T["bg_input"], fg=T["text"],
                                       insertbackground=T["text"], relief="flat",
                                       height=5, wrap="word")
        self.target_text_box.pack(fill="x", pady=(4, 0))
        self.target_text_box.insert(
            "1.0",
            "你好，欢迎使用织梦克隆器。这是一个基于先进AI技术的"
            "多语言语音生成工具，能够创造自然逼真的人类语音。")
        self.target_text_box.bind("<KeyRelease>", self._update_text_count)
        self.target_text_box.bind("<FocusOut>", self._update_text_count)

        # -- 生成按钮 --
        self.gen_btn = tk.Button(self.input_inner, text="🔊  开始生成语音",
                                 font=("Microsoft YaHei UI", 13, "bold"),
                                 bg=T["accent"], fg="white",
                                 activebackground=T["accent_dim"], activeforeground="white",
                                 relief="flat", cursor="hand2", pady=10,
                                 command=self._on_generate)
        self.gen_btn.pack(fill="x", pady=(14, 10))

        # 初始化显示
        self._on_mode_change()

    def _build_right(self, p):
        T = THEME

        # ---- 高级设置 ----
        tk.Label(p, text="⚙️  高级设置", font=FONT_HEADER,
                 fg=T["text"], bg=T["bg_panel"]).pack(anchor="w", padx=16, pady=(14, 6))

        settings = tk.Frame(p, bg=T["bg_input"])
        settings.pack(fill="x", padx=14, pady=(0, 8))

        def _make_slider(parent, label, var, vmin, vmax, step, fmt=".1f"):
            row = tk.Frame(parent, bg=T["bg_input"])
            row.pack(fill="x", padx=10, pady=(8, 2))
            tk.Label(row, text=label, font=FONT_SMALL, fg=T["text_dim"],
                     bg=T["bg_input"], width=14, anchor="w").pack(side="left")

            val_lbl = tk.Label(row, text=f"{var.get():{fmt}}", font=FONT_BODY,
                               fg=T["accent"], bg=T["bg_input"], width=5)
            val_lbl.pack(side="right", padx=(0, 8))

            slider = tk.Scale(row, variable=var, from_=vmin, to=vmax,
                              resolution=step, orient="horizontal",
                              font=("", 1), bg=T["bg_input"], fg=T["text"],
                              troughcolor=T["bg_panel"], activebackground=T["accent"],
                              highlightthickness=0, relief="flat", length=200,
                              showvalue=False,
                              command=lambda v: val_lbl.config(text=f"{float(v):{fmt}}"))
            slider.pack(side="right")

        self.cfg_var = tk.DoubleVar(value=2.0)
        _make_slider(settings, "CFG 引导强度", self.cfg_var, 0.5, 5.0, 0.1)

        self.steps_var = tk.IntVar(value=10)
        _make_slider(settings, "推理步数", self.steps_var, 4, 30, 1, ".0f")

        # Seed
        seed_row = tk.Frame(settings, bg=T["bg_input"])
        seed_row.pack(fill="x", padx=10, pady=(4, 8))
        tk.Label(seed_row, text="随机种子", font=FONT_SMALL, fg=T["text_dim"],
                 bg=T["bg_input"], width=14, anchor="w").pack(side="left")

        self.seed_var = tk.StringVar(value="42")
        self.seed_entry = tk.Entry(seed_row, textvariable=self.seed_var,
                                   font=FONT_BODY, bg=T["bg_panel"], fg=T["text"],
                                   insertbackground=T["text"], relief="flat",
                                   width=8, state="disabled")
        self.seed_entry.pack(side="right", ipady=3)

        self.seed_random_var = tk.BooleanVar(value=True)
        cb = tk.Checkbutton(seed_row, text="随机", variable=self.seed_random_var,
                            font=FONT_SMALL, fg=T["text_dim"], bg=T["bg_input"],
                            selectcolor=T["bg_input"], activebackground=T["bg_input"],
                            activeforeground=T["text_dim"],
                            command=self._on_seed_random)
        cb.pack(side="right", padx=(6, 0))

        # 开关
        toggle_row = tk.Frame(settings, bg=T["bg_input"])
        toggle_row.pack(fill="x", padx=10, pady=(0, 10))

        self.denoise_var = tk.BooleanVar(value=False)
        tk.Checkbutton(toggle_row, text="参考音频降噪增强",
                       variable=self.denoise_var, font=FONT_SMALL,
                       fg=T["text_dim"], bg=T["bg_input"],
                       selectcolor=T["bg_hover"], activebackground=T["bg_input"],
                       activeforeground=T["text_dim"]).pack(side="left")

        self.normalize_var = tk.BooleanVar(value=False)
        tk.Checkbutton(toggle_row, text="文本规范化",
                       variable=self.normalize_var, font=FONT_SMALL,
                       fg=T["text_dim"], bg=T["bg_input"],
                       selectcolor=T["bg_hover"], activebackground=T["bg_input"],
                       activeforeground=T["text_dim"]).pack(side="left", padx=(16, 0))

        # ---- 输出区 ----
        tk.Label(p, text="🔈 生成结果", font=FONT_HEADER,
                 fg=T["text"], bg=T["bg_panel"]).pack(anchor="w", padx=16, pady=(6, 4))

        self.output_info = tk.Label(p, text="等待生成…", font=FONT_BODY,
                                    fg=T["text_dim"], bg=T["bg_panel"])
        self.output_info.pack(anchor="w", padx=16, pady=(0, 4))

        # 波形画布
        self.wave_canvas = tk.Canvas(p, height=80, bg=T["bg_input"],
                                     highlightthickness=0)
        self.wave_canvas.pack(fill="x", padx=14, pady=(0, 8))

        # 播放按钮行
        btn_row = tk.Frame(p, bg=T["bg_panel"])
        btn_row.pack(fill="x", padx=14)

        self.play_btn = tk.Button(btn_row, text="▶️  播放", font=FONT_BODY,
                                  bg=T["bg_input"], fg=T["text"],
                                  activebackground=T["accent"], activeforeground="white",
                                  relief="flat", cursor="hand2", padx=16, pady=6,
                                  state="disabled", command=self._on_play)
        self.play_btn.pack(side="left", padx=(0, 6))

        self.stop_btn = tk.Button(btn_row, text="⏹  停止", font=FONT_BODY,
                                  bg=T["bg_input"], fg=T["text"],
                                  activebackground=T["accent"], activeforeground="white",
                                  relief="flat", cursor="hand2", padx=16, pady=6,
                                  state="disabled", command=self._on_stop)
        self.stop_btn.pack(side="left", padx=(0, 6))

        self.save_btn = tk.Button(btn_row, text="💾  保存音频", font=FONT_BODY,
                                  bg=T["bg_input"], fg=T["text"],
                                  activebackground=T["success"], activeforeground="white",
                                  relief="flat", cursor="hand2", padx=16, pady=6,
                                  state="disabled", command=self._on_save)
        self.save_btn.pack(side="left")

        # progress area
        self.progress_frame = tk.Frame(p, bg=T["bg_panel"])
        self.progress_frame.pack(fill="x", padx=14, pady=(10, 0))

        self.progress_info = tk.Label(self.progress_frame, text="",
                                      font=FONT_SMALL, fg=T["text_dim"], bg=T["bg_panel"],
                                      anchor="w")
        self.progress_info.pack(fill="x", pady=(0, 4))

        self.gen_progress = tk.Canvas(self.progress_frame, height=6, bg=T["bg_input"],
                                      highlightthickness=0)
        self.gen_progress.pack(fill="x")
        self._prog_bar = self.gen_progress.create_rectangle(0, 0, 0, 6,
                                                            fill=T["accent"], outline="")
        self._progress_animating = False
        self._progress_after_id = None
        self._progress_start_time = 0
        self._progress_phase = 0
        self._chunk_progress_active = False  # 收到真实chunk后切换为真实进度

        # 底部版本
        tk.Label(p, text=f"织梦克隆器 v{APP_VERSION} | 2B 参数 | RTX 4060",
                 font=("Microsoft YaHei UI", 8), fg=T["text_hint"], bg=T["bg_panel"]
                 ).pack(side="bottom", pady=(10, 10))

    # ==================================================================
    # 事件处理
    # ==================================================================
    def _set_status(self, text):
        try:
            self.status_lbl.config(text=text)
        except Exception:
            pass

    def _start_progress(self):
        self._progress_animating = True
        self._chunk_progress_active = False
        self._progress_start_time = time.time()
        self._progress_phase = 0
        self.progress_info.config(text="0%  |  Loading model...")
        self.gen_progress.coords(self._prog_bar, 0, 0, 0, 6)
        self._animate_progress()

    def _stop_progress(self, success=True):
        self._progress_animating = False
        self._chunk_progress_active = False
        if self._progress_after_id:
            self.after_cancel(self._progress_after_id)
            self._progress_after_id = None
        elapsed = time.time() - self._progress_start_time
        if success:
            w = self.gen_progress.winfo_width()
            self.gen_progress.coords(self._prog_bar, 0, 0, w, 6)
            self.progress_info.config(
                text=f"100%  |  Done!  |  Total: {elapsed:.1f}s",
                fg=THEME["success"])
        else:
            self.progress_info.config(
                text=f"Failed  |  Elapsed: {elapsed:.1f}s",
                fg=THEME["accent"])

    def _on_seed_random(self):
        if self.seed_random_var.get():
            self.seed_entry.config(state="disabled")
        else:
            self.seed_entry.config(state="normal")

    def _on_mode_change(self):
        mode = self.mode_var.get()
        hints = {
            "design": "🎨 无需参考音频 — 用文字描述声音特征（性别/年龄/语气/语速），从零创造全新声音",
            "clone": "🎛️ 上传参考音频 → 可选用 Control Instruction 控制情感/语速/风格，保留原音色",
            "ultimate": "🎙️ 上传参考音频 + 填入对应文字 → 极高保真度还原所有声音细节（最逼真的模式）",
            "tts": "📝 最简单的文字转语音 — 不需要上传音频，直接输入文本即可生成",
        }
        self.mode_hint.config(text=hints.get(mode, ""))

        # 全部隐藏
        self.ref_frame.pack_forget()
        self.prompt_frame.pack_forget()
        self.ctrl_frame.pack_forget()

        # 按模式重新显示
        if mode in ("clone", "ultimate"):
            self.ref_frame.pack(fill="x", padx=8, pady=(6, 0))
            # 切换模式时不清除已导入文件，保留状态
        if mode == "ultimate":
            self.prompt_frame.pack(fill="x", padx=8, pady=(4, 0))
        if mode != "ultimate":
            self.ctrl_frame.pack(fill="x", padx=8, pady=(8, 0))

    def _on_preset(self, value):
        for name, text in VOICE_PRESETS:
            if name == value and text:
                self.ctrl_text_box.delete("1.0", "end")
                self.ctrl_text_box.insert("1.0", text)
                return

    def _show_imported(self, path: str, resolved_audio: str):
        """显示已导入文件状态"""
        self.ref_path_var.set(path)
        self._ref_resolved_audio = resolved_audio

        # 隐藏空状态，显示已导入状态
        self.drop_icon.pack_forget()
        self.drop_label.pack_forget()
        self.imported_frame.pack(fill="x", expand=True, pady=6)

        # 只显示文件名，不显示完整路径
        fname = Path(path).name
        tag = "🎬" if is_video_file(path) else "🎵"
        self.imported_label.config(text=f"{tag}  {fname}")

    def _show_empty_drop(self):
        """显示空拖拽导入区"""
        self.imported_frame.pack_forget()
        self.drop_icon.pack(pady=(8, 0))
        self.drop_label.pack(pady=(2, 8))
        self.ref_path_var.set("")
        self._ref_resolved_audio = None

    def _clear_ref(self):
        """清除已导入的文件"""
        self._show_empty_drop()
        self._set_status("✅ 模型就绪，可以开始生成")

    def _on_drop(self, event):
        """拖拽文件到导入区"""
        # tkinterdnd2 返回的格式: {file1} {file2} ...
        raw = event.data.strip()
        if not raw:
            return
        # 去掉花括号
        path = raw.strip("{}")
        path = path.strip()
        if os.path.isfile(path):
            self._import_file(path)

    def _import_file(self, path: str):
        """导入音频/视频文件（自动提取音频或转码）"""
        ext = Path(path).suffix.lower()
        if is_video_file(path):
            self._set_status("🎬 检测到视频，正在提取音频…")
        elif ext in _CONVERT_AUDIO_EXTENSIONS or (ext not in {".wav"} and ext in AUDIO_EXTENSIONS):
            self._set_status(f"🔄 检测到 {ext} 音频格式，正在转换为 WAV…")
        else:
            self._set_status("📂 正在导入音频…")
        self.update_idletasks()
        try:
            audio_path = resolve_audio_path(
                path,
                output_dir=os.path.join(os.path.dirname(__file__), "output")
            )
            self._show_imported(path, audio_path)
            if audio_path != path:
                self._set_status(f"✅ 音频已就绪 — {Path(audio_path).name}")
            else:
                self._set_status("✅ 音频已导入")
        except Exception as e:
            messagebox.showerror("导入失败", f"处理音频文件失败：\n\n{e}")
            self._set_status("❌ 音频处理失败")

    def _browse_ref(self):
        """点击导入按钮"""
        path = filedialog.askopenfilename(
            title="选择参考音频/视频",
            filetypes=[
                ("音视频文件", "*.wav *.mp3 *.flac *.ogg *.m4a *.aac *.wma *.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv *.m4v *.mpg *.mpeg"),
                ("音频文件", "*.wav *.mp3 *.flac *.ogg *.m4a *.aac *.wma"),
                ("视频文件", "*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv *.m4v *.mpg *.mpeg"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            self._import_file(path)

    def _start_model_loading(self):
        self.gen_btn.config(text="⏳ 模型加载中，请稍候…", state="disabled", bg=THEME["text_hint"])

        def _load():
            try:
                self._set_status("⏳ 模型加载中…")
                get_model(status_callback=self._set_status)
                self.after(0, lambda: self._on_model_ready())
            except Exception as e:
                self.after(0, lambda: self._on_model_error(str(e)))

        threading.Thread(target=_load, daemon=True).start()

    def _on_model_ready(self):
        self._set_status("✅ 模型就绪，可以开始生成")
        self.gen_btn.config(text="🔊  开始生成语音", state="normal", bg=THEME["accent"])

    def _on_model_error(self, msg):
        self._set_status(f"❌ 模型加载失败: {msg}")
        self.gen_btn.config(text="❌ 模型加载失败", state="disabled", bg=THEME["text_hint"])
        messagebox.showerror("启动失败", f"模型加载失败：\n\n{msg}")

    def _update_text_count(self, event=None):
        """更新文本字数"""
        text = self.target_text_box.get("1.0", "end-1c").strip()
        char_count = len(text)
        est_seconds = max(1, int(char_count * 0.2 + 2))
        if char_count == 0:
            self.text_count_label.config(text="0字", fg=THEME["text_hint"])
        elif est_seconds < 60:
            self.text_count_label.config(text=f"{char_count}字 (~{est_seconds}秒)", fg=THEME["text_dim"])
        else:
            self.text_count_label.config(text=f"{char_count}字 (~{est_seconds//60}分{est_seconds%60}秒)", fg=THEME["accent"])

    def _on_generate(self):
        if self._generating:
            messagebox.showwarning("提示", "正在生成中，请稍候…")
            return

        # 重置部分结果状态
        self._partial_chunks = []
        self._generation_params = None

        target_text = self.target_text_box.get("1.0", "end-1c").strip()
        if not target_text:
            messagebox.showwarning("提示", "请输入 Target Text（要说的内容）")
            return

        mode = self.mode_var.get()
        ctrl_text = self.ctrl_text_box.get("1.0", "end-1c").strip()
        # 使用解析后的音频路径（视频已提取为音频）
        ref_path = self._ref_resolved_audio or None
        prompt_text = None

        if mode == "ultimate":
            prompt_text = self.prompt_text_box.get("1.0", "end-1c").strip() or None

        # ── 确定实际运行模式 ──
        # 极致克隆需要 prompt_wav + prompt_text 成对出现
        # 如果用户选了极致克隆但没填文字，自动降级为可控克隆
        effective_mode = mode
        if mode == "ultimate" and ref_path and not prompt_text:
            effective_mode = "clone"
            print("[INFO] 极致克隆模式缺少prompt_text，自动降级为可控克隆")
            self._set_status("⚠️ 未填写参考音频文字内容，已自动切换为可控克隆模式")
        elif mode == "ultimate" and not ref_path:
            effective_mode = "design"
            self._set_status("⚠️ 未上传参考音频，已切换为声音设计模式")

        if effective_mode != "ultimate" and ctrl_text:
            final_text = f"({ctrl_text}){target_text}"
        else:
            final_text = target_text

        cfg = self.cfg_var.get()
        steps = self.steps_var.get()
        seed = None if self.seed_random_var.get() else int(self.seed_var.get() or "42")
        # 模型 generate API 不支持 seed 参数，通过 torch/random 设置随机种子
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
            torch.manual_seed(seed)
            if torch.cuda.is_available():
                torch.cuda.manual_seed_all(seed)

        # 设置 prompt_wav / prompt_text / ref_wav
        if effective_mode == "ultimate" and prompt_text and ref_path:
            # 极致克隆: prompt_wav + prompt_text (音频续写) + ref_wav (音色隔离)
            prompt_wav = ref_path
            ref_wav = ref_path
        elif effective_mode == "clone" and ref_path:
            # 可控克隆: 只使用 reference_wav_path
            prompt_wav = None
            prompt_text = None
            ref_wav = ref_path
        else:
            # 声音设计 / 基础TTS: 不使用任何参考音频
            prompt_wav = None
            prompt_text = None
            ref_wav = None

        self._generating = True
        self._cancel_event.clear()
        self.gen_btn.config(text="⏳  生成中…", bg=THEME["text_hint"], state="disabled")
        self.play_btn.config(state="disabled")
        self.save_btn.config(state="disabled")
        self.stop_btn.config(state="normal", text="⏹ 取消生成")
        self._set_status("🔊 正在生成语音…")
        self._start_progress()

        def _split_text(text, max_chars=100):
            """将长文本按标点符号分段，每段不超过max_chars字符"""
            if len(text) <= max_chars:
                return [text]

            # 中英文标点
            puncts = r'[。！？；\.\!\?\;\n]'
            sentences = re.split(f'({puncts})', text)
            
            segments = []
            current = ""
            for i, part in enumerate(sentences):
                if not part:
                    continue
                # 如果是标点，附加到当前段
                if re.match(puncts, part):
                    current += part
                    if len(current) >= max_chars * 0.7:  # 达到70%就分段
                        segments.append(current.strip())
                        current = ""
                else:
                    # 如果添加这部分会超长，先保存当前段
                    if current and len(current) + len(part) > max_chars:
                        segments.append(current.strip())
                        current = part
                    else:
                        current += part
            
            if current.strip():
                segments.append(current.strip())
            
            return [s for s in segments if s]

        def _gen():
            try:
                self.after(0, lambda: self._set_status("🔊 正在加载模型..."))
                print("[DEBUG] 开始加载模型...")
                model = get_model(status_callback=self._set_status)
                print("[DEBUG] 模型加载完成")
                
                all_chunks = []
                gen_start = time.time()
                total_segments = 1

                # 长文本分段处理
                text_segments = _split_text(final_text, max_chars=100)
                total_segments = len(text_segments)
                print(f"[DEBUG] 文本分为 {total_segments} 段")
                
                if total_segments > 1:
                    self.after(0, lambda: self._set_status(
                        f"🔊 长文本已分为 {total_segments} 段，正在生成第 1 段..."))
                
                for seg_idx, segment in enumerate(text_segments):
                    if self._cancel_event.is_set():
                        print("[DEBUG] 用户取消")
                        break
                    
                    print(f"[DEBUG] 开始生成第 {seg_idx+1}/{total_segments} 段: {segment[:20]}...")
                    if total_segments > 1:
                        self.after(0, lambda i=seg_idx: self._set_status(
                            f"🔊 正在生成第 {i+1}/{total_segments} 段..."))
                    
                    gen_iter = model.generate_streaming(
                        text=segment, prompt_wav_path=prompt_wav,
                        prompt_text=prompt_text, reference_wav_path=ref_wav,
                        cfg_value=cfg, inference_timesteps=steps,
                        denoise=self.denoise_var.get(),
                        normalize=self.normalize_var.get(),
                    )
                    self._current_gen = gen_iter
                    print("[DEBUG] generator 创建成功，开始迭代...")

                    chunk_count = 0
                    for chunk in gen_iter:
                        if self._cancel_event.is_set():
                            print("[DEBUG] 生成中被取消")
                            break
                        all_chunks.append(chunk)
                        self._partial_chunks = list(all_chunks)
                        n = len(all_chunks)
                        chunk_count += 1
                        elapsed = time.time() - gen_start
                        print(f"[DEBUG] 收到 chunk {chunk_count}, 总耗时 {elapsed:.1f}s")
                        self.after(0, lambda n=n, e=elapsed: self._on_chunk_progress(n, e))
                    
                    print(f"[DEBUG] 第 {seg_idx+1} 段完成，共 {chunk_count} chunks")
                    
                    # 段间释放显存
                    if seg_idx < total_segments - 1:
                        try:
                            if torch.cuda.is_available():
                                torch.cuda.empty_cache()
                        except Exception:
                            pass
                
                chunks = all_chunks

                if self._cancel_event.is_set():
                    # 取消时，保存已有的部分结果
                    if chunks:
                        partial_wav = np.concatenate(chunks)
                        self._partial_sr = model.tts_model.sample_rate
                        self.after(0, lambda w=partial_wav, sr=self._partial_sr: self._gen_cancelled_with_partial(w, sr))
                    else:
                        self.after(0, self._gen_cancelled)
                    return

                if chunks:
                    wav = np.concatenate(chunks)
                else:
                    raise RuntimeError('No audio generated')

                self._last_audio = wav
                self._last_sr = model.tts_model.sample_rate
                dur = len(wav) / self._last_sr
                self.after(0, lambda: self._gen_done(dur, wav))
            except GeneratorExit:
                self.after(0, self._gen_cancelled)
            except Exception as e:
                err_msg = traceback.format_exc()
                print(f"[ERROR] 生成失败:\n{err_msg}", file=sys.stderr)
                # 写入错误日志
                try:
                    with open(os.path.join(os.path.dirname(__file__), "error.log"), "a", encoding="utf-8") as f:
                        f.write(f"\n{'='*60}\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] 生成错误:\n{err_msg}\n")
                except Exception:
                    pass
                self.after(0, lambda m=str(e): self._gen_error(m))
            finally:
                # 确保 generator 被正确关闭
                if self._current_gen is not None:
                    try:
                        self._current_gen.close()
                    except Exception:
                        pass
                    self._current_gen = None

        threading.Thread(target=_gen, daemon=True).start()

    def _gen_done(self, dur, wav):
        self._generating = False
        self._stop_progress(success=True)
        self.gen_btn.config(text="🔊  开始生成语音", bg=THEME["accent"], state="normal")
        self.play_btn.config(state="normal")
        self.stop_btn.config(state="normal", text="⏹ 停止")
        self.save_btn.config(state="normal")
        elapsed = time.time() - self._progress_start_time
        self._set_status(f"✅ 生成完成 — {dur:.1f}秒音频 (耗时 {elapsed:.1f}s)")
        self.output_info.config(
            text=f"时长: {dur:.2f}s | 采样率: {self._last_sr}Hz | 样本数: {len(wav):,}")
        self._draw_waveform(wav)
        self._on_play()


    def _gen_error(self, msg):
        self._generating = False
        self._stop_progress(success=False)
        self.gen_btn.config(text="🔊  开始生成语音", bg=THEME["accent"], state="normal")
        self.stop_btn.config(state="disabled", text="⏹ 停止")
        self._set_status(f"❌ 生成失败: {msg}")
        messagebox.showerror("生成失败", f"语音生成出错：\n\n{msg}")

    def _gen_cancelled(self):
        """取消生成 - 无部分结果"""
        self._generating = False
        self._current_gen = None
        self._stop_progress(success=False)
        self.progress_info.config(text="已取消", fg=THEME["text_dim"])
        self.gen_btn.config(text="🔊  开始生成语音", bg=THEME["accent"], state="normal")
        self.stop_btn.config(state="disabled", text="⏹ 停止")
        self._set_status("⏹ 生成已取消")
        self._partial_chunks = []
        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def _gen_cancelled_with_partial(self, partial_wav, sample_rate):
        """取消生成 - 有部分结果，可以播放和保存"""
        self._generating = False
        self._current_gen = None
        self._stop_progress(success=False)

        # 保存部分结果为可播放/可保存的音频
        self._last_audio = partial_wav
        self._last_sr = sample_rate
        dur = len(partial_wav) / sample_rate

        self.progress_info.config(
            text=f"已取消 | 已生成 {dur:.1f}s 片段", fg=THEME["text_dim"])
        self.gen_btn.config(text="🔄  继续生成", bg=THEME["accent"], state="normal")
        self.play_btn.config(state="normal")
        self.save_btn.config(state="normal")
        self.stop_btn.config(state="disabled", text="⏹ 停止")
        self._set_status(f"⏹ 已取消 — 可播放已生成的 {dur:.1f}s 片段，或点击「继续生成」重新合成")
        self.output_info.config(
            text=f"部分结果: {dur:.2f}s | 采样率: {sample_rate}Hz | 样本数: {len(partial_wav):,}")
        self._draw_waveform(partial_wav)

        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def _animate_progress(self):
        if not self._progress_animating:
            return
        # 收到真实chunk数据后，停止假动画，交给 _on_chunk_progress 处理
        if self._chunk_progress_active:
            return
        w = max(self.gen_progress.winfo_width(), 400)
        bar_w = w * 0.3
        speed = 0.02
        self._progress_phase = (self._progress_phase + speed) % 1.0
        x0 = self._progress_phase * (w + bar_w) - bar_w
        x1 = x0 + bar_w
        x0 = max(0, min(x0, w))
        x1 = max(0, min(x1, w))
        self.gen_progress.coords(self._prog_bar, x0, 0, x1, 6)
        elapsed = time.time() - self._progress_start_time
        self.progress_info.config(
            text=f"Loading...  |  Elapsed: {elapsed:.0f}s",
            fg=THEME["text_dim"])
        self._progress_after_id = self.after(50, self._animate_progress)

    def _on_chunk_progress(self, chunk_count, elapsed):
        if not self._progress_animating:
            return
        # 第一次收到真实chunk，切换到真实进度模式
        if not self._chunk_progress_active:
            self._chunk_progress_active = True
        target_text = self.target_text_box.get("1.0", "end-1c").strip()
        text_len = len(target_text)
        # 每10个字符大约产生1个chunk
        est_total = max(10, text_len * 0.5)
        avg_per_chunk = elapsed / max(1, chunk_count)
        remaining = avg_per_chunk * max(0, est_total - chunk_count)
        pct = min(95, int(chunk_count / max(1, est_total) * 100))
        w = max(self.gen_progress.winfo_width(), 400)
        bar_width = int(w * pct / 100)
        self.gen_progress.coords(self._prog_bar, 0, 0, bar_width, 6)
        eta_str = f"~{remaining:.0f}s" if remaining > 1 else "Almost done..."
        self.progress_info.config(
            text=f"{pct}%  |  {elapsed:.0f}s elapsed  |  ETA: {eta_str}  |  iter {chunk_count}",
            fg=THEME["text_dim"])


    def _draw_waveform(self, wav):
        c = self.wave_canvas
        c.delete("all")
        w = max(c.winfo_width(), 400); h = 80
        step = max(1, len(wav) // w)
        samples = wav[::step]
        mx = max(abs(samples.max()), abs(samples.min()), 1e-8)
        samples = samples / mx
        mid = h / 2
        for i in range(min(w, len(samples)) - 1):
            y1 = mid - samples[i] * (h / 2 - 6)
            y2 = mid - samples[i + 1] * (h / 2 - 6)
            c.create_line(i, y1, i + 1, y2, fill=THEME["accent"], width=1)

    def _on_play(self):
        if self._last_audio is None:
            return
        self._playing = True
        self.play_btn.config(text="⏸  播放中…", bg=THEME["accent"])

        def _play():
            try:
                sd.play(self._last_audio, samplerate=self._last_sr)
                sd.wait()
            except Exception:
                pass
            finally:
                self._playing = False
                self.after(0, lambda: self.play_btn.config(
                    text="▶️  播放", bg=THEME["bg_input"]))

        threading.Thread(target=_play, daemon=True).start()

    def _on_stop(self):
        if self._generating:
            self._cancel_event.set()
            self._set_status("⏹ 正在取消生成...")
            self.stop_btn.config(state="disabled")
            # 立即尝试关闭 generator，加速取消响应
            if self._current_gen is not None:
                try:
                    self._current_gen.close()
                except Exception:
                    pass
            return
        try:
            sd.stop()
        except Exception:
            pass
        self._playing = False
        self.play_btn.config(text="▶️  播放", bg=THEME["bg_input"])

    def _on_save(self):
        if self._last_audio is None:
            return
        path = filedialog.asksaveasfilename(
            title="保存音频", defaultextension=".wav",
            filetypes=[("WAV 文件", "*.wav"), ("所有", "*.*")],
            initialfile="zhimeng_output.wav",
        )
        if path:
            sf.write(path, self._last_audio, self._last_sr)
            self._set_status(f"💾 已保存到: {path}")
            messagebox.showinfo("已保存", f"音频已保存到：\n{path}")

    def _on_close(self):
        self._cancel_event.set()
        self._progress_animating = False
        if self._progress_after_id:
            self.after_cancel(self._progress_after_id)
        try:
            sd.stop()
        except Exception:
            pass
        self.destroy()


# ============================================================================
# 启动入口
# ============================================================================
def main():
    app = ZhiMengApp()
    app.mainloop()


if __name__ == "__main__":
    main()







