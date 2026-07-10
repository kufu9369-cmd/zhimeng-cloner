"""
织梦克隆器 Test Script
功能: 基础TTS / 声音设计 / 声音克隆
"""
import sys
import os

def test_import():
    """Test module import"""
    try:
        from voxcpm import VoxCPM
        print("[OK] VoxCPM import successful")
        return True
    except Exception as e:
        print(f"[FAIL] Import error: {e}")
        return False

def test_basic_tts(output_dir="."):
    """Test basic Chinese TTS"""
    from voxcpm import VoxCPM
    import soundfile as sf
    import time

    print("\n=== Basic TTS Test ===")
    print("Loading model from openbmb/VoxCPM2 ...")

    t0 = time.time()
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
    print(f"Model loaded in {time.time() - t0:.1f}s")

    text = "你好，欢迎使用VoxCPM2语音合成系统。这是一个基于连续表征的多语言语音合成模型。"
    print(f'Generating: "{text}"')

    t0 = time.time()
    wav = model.generate(
        text=text,
        cfg_value=2.0,
        inference_timesteps=10,
    )
    print(f"Generated in {time.time() - t0:.1f}s, {len(wav)/model.tts_model.sample_rate:.1f}s audio")

    output = os.path.join(output_dir, "voxcpm2_demo.wav")
    sf.write(output, wav, model.tts_model.sample_rate)
    print(f"Saved to {output}")
    return True

def test_voice_design(output_dir="."):
    """Test voice design (zero-shot voice creation)"""
    from voxcpm import VoxCPM
    import soundfile as sf
    import time

    print("\n=== Voice Design Test ===")
    print("Loading model...")
    t0 = time.time()
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
    print(f"Loaded in {time.time() - t0:.1f}s")

    # Chinese voice design
    text = "(A young woman, gentle and sweet voice, speaking at normal speed)你好，欢迎来到VoxCPM2！这是一个可以创造全新声音的语音合成系统。"
    print(f'Generating: "{text}"')

    t0 = time.time()
    wav = model.generate(
        text=text,
        cfg_value=2.0,
        inference_timesteps=10,
    )
    print(f"Generated in {time.time() - t0:.1f}s")

    output = os.path.join(output_dir, "voxcpm2_voice_design.wav")
    sf.write(output, wav, model.tts_model.sample_rate)
    print(f"Saved to {output}")
    return True

if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__), "output")
    os.makedirs(output_dir, exist_ok=True)

    if not test_import():
        sys.exit(1)

    try:
        test_basic_tts(output_dir)
    except Exception as e:
        print(f"[ERROR] Basic TTS failed: {e}")

    try:
        test_voice_design(output_dir)
    except Exception as e:
        print(f"[ERROR] Voice design failed: {e}")

    print(f"\n=== Done ===")
    print(f"Output files in: {output_dir}")
