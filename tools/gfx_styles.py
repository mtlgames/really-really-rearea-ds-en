"""gfx_styles.py: one named style per class of drawn label, used by gfx/*.tsv through tools/gfx.py (keys explained there)."""

STYLES = {
    # green plate buttons: pause menu (pt 166), minigame menu (178), extras menu (314)
    "button": {"font": "extra", "size": 11, "fill": "FFFFFF", "line": "396A41", "w1": 1.0, "erase": "row18"},
    # white words on the title screen's start list (156)
    "start": {"font": "extra", "size": 12, "fill": "FFFFFF", "line": "393939", "w1": 1.0},
    # name tags on the tilted arrows of the slot game's demo movie (cuts 762-917): orange on white, following the arrow
    "demo_name": {"font": "extra", "size": 8, "fill": "F07038", "erase": "ink=F07038+F09868+F6C59C", "tol": 40, "box": "62x24"},
    # captions on a dark box (bk[435..438]) and red call-outs (bk[439])
    "caption": {"font": "extra", "size": 14, "fill": "FFFFFF", "erase": "5A524A"},
    "callout": {"font": "extra", "size": 11, "fill": "CD0000", "line": "FFFFFF", "w1": 1.0},
    # pink place labels of the town and school maps (pt 307, 309, 310), text on its own OBJs
    "place": {"font": "bold", "size": 10, "fill": "BD5A5A"},
    # bouncing headlines
    "title_wave": {"font": "extra", "size": 14, "fill": "08AC62", "line": "FFFFFF", "w1": 1.4, "wave": 1, "dy": -1},
    "read_wave": {"font": "extra", "size": 13, "fill": "FFFFFF", "line": "FF835A", "w1": 1.4, "wave": 1, "dy": -1},
}
