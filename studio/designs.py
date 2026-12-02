"""Original, hand-pixelled example rigs. Each patch follows its parent joint."""

from .geometry import Character, Motion

NAMES = [
    "Bramble Warden",
    "Ember Knight",
    "Tide Oracle",
    "Dusk Strider",
    "Frost Alchemist",
]
PALETTES = [
    ("283830", "40563b", "68874b", "9fb66b", "d2d993", "93493b", "d5744b", "f0ac60"),
    ("382a36", "72383d", "a7453d", "d86d44", "ffd28c", "555061", "9295a3", "d7d5bf"),
    ("262e44", "235561", "337a85", "52a7a4", "a0d9bf", "885d49", "d6955d", "ffe0a1"),
    ("32273f", "483754", "64476d", "95687f", "cd9ca7", "666078", "a892b1", "ead9d5"),
    ("29364a", "3c526d", "546f95", "829dc0", "bfd6d9", "966a49", "d7ad64", "f9e3ad"),
]
HEADS = [
    """
...........aaa....
........aabcbba...
......aabcccdbba..
....aabccddecdba..
...abcccddccccbba.
..abcbcccccbbbcca.
.abcccbbbaaaaabbba
.abccbbaakkkkkaaba
.abcbakkkkllkllka.
..abaakkkkkkkkkka.
..abbbbaakkkkaaba.
...abcccbbbbbba...
....aabccddba.....
""",
    """
...aa.......aa....
..aega.....agea...
..aeega...ageea...
...aeegaaageega...
....agegggggga....
...abccdccdcbba...
..abccddeddcccca..
..abcccdedccbbba..
..agggggggggggga..
..agakllkkllkaga..
...abkkkkkkkka....
...abbbbbbbbba....
....abccccbba.....
""",
    """
..........aaa.....
.........adcca....
........adccba....
.......adcccbba...
......adccdccba...
.....adcccbcccca..
....adccbbbcccca..
..aagggghgggggga..
.abccddcceccdcbba.
abbbbaaaaaaaaabbba
....akllkkllkka...
....agkkkkkkaga...
....aggabbaggea...
""",
    """
...........aa.....
....aaa...agga....
...abccaaageea....
..abcdccaagea.....
..abcddccagga.....
.abdddccccbbbba...
abccccbbbbaabbba..
.abbbbaakkkkkkaa..
..abakkllkkllkka..
..abccccbbbcccca..
...abcdcccccbbba..
....abbbcccbbba...
.....aabccba......
""",
    """
......aaaaaa......
....abddddddba....
...abdeeddcccca...
..abdeccccdccbba..
..abccbbcccbbbba..
..agggggggggggga..
.aghheegagheehhga.
.aghheegaggeehhga.
..agggggggggggga..
..abakkklkkkaba...
...acbbbbbbbcca...
....accddcccca....
.....aabbbbaa.....
""",
]
TORSO = """
..aaaaaaaaa..
.abcdcddccba.
abccddccdcbba
abbcggcccbbba
.abbcgghgcba.
.abccbbggcba.
.abbbbccggba.
.agggghhggga.
.acccghhgcba.
abddccbccc bba
abccbbabbccba
.abbba..abba.
"""
CAPE = """
....aaaaaaaa....
...abcccccbba...
..abccddcccbba..
..abcdcccccbbba.
.abddcccbbccbba.
.abdcccbbcccbba.
.abcccbcccbccba.
abccbbccbbcccba.
abccbccbbccccbba
abbabccbaabbcbba
.aa.abbba..aabba
.....aaa.....aa.
"""


def patch(s, x=0, y=0):
    rows = [r.replace(" ", "") for r in s.strip().splitlines()]
    return {
        "type": "patch",
        "points": [[x, y]],
        "rows": [r.ljust(max(map(len, rows)), ".") for r in rows],
    }


