# Where these photographs came from

Six photographs for `tests/robot/llm_vision.robot`, which asks a local vision
model to propose what is on a plate. Five show a meal; the sixth shows a
keyboard, so that a model which "finds" food everywhere is caught. None shows a
person, and none was taken by anyone connected with this project: they are
other people's photographs, released into the public domain, and each is
listed here with its source so the licence can be checked rather than trusted.

All six were retrieved from Wikimedia Commons on 2026-12-23. Each was fetched
as the 1280-pixel thumbnail Commons serves (the oatmeal photograph is smaller
than that, so its original file was served), then reduced with ImageMagick to
at most 640 pixels on the longer side, at JPEG quality 80, with every metadata
block removed:

```
magick <downloaded>.jpg -strip -resize 640x640> -quality 80 <name>.jpg
```

"Downloaded" is the SHA-256 of the file as fetched; "committed" is the SHA-256
of the file in this folder. What each photograph shows is written from looking
at it, beside the description its author gave, because the suite's check that
a proposed name fits the plate depends on it.

| File | Shows | Author | Licence | Source page |
|---|---|---|---|---|
| `chicken-caesar-salad.jpg` | A chicken Caesar salad: lettuce, chicken, bacon and cheese | Daderot | CC0 1.0 | <https://commons.wikimedia.org/wiki/File:Chicken_Caesar_salad_-_Auckland,_New_Zealand.jpg> |
| `scrambled-eggs.jpg` | Scrambled eggs beside cooked greens, a fork on the plate; the author's description says ham, cheese and basil | JacquesDemien | CC0 1.0 | <https://commons.wikimedia.org/wiki/File:Eggs_with_ham,_cheese,_and_basil.jpg> |
| `fruit-plate.jpg` | A pear, figs, persimmons, a bitter melon, plums and tangerines, pistachios around the plate | George Chernilevsky | Public domain, released by the author (`PD-self`) | <https://commons.wikimedia.org/wiki/File:Fruit_on_a_plate_2019_G1.jpg> |
| `oatmeal.jpg` | A bowl of oatmeal under milk, the oats themselves hard to see, flaked almonds, strawberries and pieces of yellow fruit on top; a cup and a biscuit behind it. The author's title says fruit and honey French oatmeal | Bajinra | CC0 1.0 | <https://commons.wikimedia.org/wiki/File:Fruit_and_Honey_French_Oatmeal_2.jpg> |
| `pork-cutlet.jpg` | A breaded pork cutlet (kotlet schabowy) alone on a plate | Midhir | Public domain, released by the author (`PD-self`) | <https://commons.wikimedia.org/wiki/File:Schabowy.JPG> |
| `keyboard.jpg` | A computer keyboard on a desk mat, the foot of a monitor behind it; no food | Infoseek25 | CC0 1.0 | <https://commons.wikimedia.org/wiki/File:DatenKlavier.jpg> |

CC0 1.0: <https://creativecommons.org/publicdomain/zero/1.0/>. `PD-self` is the
Commons template by which an author releases their own work into the public
domain; it was read on each file's page, not inferred from the summary line.

| File | Pixels | SHA-256 downloaded | SHA-256 committed |
|---|---|---|---|
| `chicken-caesar-salad.jpg` | 640 x 640 | `b475f9e9f7a32ba271a8fb009f6d31433e729aa6734bfc4dc3ce5764e6f1d169` | `264d2318470fb636026c460b4a640b570a177086ed63a31538595023f655625c` |
| `scrambled-eggs.jpg` | 480 x 640 | `7a86cdd2ccdeed048110a0bf01e6807385559f2e9bb702d7ba0ca46ecccfbd24` | `9d9167baa41ef80d271cba458bf5bcdb776df6d96e5289d3882a206c29f79f61` |
| `fruit-plate.jpg` | 640 x 507 | `f92dade021e25105fc3404d6cba98386ee30ef22861c7e7f4437b17f187e161b` | `1d056410fc68f5a9ae37c1700ba608179f5515c236fd71e98bd1b5108ac8ae17` |
| `oatmeal.jpg` | 357 x 640 | `c33494fa0515d125f16cc133730a723c693e44eb5d46071767af8c27c491d8c6` | `c2a8f43479d3417b6c9c1ed78d62d743156c8d33a07037f1aa0c85e6aea83577` |
| `pork-cutlet.jpg` | 640 x 560 | `9942ab9011028a6f1ba639487c58f08b8cfea394b530b5a27103913c1265f4d0` | `1fa53e7d1a3c14c7b72abb1e50ac84245038e42ff2d66de54ac46c20f527aae2` |
| `keyboard.jpg` | 640 x 480 | `f3149d95be09d4badaadde160d75f4a82c35e8accde42aaaec7449ce57c19b22` | `3c863e3f2d912055bbd26b57bf15f2d5e4aa160e1b1dc53b5036b71286db3bc9` |

No test fetches anything; the suite reads these files from disk.
