"""音频处理服务：去噪、降噪、格式转换"""
import os
import subprocess
import tempfile
from pathlib import Path


def denoise_audio(input_path: str, output_path: str) -> str:
    """
    使用 ffmpeg 的 RNNoise 或简易降噪处理音频。
    先用 lowpass + highpass 滤除极端频率噪声，再用 compand 压缩动态范围。
    """
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-af",
        "highpass=f=80,lowpass=f=14000,"
        "compand=gain=6,areverse,"
        "compand=gain=6,areverse",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def extract_audio(input_path: str, output_path: str = "") -> str:
    """从视频或音频文件中提取音频，统一转为 wav 格式"""
    if not output_path:
        output_path = str(Path(input_path).with_suffix(".wav"))
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "22050",
        "-ac", "1",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def get_duration(input_path: str) -> float:
    """获取媒体文件时长（秒）"""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        input_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return float(result.stdout.strip())


def convert_to_mp3(input_path: str, output_path: str = "") -> str:
    """将 wav 转为 mp3"""
    if not output_path:
        output_path = str(Path(input_path).with_suffix(".mp3"))
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-codec:a", "libmp3lame",
        "-b:a", "128k",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def concat_audio_segments(segment_paths: list[str], output_path: str) -> str:
    """将多个音频段拼接为一个文件"""
    if len(segment_paths) == 1:
        import shutil
        shutil.copy(segment_paths[0], output_path)
        return output_path

    # 先将所有 WAV 转为统一格式的中间文件
    tmp_dir = os.path.dirname(output_path) or tempfile.gettempdir()
    intermediate = []
    for i, p in enumerate(segment_paths):
        inter = os.path.join(tmp_dir, f"_inter_{i}.mp3")
        cmd = ["ffmpeg", "-y", "-i", p, "-codec:a", "libmp3lame", "-b:a", "128k", "-ac", "1", "-ar", "22050", inter]
        subprocess.run(cmd, check=True, capture_output=True)
        intermediate.append(inter)

    list_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
    for p in intermediate:
        abs_p = Path(p).resolve()
        list_file.write(f"file '{abs_p}'\n")
    list_file.close()

    cmd = [
        "ffmpeg", "-y", "-f", "concat",
        "-safe", "0",
        "-i", list_file.name,
        "-c:a", "libmp3lame",
        "-b:a", "128k",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    os.unlink(list_file.name)
    # 清理中间文件
    for f in intermediate:
        try:
            os.unlink(f)
        except OSError:
            pass
    return output_path