def character(i):
    i = i % 5
    pal = dict(zip("abcde fgh".replace(" ", ""), ["#" + c for c in PALETTES[i]]))
    pal.update(
        k="#22252c",
        l="#ffe79d",
        m="#79624e",
        n="#aa8561",
        p="#4c4340",
        q="#b8c8be",
        r="#f0edcc",
    )
    bones = []

    def bone(id, parent, pos, z, s="", origin=(0, 0), views=None):
        bones.append(
            dict(
                id=id,
                parent=parent,
                position=pos,
                z=z,
                geometry=[patch(s, *origin)] if s.strip() else [],
                views=views or {},
            )
        )

    bone("root", None, (23, 29), 0)
    bone("cape", "root", (0, -7), 0, CAPE, (-8, 0))
    for sign, side in [(-1, "left"), (1, "right")]:
        bone(
            side + "_thigh",
            "root",
            (sign * 4, 4),
            1,
            "abbbba\nabccba\nabbcba\n.abbba",
            (-2, 0),
        )
        bone(
            side + "_shin",
            side + "_thigh",
            (0, 3),
            2,
            "abppba\nagggga\napnnpa\napmmpa",
            (-2, 0),
        )
        bone(
            side + "_boot",
            side + "_shin",
            (0, 3),
            3,
            "apmmpa.\napmnnpa\napppppaa\naaaaaaaa",
            (-2, 0),
        )
    bone("torso", "root", (0, -7), 4, TORSO, (-6, 0))
    bone("neck", "torso", (0, 0), 5, "afffffa\nafgggga\n.afgffa", (-3, -1))
    bone(
        "scarf",
        "neck",
        (-3, 0),
        9,
        "...agggggggha\n..afgghhhggga\n.agffggggffa.\nafggffaa.....\nagffaa.......\nafaa.........",
        (-5, 0),
    )
    for sign, side in [(-1, "left"), (1, "right")]:
        bone(
            side + "_arm",
            "torso",
            (sign * 6, 2),
            6,
            "..aaa.\n.abdca\nabccba\nabbcba\n.abbba",
            (-2, 0),
        )
        bone(
            side + "_forearm", side + "_arm", (0, 4), 7, "aggga\napnpa\napmpa", (-2, 0)
        )
        bone(side + "_hand", side + "_forearm", (0, 3), 8, "amma\nanna\n.aa.", (-2, 0))
    weapons = [
        ".......r\n......rq\n.....rqq\n....rqqa\n...rqqa.\n..rqqa..\nggqqa...\n.hgga...\n.magg...\nma..a...",
        "....ra..\n...rqqa.\n...rqqa.\n..arqqa.\n..arqqa.\n..arqqa.\n.hhhgga.\n...mmaa.",
        "...eea.\n..eddea\n..edcea\n...cba.\n..ghhga\n...npa.\n...npa.\n...npa.\n...npa.\n...npa.\n...npa.\n...npa.",
        ".....qqa\n....rqqa\n...rqqa.\n..rqqa..\n.ghga...\n.mma....",
        "..hhh..\n.ggehg.\n.geehg.\n..ggg..\n...na..\n...na..\n...na..\n...na..",
    ]
    bone("equipment", "right_hand", (0, 0), 9, weapons[i], (0, -8))
    if i == 0:
        bone(
            "trail_cloak",
            "torso",
            (-4, 1),
            1,
            "......abbbaa\n....aabcccba\n...abcdccccba\n..abccdcccbba\n.abccdcccbbba\n.abcdcccbcbba\nabccdccbcccba\nabbccbbcccbba\nabcbbaabcbaaa\nababba..aba..\na..aa...aa...",
            (-7, 0),
        )
    if i == 1:
        bone(
            "cuirass",
            "torso",
            (0, 0),
            7,
            "..aggggggga..\n.agqrrqqqqgga.\nagqrrqggqqqqga\nagqqqggggqqqga\n.agqqqhgqqqga.\n..agqqgqqqga..\n...agggggga...",
            (-7, 0),
        )
        bone(
            "shield",
            "left_forearm",
            (0, 1),
            11,
            "..agggga..\n.agqqqqga.\nagccggccga\nagccghccga\nagghhhhgga\nagccghccga\n.agcggcga.\n..agccga..\n...agga...\n....aa....",
            (-5, -3),
        )
    if i == 2:
        bone(
            "robes",
            "root",
            (0, -1),
            5,
            "...agggggga...\n..abcgddgcba..\n..abdgddgcba..\n.abcdgddgdcba.\n.abddgddgdcca.\nabccdgddgdccba\nabdddgddgddcba\nagggghgghgggga\nabcccbaabcccba\n.aaaaa..aaaaa.",
            (-7, 0),
        )
    if i == 3:
        bone(
            "mantle",
            "neck",
            (0, 1),
            9,
            ".abddddcccbaa..\nabccdcccbbbcca.\nabbccbbbbbcccca\n..abccbbbaaabba\n....abcca....aa\n......aba......",
            (-7, 0),
        )
    if i == 4:
        bone(
            "satchel",
            "left_hand",
            (0, 1),
            9,
            ".agggga.\nagmmmmga\nanhnnnna\nannghhna\namngggma\n.ammmma.\n..aaaa..",
            (-4, 0),
        )
    bone("head", "neck", (0, -1), 8)
    h = patch(HEADS[i], -9, -12)
    rows = h["rows"]
    back = ["".join("b" if c in "kl" else c for c in r) for r in rows]
    side = [
        "".join(c for j, c in enumerate(r) if j % 4 != 0).replace("llkll", "kkkll")
        for r in rows
    ]
    quarter = [r[:7] + r[8:] for r in rows]
    bones.append(
        dict(
            id="headwear",
            parent="head",
            position=(0, 0),
            z=8,
            geometry=[h],
            views={
                v: [patch("\n".join(rs), -len(rs[0]) // 2, -12)]
                for v, rs in [
                    ("Side", side),
                    ("Back", back),
                    ("Three-quarter", quarter),
                ]
            },
        )
    )
    # Turnaround geometry is attached to the same joints as the front outfit.
    for b in bones:
        if b["id"] in ("torso", "scarf", "cuirass", "shield", "mantle"):
            b["views"]["Back"] = [] if b["id"] != "torso" else [patch(CAPE, -8, 0)]
        if b["id"] == "cape":
            b["views"]["Back"] = [patch(CAPE, -8, 0)]
        if b["id"] in ("left_arm", "left_forearm", "left_hand", "shield"):
            b["views"]["Side"] = []
        if b["id"] == "torso":
            b["views"]["Side"] = [
                patch("\n".join(r[2:-2] for r in patch(TORSO)["rows"]), -4, 0)
            ]
    return Character(
        version=1, name=NAMES[i], canvas=(48, 48), palette=pal, bones=bones
    )


PRESETS = [
    "Idle",
    "Walk",
    "Run",
    "Jump",
    "Attack",
    "Cast spell",
    "Defend",
    "Hurt",
    "Death",
    "Dodge",
]


def motion(name):
    tracks = {}

    def track(b, field, vals):
        tracks[b] = [{"t": j / (len(vals) - 1), field: v} for j, v in enumerate(vals)]

    n = name.lower()
    track("root", "dy", [0, -1, 0])
    track("cape", "angle", [-3, 5, -3])
    track("right_arm", "angle", [0, -5, 0])
    if n in ("walk", "run"):
        a = 28 if n == "walk" else 48
        for b, s in [
            ("left_thigh", 1),
            ("right_thigh", -1),
            ("left_arm", -1),
            ("right_arm", 1),
        ]:
            track(b, "angle", [a * s, 0, -a * s, 0, a * s])
        track("root", "dy", [0, -2, 0, -2, 0])
    elif n in ("attack", "cast spell", "defend"):
        track(
            "right_arm",
            "angle",
            [0, -35, 105, 65, 0] if n == "attack" else [0, 45, 110, 110, 0],
        )
        track("torso", "angle", [0, -9, 12, 0])
    elif n == "jump":
        track("root", "dy", [0, 2, -7, -5, 0])
    elif n in ("hurt", "death", "dodge"):
        track(
            "root",
            "angle",
            [0, -18, 70 if n == "death" else -28, 75 if n == "death" else 0],
        )
    return Motion(name=name, tracks=tracks)
