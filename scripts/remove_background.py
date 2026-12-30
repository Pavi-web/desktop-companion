"""Offline background removal pipeline for the MayaKannan reference image.

Crops the screenshot side borders and uses a tight, ink-line-aligned GrabCut
trimap around MayaKannan's silhouette (297x527 cropped coordinate space,
automatically scaled if image dimensions differ) so the bedroom backdrop and
floor disappear cleanly while preserving the hair, ponytail, ears, wings,
eyes, crescent mark, gold device, armor, legs, and boots.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RAW_IMAGE = ROOT / "assets" / "raw" / "mayakannan_reference.jpg"
OUT_IMAGE = ROOT / "assets" / "character" / "mayakannan.png"

REF_W = 297.0
REF_H = 527.0

# Tight outer silhouette (probable foreground corridor around the dark outline)
OUTER_SILHOUETTE_PX: list[tuple[int, int]] = [
    (0, 120), (35, 118), (60, 125), (85, 134), (112, 120), (145, 118),
    (178, 124), (202, 138), (212, 160), (222, 162), (222, 198),
    # Right wing feather tips
    (256, 178), (272, 172), (276, 186), (296, 188), (296, 206),
    (296, 240), (290, 266), (272, 278), (264, 294), (242, 306),
    (226, 326), (202, 330), (195, 344),
    # Right arm/hip/shorts
    (172, 342), (178, 360), (190, 386),
    # Right thigh & boot
    (184, 412), (200, 428), (204, 460), (217, 480), (212, 495),
    (180, 504), (142, 500), (126, 484), (126, 444), (124, 412),
    # Gap between legs
    (118, 392), (108, 392), (112, 418),
    # Left boot
    (124, 434), (122, 466), (86, 476), (44, 476), (22, 462),
    (28, 440), (54, 418), (60, 390), (74, 372),
    # Left shorts/torso/arm
    (70, 354), (80, 330), (66, 322), (44, 326), (24, 316),
    (20, 286), (28, 258), (18, 246), (0, 232),
    # Left wing tips & ponytail
    (0, 174), (26, 166), (4, 182), (0, 152),
]

# High-confidence interior foreground anchor (strictly inside MayaKannan)
INNER_CORE_PX: list[tuple[int, int]] = [
    (6, 128), (44, 128), (74, 146), (114, 130), (146, 126), (176, 132),
    (196, 146), (208, 176), (208, 206), (198, 232), (184, 246),
    (176, 260), (180, 290), (194, 306), (192, 324), (172, 328),
    (160, 344), (172, 366), (174, 392), (166, 408), (176, 424),
    (184, 464), (196, 480), (180, 492), (146, 490), (138, 476),
    (138, 434), (132, 402), (122, 382), (104, 382), (96, 406),
    (102, 434), (106, 460), (76, 466), (44, 466), (34, 456),
    (46, 440), (66, 420), (70, 394), (82, 368), (82, 346),
    (96, 326), (100, 304), (84, 298), (74, 292), (56, 308),
    (36, 308), (32, 286), (42, 262), (38, 240), (36, 214),
    (44, 192), (58, 176), (48, 162), (18, 158), (6, 166),
]

# Explicit cutout wedges where warm wall/floor peeks tightly inside the silhouette
EXPLICIT_BG_WEDGES_PX: list[list[tuple[int, int]]] = [
    # Gap between left hair ponytail tail and top of left wing
    [(4, 168), (22, 164), (24, 174), (6, 180)],
    # Tiny dark notch to the left of the teal ponytail band
    [(0, 118), (6, 118), (6, 128), (0, 128)],
    # Wall between left elbow/wrist and hip/shorts
    [(22, 314), (74, 318), (78, 346), (22, 354)],
    # Wall below right wing & beside waist/right hip
    [(176, 332), (210, 332), (214, 366), (180, 368)],
    # Wall/floor pocket between legs & calves
    [(108, 390), (118, 390), (125, 420), (125, 454), (106, 454), (106, 420)],
    # Floor left of left boot
    [(0, 346), (68, 346), (68, 386), (46, 418), (18, 444), (0, 444)],
    # Floor directly under left boot
    [(0, 468), (44, 478), (94, 478), (126, 466), (126, 527), (0, 527)],
    # Shelf/wall above right wing feathers (right of head)
    [(206, 118), (297, 118), (297, 174), (244, 178), (220, 196), (218, 160)],
    # Small red wall sliver above right wing outer tip
    [(264, 166), (297, 166), (297, 186), (272, 186)],
    # Floor under and right of right boot
    [(204, 410), (297, 410), (297, 527), (186, 527), (218, 488), (206, 456)],
]

# Explicit foreground anchors for bright wing tips & ear tips & gold object
EXTRA_FG_POLYS_PX: list[list[tuple[int, int]]] = [
    # Right wing feathered interior
    [(214, 210), (264, 184), (276, 200), (288, 224), (268, 248), (246, 272), (226, 294), (204, 292), (198, 260)],
    # Left wing upper feathers
    [(12, 188), (38, 186), (52, 208), (32, 214), (10, 204)],
    # Left wing mid-lower feathers
    [(6, 226), (28, 228), (36, 250), (14, 246)],
    # Gold handheld object
    [(36, 204), (54, 196), (62, 224), (44, 232)],
    # Left ear
    [(52, 178), (74, 190), (80, 216), (62, 212)],
    # Right ear tip
    [(210, 166), (218, 164), (216, 194), (208, 194)],
]


def _crop_side_borders(bgr: np.ndarray) -> np.ndarray:
    """Strip solid dark gray screenshot bars on left/right edges."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    left = 0
    while left < w // 6 and np.std(gray[:, left]) < 12 and np.mean(gray[:, left]) < 85:
        left += 1
    right = w
    while right > w - w // 6 and np.std(gray[:, right - 1]) < 12 and np.mean(gray[:, right - 1]) < 85:
        right -= 1
    top = 0
    while top < h // 12 and np.std(gray[top, left:right]) < 10 and np.mean(gray[top, left:right]) < 85:
        top += 1
    bottom = h
    while bottom > h - h // 12 and np.std(gray[bottom - 1, left:right]) < 10 and np.mean(gray[bottom - 1, left:right]) < 85:
        bottom -= 1
    return bgr[top:bottom, left:right]


