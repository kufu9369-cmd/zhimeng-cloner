# 🎙️ 织梦克隆器 (ZhiMeng Cloner)

> AI 语音合成桌面应用 —— 声音设计 / 可控克隆 / 极致克隆 / 基础TTS

<p align="center">
  <img src="assets/zhimeng_logo.png" alt="织梦克隆器" width="200">
</p>

<p align="center">
  <a href="https://github.com/OpenBMB/VoxCPM"><img src="https://img.shields.io/badge/Powered%20by-VoxCPM2-blue" alt="Powered by VoxCPM2"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-green" alt="Python"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-orange" alt="License"></a>
</p>

## ✨ 功能

| 模式 | 说明 | 需要参考音频 |
|:---:|---|:---:|
| 🎨 **声音设计** | 用文字描述创造全新声音（性别/年龄/语气/语速） | ❌ |
| 🎛️ **可控克隆** | 克隆音色 + 可选风格控制（情绪/语速） | ✅ |
| 🎙️ **极致克隆** | 最高保真度还原所有声音细节（音频续写） | ✅ + 文字 |
| 📝 **基础 TTS** | 最简单的文字转语音 | ❌ |

## 🚀 快速开始

### 安装依赖

```bash
pip install voxcpm torch torchaudio soundfile sounddevice librosa \
    imageio_ffmpeg numpy tkinterdnd2 funasr modelscope \
    transformers einops gradio pydantic tqdm safetensors \
    huggingface-hub wetext inflect
```

或双击 `安装依赖.bat`

### 启动

```bash
# 桌面应用（推荐）
pythonw desktop_app.py

# Web 界面
python app.py --port 8808
```

首次运行自动从 HuggingFace 下载模型（~4.7GB）。  
> 💡 断网环境：将模型文件放入 `models/` 目录即可，程序优先加载本地模型。

## 🖥️ 系统要求

| 项目 | 要求 |
|------|------|
| Python | ≥ 3.10 |
| GPU | NVIDIA RTX 2060+（8GB+ VRAM） |
| 存储 | ~5GB（模型） |
| 系统 | Windows 10/11 / Linux / macOS |

## 📦 目录结构

```
VoxCPM/
├── desktop_app.py          ← 桌面应用（tkinter）
├── app.py                  ← Web 界面（Gradio）
├── models/                 ← 本地模型（可选）
├── assets/                 ← 图标和素材
├── 启动织梦桌面版.bat       ← 快捷启动
├── 安装依赖.bat             ← 一键安装环境
└── output/                 ← 生成音频输出
```

## 🛠️ 技术栈

- **模型**: VoxCPM2 (OpenBMB, 2B 参数, 30 语言)
- **推理**: PyTorch CUDA bfloat16
- **桌面**: Python Tkinter + tkinterdnd2
- **Web**: Gradio
- **音频**: librosa / soundfile / 48kHz 输出

## 📜 许可

本项目基于 [VoxCPM](https://github.com/OpenBMB/VoxCPM) (Apache 2.0) 构建。  
上层 UI（`desktop_app.py` / `app.py`）为原创开发。

## ⚠️ 免责声明

本工具仅供学习研究使用。**禁止**用于冒充、欺诈、虚假信息生成。使用者对生成内容承担全部责任。

---

<p align="center"><b>织梦克隆器</b> — 让 AI 拥有你的声音 🎤</p>
