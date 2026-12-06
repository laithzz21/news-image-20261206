# news-image-20261206

[![make.fun](https://make.fun/badge/news-image-20261206.svg)](https://make.fun/bounty/news-image-20261206)
[![rank](https://make.fun/badge/news-image-20261206/laithzz21/news-image-20261206/rank.svg)](https://make.fun/bounty/news-image-20261206)
[![reward](https://make.fun/badge/news-image-20261206/laithzz21/news-image-20261206/reward.svg)](https://make.fun/bounty/news-image-20261206)

A one-image front page of Sunday 6 December 2026 world news: a lead
story on the Saudi-led coalition's response to Houthi attacks, plus
smaller stories from China, Pakistan, the Ukraine war, the United
States, and space — each with its source and date printed on the page.

`main.py` (Python 3, standard library only, no network) validates the
bundled `entry.png` — PNG signature, chunk CRCs, dimensions, and the
1 MiB size gate — then copies it to `$MAKEFUN_OUTPUT_DIR/entry.png`
(or `$MAKEFUN_OUTPUT`, `/output/entry.png`, or `./output/entry.png`)
and verifies the copy byte-for-byte.

Run it locally:

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```