def _scale_poly(pts: list[tuple[int, int]], w: int, h: int) -> np.ndarray:
    sx = w / REF_W
    sy = h / REF_H
    return np.array([[int(round(x * sx)), int(round(y * sy))] for x, y in pts], dtype=np.int32)


def _build_initial_mask(bgr: np.ndarray) -> np.ndarray:
    h, w = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    hh, ss, vv = cv2.split(hsv)
    b, _, r = cv2.split(bgr)

    mask = np.full((h, w), cv2.GC_BGD, dtype=np.uint8)
    # Tight probable-foreground silhouette around the character.
    cv2.fillPoly(mask, [_scale_poly(OUTER_SILHOUETTE_PX, w, h)], cv2.GC_PR_FGD)

    # Clear explicit background wedges.
    for poly in EXPLICIT_BG_WEDGES_PX:
        cv2.fillPoly(mask, [_scale_poly(poly, w, h)], cv2.GC_BGD)

    # Carve out bright pale-blue wing gaps / dark background just around wing tips.
    cv2.fillPoly(mask, [_scale_poly(INNER_CORE_PX, w, h)], cv2.GC_FGD)
    for poly in EXTRA_FG_POLYS_PX:
        cv2.fillPoly(mask, [_scale_poly(poly, w, h)], cv2.GC_FGD)

    # Preserve magenta hair and ponytail pixels inside the silhouette envelope.
    silhouette_zone = mask != cv2.GC_BGD
    hair = silhouette_zone & (hh >= 146) & (hh <= 178) & (ss >= 95) & (vv >= 95)
    hair &= np.arange(h)[:, None] <= int(h * 0.42)
    mask[hair] = cv2.GC_FGD

    # Preserve bright pale-blue wing feathers inside the silhouette envelope.
    wings = silhouette_zone & (vv >= 182) & (b.astype(np.int16) >= r.astype(np.int16) - 2) & (ss <= 76)
    wings &= (np.arange(h)[:, None] >= int(h * 0.30)) & (np.arange(h)[:, None] <= int(h * 0.62))
    mask[wings] = cv2.GC_FGD

    return mask


