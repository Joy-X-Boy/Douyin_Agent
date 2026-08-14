"""合成：拼接片段 + 叠加配音 + 烧录字幕 + 可选 BGM，输出成品 mp4（moviepy + ffmpeg）。"""
import subprocess
import tempfile
from pathlib import Path
from moviepy import VideoFileClip, AudioFileClip, concatenate_videoclips, CompositeAudioClip


def _build_srt(shots: list[dict]) -> str:
    lines = []
    t = 0.0
    for i, s in enumerate(shots, 1):
        dur = float(s.get("duration", 5))
        start = _srt_time(t)
        end = _srt_time(t + dur)
        text = (s.get("narration") or "").replace("\n", " ")
        lines.append(f"{i}\n{start} --> {end}\n{text}\n")
        t += dur
    return "\n".join(lines)


def _srt_time(sec: float) -> str:
    ms = int((sec - int(sec)) * 1000)
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def compose(final_path: str, clips: list[dict], bgm_path: str | None = None):
    """
    clips: [{video, audio(optional), narration, duration}]
    """
    video_clips = []
    for c in clips:
        v = VideoFileClip(c["video"])
        audio = c.get("audio")
        if audio and Path(audio).exists():
            a = AudioFileClip(audio)
            if a.duration > v.duration:
                v = v.set_duration(a.duration)  # 冻结末帧对齐配音
            v = v.set_audio(a)
        video_clips.append(v)

    final = concatenate_videoclips(video_clips, method="compose")

    if bgm_path and Path(bgm_path).exists():
        bgm = AudioFileClip(bgm_path).volumex(0.12).set_duration(final.duration)
        final = final.set_audio(
            CompositeAudioClip([final.audio, bgm]) if final.audio else bgm
        )

    tmp = Path(final_path).with_suffix(".tmp.mp4")
    final.write_videofile(str(tmp), codec="libx264", audio_codec="aac", fps=24)
    for v in video_clips:
        v.close()

    # 烧录字幕（尽力而为：缺字体/滤镜失败时不阻断出片）
    srt_path = tmp.with_suffix(".srt")
    srt_path.write_text(_build_srt(clips), encoding="utf-8")
    vf = f"subtitles={srt_path.name}:force_style='FontSize=28,PrimaryColour=&H00FFFFFF&,OutlineColour=&H000000000&,BackColour=&H80000000&,Bold=1'"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp), "-vf", vf, "-c:a", "copy", str(final_path)],
            check=True, cwd=str(tmp.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception as e:
        print(f"[compose] 字幕烧录失败，跳过字幕：{e}")
        import shutil
        shutil.copy(tmp, final_path)
    _safe_unlink(tmp)
    _safe_unlink(srt_path)
    return str(final_path)


def _safe_unlink(p):
    try:
        Path(p).unlink(missing_ok=True)
    except Exception:
        pass
