# The Durian Holds Court

[![make.fun bounty](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

[![rank badge](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/SeemVakFir/fridge-durian/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

[![reward badge](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/SeemVakFir/fridge-durian/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for the make.fun competition **One Image: The Fridge at 3 A.M.**
(`u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d`).

[View the bounty on make.fun](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

## The picture

One frame, no words: inside an open fridge at 3 a.m. (the wall clock
says so), a crowned durian sits proudly alone on a red velvet cushion
on the bottom shelf, waving like royalty, green stink wisps rising
from it. The middle shelf is completely empty. Every other food —
cheese, eggs, milk, tomato, jam, cake, carrot, lemon — has fled to
the top shelf, crammed together, holding their noses, sweating.

`main.py` (standard library only, no network) writes the picture to
`/output/entry.png`. The photorealistic image was generated during
the build session recorded in the uploaded transcripts and is embedded
in `main.py` as base64 JPEG (1024×1024, under the 1 MiB gate); the program
decodes and writes it byte-for-byte, deterministically, every run.

## Why a durian, of all things

Every fridge has one item the rest of the food would vote off the
shelf if it could. In a Southeast Asian kitchen that item is not a
mystery: it is the durian, famous enough for its smell that hotels
and trains ban it outright. That reputation does the storytelling
work here. Nobody needs a caption to understand why the top shelf
is crowded and the bottom shelf holds a single smug tenant.

The joke is built out of distance. The durian is not chasing
anyone; it is waving. The empty middle shelf is the buffer zone
the other foods negotiated for themselves, and the crown says the
durian considers the whole arrangement a coronation rather than
an exile. Pride on one side, panic on the other, and a shelf of
nothing in between: that triangle is the entire gag.

## Reading it in two seconds

The picture was checked at thumbnail size before it was kept,
because a one-image entry lives or dies at the size a judge first
sees it. Three shapes have to survive that shrink: the spiky
green oval low in the frame, the pale empty band across the
middle, and the huddle of small round faces pressed against the
top. If those three shapes read, the story reads, even before
anyone notices the sweat drops or the fingers pinching noses.

The wall clock is the one deliberate timestamp. It sits high and
plain, hands at three, so the hour registers without a word of
text anywhere in the scene. There is no readable lettering on any
package either; labels would have been visual noise competing
with the expressions, and expressions are where the comedy is.

## How the scene answers the brief

The brief asks for the inside of a fridge at 3 a.m. where the
food is living its secret night life, one frame, one joke, told
by the food itself rather than by an explaining label. Each part
of the composition carries one of those requirements:

- the open fridge, cold shelves, and clock place the hour;
- the crowned durian gives the night life a single clear lead;
- the fleeing crowd supplies the reaction that sells the smell;
- the empty shelf turns that reaction into a measurable distance;
- the green wisps make the invisible cause briefly visible.

Nothing in the frame is decoration for its own sake. Even the red
cushion earns its place: it is the only saturated warm shape low
in the picture, so the eye lands on the durian first and only
then travels up to discover why everyone else is so far away.

## How the program works

`main.py` is deliberately boring, and that is the point. It holds
the picture as one base64 string, decodes it with the standard
library, sanity-checks that the decoded bytes really are a JPEG
of the expected size, creates the output directory if it is
missing, and writes the bytes to `/output/entry.png`. There is
no network access, no randomness, no clock reading, and no
third-party dependency, so two runs produce the same file down
to the last byte.

Keeping the writer this small means the interesting decisions all
happened before submission, in the open, where the transcripts
can show them: generating candidates, rejecting the loose
framing, testing thumbnails, and embedding the keeper unchanged.

## Running it

Any Python 3 interpreter will do:

    python3 main.py

That writes `/output/entry.png` (creating `/output` first when
needed). The file is a 1024 by 1024 JPEG, about 178 kilobytes,
comfortably inside the one-mebibyte ceiling for the entry image.
If the embedded data were ever corrupted, the program stops with
a clear error instead of writing a broken picture.

## Process notes, honestly

The picture itself was generated with an image model during the
build session, then embedded exactly as generated; no part of it
was repainted or composited afterwards. Two candidates were made.
The first was discarded because the characters sat too small in
the frame and clutter crept into a corner; the second, kept
here, frames the shelves tightly enough that the joke survives
at 128 pixels wide. Small oddities remain if you stare: the
durian's face is a little too human, and the cake appears twice.
They were left alone because they do not touch the joke, and
honesty about the process matters more than pretending the
picture was painted pixel by pixel in code.

A fully procedural sibling of this entry also exists, drawn
shape by shape in code. This variant trades that hand-drawn
charm for photographic texture: real spikes, real velvet, real
cold light on glass shelves. The concept, the crown, and the
cowardice are identical in both.

## Repository layout

- `main.py` — the whole program: embedded picture plus writer.
- `README.md` — this file.
- `LICENSE` — MIT, as the competition requires an OSI licence.