def _keep_main_component_and_fill_holes(alpha: np.ndarray) -> np.ndarray:
    binary = (alpha > 127).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num_labels <= 1:
        return alpha

    areas = stats[1:, cv2.CC_STAT_AREA]
    main_label = int(np.argmax(areas)) + 1
    kept = (labels == main_label).astype(np.uint8) * 255

    # Flood background from image border; fill any closed interior holes.
    h, w = kept.shape
    inv = 255 - kept
    flooded = inv.copy()
    ff_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    for x in range(w):
        if flooded[0, x] == 255:
            cv2.floodFill(flooded, ff_mask, (x, 0), 0)
        if flooded[h - 1, x] == 255:
            cv2.floodFill(flooded, ff_mask, (x, h - 1), 0)
    for y in range(h):
        if flooded[y, 0] == 255:
            cv2.floodFill(flooded, ff_mask, (0, y), 0)
        if flooded[y, w - 1] == 255:
            cv2.floodFill(flooded, ff_mask, (w - 1, y), 0)

    kept[flooded == 255] = 255
    return kept


def remove_background(src_path: Path = RAW_IMAGE, out_path: Path = OUT_IMAGE) -> Path:
    bgr = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise FileNotFoundError(f"Could not read source image: {src_path}")

    bgr = _crop_side_borders(bgr)
    mask = _build_initial_mask(bgr)

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, mask, None, bgd_model, fgd_model, 10, cv2.GC_INIT_WITH_MASK)

    fg_binary = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    # Remove tiny orange/tan wall wedges left strictly inside the outer corridor
    # (never touching the protected inner character core, eyes, skin, or gold device).
    h, w = fg_binary.shape
    b_ch, g_ch, r_ch = cv2.split(bgr)
    protected = np.zeros((h, w), dtype=np.uint8)
    cv2.fillPoly(protected, [_scale_poly(INNER_CORE_PX, w, h)], 255)
    for poly in EXTRA_FG_POLYS_PX:
        cv2.fillPoly(protected, [_scale_poly(poly, w, h)], 255)
    wall_tan = (
        (r_ch.astype(np.int16) - b_ch.astype(np.int16) > 34)
        & (g_ch.astype(np.int16) - b_ch.astype(np.int16) > 10)
        & (protected == 0)
    )
    # Also catch reddish-brown wall flecks behind the ponytail/right ear/wing gap.
    target_zones = np.zeros((h, w), dtype=bool)
    target_zones[: int(h * 0.44), int(w * 0.72) :] = True  # behind right wing upper feathers
    target_zones[int(h * 0.62) :, :] = True  # orange/brown floor around waist and boots
    target_zones[int(h * 0.30) : int(h * 0.45), : int(w * 0.14)] = True  # behind left hair/wing edge
    fg_binary[wall_tan & target_zones] = 0

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_binary = cv2.morphologyEx(fg_binary, cv2.MORPH_OPEN, kernel, iterations=1)
    fg_binary = cv2.morphologyEx(fg_binary, cv2.MORPH_CLOSE, kernel, iterations=1)
    fg_binary = _keep_main_component_and_fill_holes(fg_binary)

    # Anti-aliased soft alpha edge (~1 px feather).
    soft_alpha = cv2.GaussianBlur(fg_binary, (3, 3), 0.65)

    # Subtle edge color decontamination so no red halo appears on light pastel themes.
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    edge_band = (soft_alpha > 0) & (soft_alpha < 235)
    if np.any(edge_band):
        dilated = cv2.dilate(rgb, kernel, iterations=1)
        mix = np.clip((235.0 - soft_alpha[edge_band]) / 235.0 * 0.35, 0.0, 0.35)[:, None]
        rgb[edge_band] = rgb[edge_band] * (1.0 - mix) + dilated[edge_band] * mix

    rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), soft_alpha])
    img = Image.fromarray(rgba, mode="RGBA")

    bbox = img.getbbox()
    if bbox is not None:
        pad = 6
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(img.width, bbox[2] + pad)
        y1 = min(img.height, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    print(f"Saved cutout sprite: {out_path} ({img.size[0]}x{img.size[1]} RGBA)")
    return out_path


if __name__ == "__main__":
    remove_background()
