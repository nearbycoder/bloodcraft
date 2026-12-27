# Skins as text

A `.skin` file is one character: colors, painting orders, proportions and extra boxes. One order to a line, painted in order, later ones over earlier ones. Save it and the character changes. `#` starts a remark.

## The body

Sizes in pixels, width x height. A whole body is 58 pixels tall. Left and right are the **character's own**; on `front` pictures their right is on the left, as when you face someone.

| Part | front, back | left, right | top, bottom |
| --- | --- | --- | --- |
| `head` | 12x12 | 12x12 | 12x12 |
| `neck` | 5x2 | 5x2 | 5x5 |
| `chest` | 16x12 | 8x12 | 16x8 |
| `hips` | 14x6 | 8x6 | 14x8 |
| `arm_l` `arm_r` | 5x10 | 5x10 | 5x5 |
| `forearm_l` `forearm_r` | 5x9 | 5x9 | 5x5 |
| `hand_l` `hand_r` | 4x4 | 5x4 | 4x5 |
| `thigh_l` `thigh_r` | 6x12 | 6x12 | 6x6 |
| `shin_l` `shin_r` | 6x11 | 6x11 | 6x6 |
| `foot_l` `foot_r` | 6x3 | 9x3 | 6x9 |

Groups: `all`, `torso` (chest, hips), `arms`, `sleeves` (arms without hands), `legs`, `limbs`, and pairs such as `arm`, `forearm`, `hands`, `thighs`, `shins`, `feet`. A pair is painted as a reflection of itself.

A place is a part or group, then sides if not all: `chest.front`, `arm.outer`, `head.left,right,back`. Sides are `front back left right top bottom`, `walls` (the four upright ones), and `outer` `inner` for limbs. Join places with commas, no spaces.

`over` before a place paints the second layer, half a pixel further out: hair, sleeves, armor, skirts. It starts empty.

Rows and columns count from 0 at the top left of each face. `rows=2-5` `rows=3` `rows=top2` `rows=bottom2` `cols=0-3` `cols=left2` `cols=right2` keep any order below to part of a face.

## Orders

    skin NAME                             lowercase, no spaces
    about WORDS                           one line saying who this is
    picture NAME.png                      starts from a 128x128 picture beside the file; keep it if it is there
    build height=100 shoulders=100 hips=100 limbs=100 head=100
                                          percent: 86-108, 80-130, 75-130, 70-145, 80-125
    color NAME RRGGBB [glow=0.8]          name colors first; one letter if used in grids
    fill PLACE COLOR [grain=0.05]         grain is a slight unevenness
    gradient PLACE COLOR COLOR [across]   top to bottom, or left to right
    stripes PLACE COLOR every=4 wide=1 [across] [slant] [at=N]
                                          rings; across makes upright ones, slant diagonal ones
    noise PLACE COLOR amount=0.3 [size=2] patchy speckles: moss, rust, scales, dirt
    spots PLACE COLOR count=4 size=2      this many on each face
    shade PLACE amount=0.25               darker toward the bottom and edges; do this late
    trim PLACE COLOR edge=bottom wide=1   edge: top, bottom, left, right, ends, all
    stitch PLACE COLOR row=3              a dashed line, or col=3
    patch PLACE COLOR at=X,Y size=4x3 [border=COLOR]
    dot PLACE COLOR at=X,Y
    clear over PLACE                      empties part of the second layer
    mirror PLACE                          arm_r onto arm_l and so on; for head, chest and hips the
                                          left half of each picture onto its right half
    grid PLACE [at=X,Y]                   then rows of color letters, `.` for untouched, then
    end

    art NAME                              rows as in a grid, then `end`: a picture for a box to wear
    box NAME on=PART at=X,Y,Z size=W,H,D color=COLOR
        [grow=up] [turn=X,Y,Z] [taper=0.6] [sway=0.3] [glow=0.8] [mirror=yes] [from=BOX] [art=NAME]

A `COLOR` is a name you made or six hex digits.

## Boxes

