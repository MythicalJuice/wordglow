"""Command line: wordglow video.mp4"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__, core


class UserError(Exception):
    """A problem the person can fix; shown without a traceback."""


def video_size(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    streams = json.loads(result.stdout or "{}").get("streams") or []
    if result.returncode or not streams:
        raise UserError(f"{path} doesn't look like a video ffmpeg can read.")
    stream = streams[0]
    width, height = stream["width"], stream["height"]
    # Phones store vertical video sideways with a rotation flag.
    rotation = next((d["rotation"] for d in stream.get("side_data_list", []) if "rotation" in d), 0)
    if abs(int(rotation)) % 180 == 90:
        width, height = height, width
    return width, height


def read_audio(path):
    """Decode to the 16 kHz mono samples Whisper expects.

    Using ffmpeg here avoids faster-whisper's own decoder, which breaks with
    newer PyAV versions.
    """
    import numpy as np

    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True,
    )
    if result.returncode or not result.stdout:
        raise UserError(f"Couldn't find any sound in {path}.")
    return np.frombuffer(result.stdout, dtype=np.float32)


def transcribe(path, model_name, language):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise UserError(
            "Listening to the video needs one more package:\n"
            "  pip install faster-whisper\n"
            "Or bring your own subtitles with --srt."
        ) from None
    audio = read_audio(path)
    print(f"Listening to the video ({model_name} model, downloaded on first use)...")
    model = WhisperModel(model_name, device="auto", compute_type="auto")
    segments, _ = model.transcribe(audio,language=language, word_timestamps=True, vad_filter=True)
    return [core.Word(w.word.strip(), w.start, w.end) for s in segments for w in s.words or []]


def burn(video, ass_text, output):
    with tempfile.TemporaryDirectory() as folder:
        # Running inside the folder avoids escaping paths in the ffmpeg filter.
        Path(folder, "captions.ass").write_text(ass_text, encoding="utf-8")
        result = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(video.resolve()),
             "-map", "0:v:0", "-map", "0:a?", "-vf", "ass=captions.ass",
             "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output.resolve())],
            cwd=folder, capture_output=True, text=True,
        )
    if result.returncode:
        raise UserError(f"ffmpeg could not make the video:\n{result.stderr.strip()}")


def build_parser():
    p = argparse.ArgumentParser(prog="wordglow", description="Word-by-word captions for short videos.")
    p.add_argument("video", type=Path)
    p.add_argument("-o", "--output", type=Path, help="default: <video>.captioned.mp4")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--srt", type=Path, help="use these subtitles instead of listening")
    source.add_argument("--words", type=Path, help="use a corrected .words.json file")
    p.add_argument("--model", default="small", help="Whisper model: tiny, base, small, medium, large-v3")
    p.add_argument("--language", help="for example el or en (default: detect)")
    p.add_argument("--style", choices=core.STYLES, default="glow")
    p.add_argument("--color", default="#FFD400", help="color of the spoken word")
    p.add_argument("--font", default="Arial", help="any font installed on this computer")
    p.add_argument("--size", type=float, default=1.0, help="1.2 is 20%% bigger")
    p.add_argument("--position", choices=list(core.POSITIONS), default="bottom")
    p.add_argument("--max-words", type=int, default=3, help="words on screen at once")
    p.add_argument("--keep-case", action="store_true", help="don't turn text into capitals")
    p.add_argument("--ass-only", action="store_true", help="save the .ass file, don't make a video")
    p.add_argument("--version", action="version", version=__version__)
    return p


def run(args):
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise UserError(f"{tool} is missing. Install it from https://ffmpeg.org/download.html")
    for path in (args.video, args.srt, args.words):
        if path and not path.is_file():
            raise UserError(f"Can't find {path}")
    if args.max_words < 1 or args.size <= 0:
        raise UserError("--max-words and --size must be above zero.")
    output = args.output or args.video.with_suffix(".captioned.mp4")
    if output.resolve() == args.video.resolve():
        raise UserError("The output would overwrite your original video. Pick another name.")
    try:
        core.ass_color(args.color)
    except ValueError as error:
        raise UserError(str(error)) from None

    width, height = video_size(args.video)
    if args.srt:
        words = core.words_from_srt(args.srt.read_text(encoding="utf-8-sig"))
    elif args.words:
        try:
            words = core.words_from_json(args.words.read_text(encoding="utf-8-sig"))
        except (ValueError, KeyError, TypeError) as error:
            raise UserError(f"{args.words} isn't a valid words file: {error}") from None
    else:
        words = transcribe(args.video, args.model, args.language)
        saved = args.video.with_suffix(".words.json")
        if saved.exists():
            saved = args.video.with_suffix(".new.words.json")
        saved.write_text(core.words_to_json(words), encoding="utf-8")
        print(f"Saved the words to {saved}. Fix any mistakes there, then run again with --words.")
    if not words:
        raise UserError("No words found, so there is nothing to caption.")

    ass_text = core.build_ass(
        words, width, height, style=args.style, color=args.color, font=args.font, size=args.size,
        position=args.position, max_words=args.max_words, uppercase=not args.keep_case,
    )
    if args.ass_only:
        output = args.output or args.video.with_suffix(".ass")
        output.write_text(ass_text, encoding="utf-8")
    else:
        print("Making the video...")
        burn(args.video, ass_text, output)
    print(f"Done: {output}")


def main(argv=None):
    try:
        run(build_parser().parse_args(argv))
    except UserError as error:
        print(f"wordglow: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
