# The Durian Holds Court

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/SeemVakFir/fridge-durian/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/SeemVakFir/fridge-durian/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for the make.fun competition **One Image: The Fridge at 3 A.M.**
(`u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d`).

[View the bounty on make.fun](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

## The picture

`main.py` draws one flat-illustration frame procedurally, standard library
only: a crowned durian sits alone and proud on a cushion on the bottom
shelf, waving like royalty, while every other food in the fridge has fled
to the top shelf — squeezed together, holding their noses, sweating —
as green smell lines rise from the king. One frame, no words.

The image is painted into a 2x supersampled framebuffer with scanline span
fills, box-downscaled for anti-aliasing, and encoded as PNG by hand
(zlib + struct). Deterministic, no network, no assets, no randomness:
the same pixels every run, written to `/output/entry.png`.
