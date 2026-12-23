# wordglow

Word-by-word captions for Reels, Shorts and TikTok. Free, on your own computer, with no watermark and no upload.

![Example of a wordglow caption](docs/example.png)

```
wordglow video.mp4
```

It listens to the video, times every word, and makes `video.captioned.mp4` with each word lighting up as it's said.

**Greek done right.** Most caption tools keep accents on Greek capitals (ΚΑΛΗΜΈΡΑ). wordglow writes ΚΑΛΗΜΕΡΑ, handles ρολόι → ΡΟΛΟΪ, and works with mixed Greek and English.

## Install

You need Python 3.9 or newer and [ffmpeg](https://ffmpeg.org/download.html).

```
pip install "wordglow[listen] @ git+https://github.com/mythicaljuice/wordglow"
```

Leave out `[listen]` if you'll only use your own subtitle files. The first run downloads a speech model. After that it works offline.

## Use

```
wordglow video.mp4 --language el              # Greek
wordglow video.mp4 --style reveal             # words appear as they're said
wordglow video.mp4 --color "#00E5FF"          # change the highlight
wordglow video.mp4 --srt subtitles.srt        # use your own subtitles
wordglow video.mp4 --model large-v3           # more accurate, slower
```

**Fix a wrong word:** the first run saves `video.words.json`. Correct the text there, then run:

```
wordglow video.mp4 --words video.words.json
```

| Option | What it does |
|---|---|
| `--style` | `glow` (default), `reveal`, `box` or `clean` |
| `--color` | Color of the spoken word |
| `--font` | Any font installed on your computer |
| `--size` | `1.2` is 20% bigger |
| `--position` | `bottom`, `middle` or `top` |
| `--max-words` | Words on screen at once (default 3) |
| `--keep-case` | Don't turn text into capitals |
| `--ass-only` | Save an `.ass` subtitle file instead of a video |

## Good to know

- Speech recognition makes mistakes, more so with strong accents, Cypriot Greek and loud music. Check the words before you post.
- An SRT has no timing for single words, so with `--srt` the word timing is estimated.

## Help out

Bug reports, new styles and fixes for other languages are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
