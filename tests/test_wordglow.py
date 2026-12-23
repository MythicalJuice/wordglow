import shutil
import subprocess

import pytest

from wordglow import cli, core
from wordglow.core import Word

SRT = """1
00:00:00,200 --> 00:00:01,400
Καλημέρα από την

2
00:00:01,400 --> 00:00:02,600
<i>Κύπρο</i> my friends!
"""


@pytest.mark.parametrize("text,expected", [
    ("καλημέρα", "ΚΑΛΗΜΕΡΑ"),
    ("Κύπρος", "ΚΥΠΡΟΣ"),
    ("ρολόι", "ΡΟΛΟΪ"),
    ("προϊόν", "ΠΡΟΪΟΝ"),
    ("αύριο", "ΑΥΡΙΟ"),
    ("ή", "Ή"),
    ("café", "CAFÉ"),
])
def test_smart_upper(text, expected):
    assert core.smart_upper(text) == expected


def test_srt_words_fill_their_cue():
    words = core.words_from_srt(SRT)
    assert [w.text for w in words] == ["Καλημέρα", "από", "την", "Κύπρο", "my", "friends!"]
    assert words[0].start == pytest.approx(0.2)
    assert words[2].end == pytest.approx(1.4)


def test_words_json_round_trip():
    words = [Word("γεια", 0.0, 0.5)]
    assert core.words_from_json(core.words_to_json(words)) == words


def test_groups_break_on_pause_sentence_and_count():
    words = [Word("one.", 0, .2), Word("two", .2, .4), Word("three", 2, 2.2),
             Word("a", 2.2, 2.3), Word("b", 2.3, 2.4), Word("c", 2.4, 2.5)]
    assert [[w.text for w in g] for g in core.group_words(words)] == [
        ["one."], ["two"], ["three", "a", "b"], ["c"]]


@pytest.mark.parametrize("style", core.STYLES)
def test_captions_never_overlap(style):
    words = core.words_from_srt(SRT) + [Word("late", 2.55, 2.55)]
    ass = core.build_ass(words, 1080, 1920, style=style)
    times = [line.split(",")[1:3] for line in ass.splitlines() if line.startswith("Dialogue")]
    assert times
    assert all(start < end for start, end in times)
    assert all(a[1] <= b[0] for a, b in zip(times, times[1:]))


def test_text_cannot_inject_style_commands():
    ass = core.build_ass([Word("{\\fs500}hi", 0, 1)], 1080, 1920, style="clean")
    assert "{\\FS500}" not in ass


def test_bad_color_is_a_clear_error():
    with pytest.raises(ValueError):
        core.ass_color("yellow")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_makes_a_video(tmp_path):
    video, srt = tmp_path / "my clip's.mp4", tmp_path / "a.srt"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=navy:s=270x480:d=3", str(video)], check=True)
    srt.write_text(SRT, encoding="utf-8")
    assert cli.main([str(video), "--srt", str(srt)]) == 0
    assert cli.video_size(tmp_path / "my clip's.captioned.mp4") == (270, 480)


def test_refuses_to_overwrite_original(tmp_path, capsys):
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    video = tmp_path / "a.mp4"
    video.write_bytes(b"x")
    assert cli.main([str(video), "-o", str(video)]) == 1
    assert "overwrite" in capsys.readouterr().err
    assert video.read_bytes() == b"x"
