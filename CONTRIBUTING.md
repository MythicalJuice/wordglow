# Contributing

Thanks for helping. Small pull requests are easiest to review.

```
git clone https://github.com/mythicaljuice/wordglow
cd wordglow
pip install -e ".[listen,dev]"
pytest
```

- `wordglow/core.py` has the caption logic: text rules, grouping and styles.
- `wordglow/cli.py` has the command line, speech recognition and ffmpeg.

Good first contributions:

- A new caption style
- Uppercase or line-break rules for your language
- A bug report with the command you ran and the message you got

Please add a test when you change how something behaves.
