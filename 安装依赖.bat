@echo off
chcp 65001 >nul
title 织梦克隆器 - 环境安装
echo   === 织梦克隆器 环境初始化 ===
echo.
echo   正在安装依赖，请稍候...
echo.

pip install voxcpm torch torchaudio soundfile sounddevice librosa^
 imageio_ffmpeg numpy tkinterdnd2 funasr modelscope^
 transformers einops gradio pydantic tqdm safetensors^
 huggingface-hub wetext inflect --quiet

if %errorlevel% neq 0 (
    echo.
    echo ❌ 安装失败，请检查网络连接后重试
    pause
    exit /b 1
)

echo.
echo ✅ 依赖安装完成！
echo    现在可以双击 "启动织梦桌面版.bat" 启动程序
echo.
pause
