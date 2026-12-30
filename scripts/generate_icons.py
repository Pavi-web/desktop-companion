"""Generate MayaKannan tray PNG and multi-size Windows ICO from the sprite."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SPRITE_PATH = ROOT / "assets" / "character" / "mayakannan.png"
ICONS_DIR = ROOT / "assets" / "icons"


def generate_icons(sprite_path: Path = SPRITE_PATH, icons_dir: Path = ICONS_DIR) -> None:
    icons_dir.mkdir(parents=True, exist_ok=True)
    sprite = Image.open(sprite_path).convert("RGBA")

    # Focus crop around MayaKannan's upper body/face for a crisp small tray icon.
    w, h = sprite.size
    crop_h = min(h, int(w * 1.05))
    top = max(0, int(h * 0.04))
    head = sprite.crop((0, top, w, min(h, top + crop_h)))

    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # Soft pastel circular backdrop so the tray icon stays legible on dark & light taskbars.
    draw.ellipse((8, 8, 248, 248), fill=(239, 232, 250, 255), outline=(201, 184, 232, 255), width=8)

    head.thumbnail((216, 216), Image.Resampling.LANCZOS)
    px = (256 - head.width) // 2
    py = (256 - head.height) // 2 + 4

    # Mask character cleanly inside the pastel badge circle.
    mask = Image.new("L", (256, 256), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse((14, 14, 242, 242), fill=255)

    layer = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    layer.paste(head, (px, py), head)
    canvas.paste(layer, (0, 0), mask)

    tray_png = icons_dir / "mayakannan_tray.png"
    canvas.save(tray_png, format="PNG")

    app_ico = icons_dir / "mayakannan.ico"
    canvas.save(
        app_ico,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Saved {tray_png} and {app_ico}")


if __name__ == "__main__":
    generate_icons()
