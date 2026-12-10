# Profile graphics

`build.py` draws every SVG in `assets/` in the victor-studios design language
(ink `#0b0c10`, orange `#ff6a00`, cream `#f7f0dc`, indigo `#2a1b72`) with
Geist, Geist Mono, Oxanium and IBM Plex Sans Arabic embedded, so GitHub
renders them exactly — including the Arabic quote.

```bash
pip install fonttools pillow
python3 tools/build.py
```

Edit the `PROJECTS`, `SERVICES`, `STACK1`, `STACK2`, `STACK3`, `SECTIONS`,
`PILLS`, `LEARNING_TRACKS`, `DEEP_DIVES`, `BEYOND`, `ROADMAP` and
`HIGHLIGHTS2` lists to change the cards. Source images are read from
`tools/source/` (`photo.png` is the original portrait cutout;
`hero-portrait.webp` and `avatar.webp` are generated from it — regenerate
them with `scripts/prep_photo.py` logic or just replace the webp files).

Icons live in `tools/icons/`: fill-based `simple-icons` (e.g. `python.svg`)
and stroke-based lucide icons (prefixed `luc-`). Add any icon from
https://simpleicons.org or https://lucide.dev — the build picks them up
automatically.