At most 24: horns, hats, ears, tails, packs, capes, pauldrons. They make the silhouette, so most good skins have 3 to 12.

- `at` is where the box is fixed, from the **middle** of the part: x to the character's right, y up, z forward. The top of the head is `0,6,0`, its face `0,0,6`; the chest's back is `0,0,-4`.
- `grow` is the way it goes from there: `up down left right front back middle`. A horn grows up, a cape down, a tail back.
- `turn` is degrees about the fixed end. x tips an upright box forward (+) or back (-). z tips it to the character's left (+) or right (-), so a horn at x=4 leans outward with `turn=0,0,-25`. y turns it to face the character's right (+). A box that grows down turns about its top, so its lower end goes the other way: x=+12 swings a cape or coat tail back, away from the legs, and z=+25 swings the lower end out to the right.
- `from=BOX` instead of `on=` grows it from the far end of an earlier box, `at` and `turn` measured there. Use it for bent horns, tails and hanging things.
- `art=NAME` puts a picture on the broad sides, good for wings and banners; `.` leaves a hole.
- `mirror=yes` adds its twin on the other side. It counts twice.
- `taper` narrows the free end: 1 is a point. `sway` makes it swing: capes 0.3, tails 0.5.
- Everything stays within 44 pixels of the middle and below 100 pixels.

## Making it good

Decide the silhouette first, then three or four colors with one bright accent. Give the face readable eyes: two pixels each, a light one beside a dark or colored one, about rows 5 to 7. Paint clothes on the second layer. Break up large flat areas with a trim, a stitch or some noise, then `shade`. Glow sparingly: on arms and hands, which the player always sees, only small accents such as nails or cracks stay bright, so give hands two shades of their own. Keep noise off faces. It should be an original character.

## A complete example

    skin saltwidow
    about keeps the lamps on the salt flats, and has outlived four husbands
    build height=104 shoulders=88 limbs=80 hips=94

    color s c7a08c
    color d 2a2530
    color c 3d5a66
    color w e8e0d0
    color v b8ac9c
    color g ffc860 glow=0.9
    color k 17141c
    color r a83c48

    fill head,neck,hands s
    fill torso,sleeves c
    fill legs d
    fill feet k

    # face
    grid head.front at=1,5
    .kk....kk.
    .wr....rw.
    ..........
    ....vv....
    ...rrrr...
    end
    # hair drawn back in streaks
    fill head.top,back w
    stripes head.back v every=3 across
    fill over head.top,left,right,back w rows=0-5
    stripes over head.left,right v every=3 rows=0-5
    fill over head.front w rows=top3
    stripes over head.front v every=3 across rows=top3
    clear over head.front rows=2 cols=3-8

    # shawl over a striped dress, long skirt
    stripes sleeves w every=5
    stitch chest.front w col=7
    fill over chest.walls d rows=top6
    fill over arm d rows=top5
    trim over chest.walls r edge=bottom rows=top6
    trim over arm r edge=bottom rows=top5
    fill over hips,thighs d
    fill over shins d rows=0-7
    stripes over thighs,shins c every=3 across rows=0-6
    trim over shins r edge=bottom rows=0-7
    shade all amount=0.25

    box bun on=head at=0,2,-6 size=6,6,4 grow=back color=w taper=0.3
    box pin on=head at=-5,0,-8 size=1,12,1 turn=0,0,-52 color=r
    box hem on=hips at=0,-13,0 size=19,16,14 grow=up color=d taper=0.24
    # a crook over the shoulder, with a lamp to see by
    box crook on=chest at=9,-14,-5 size=1,44,1 turn=2,0,-3 color=k
    box hook from=crook size=1,1,12 grow=front color=k
    box lamp from=hook at=0,0,-1 size=4,5,4 grow=down color=g sway=0.3
    box lid from=hook at=0,0,-1 size=5,1,5 grow=down color=k sway=0.3

`bcraft skin check FILE.skin` lists mistakes with their lines. `bcraft skin picture FILE.skin OUT.png` draws the front, back, side and face.
