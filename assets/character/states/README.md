# Replaceable Character State Assets

MayaKannan loads optional per-state artwork from this folder **before** falling back to the base sprite (`../mayakannan.png`) with lightweight PySide6 motion effects.

Supported filenames (use lowercase state names):
- Single image: `<state>.png` (e.g., `waving.png`, `happy.png`, `sleeping.png`)
- Animated image: `<state>.gif` or `<state>.webp`
- Frame sequence folder: `<state>/frame_01.png`, `<state>/frame_02.png`, ...

Valid state names:
`idle`, `blinking`, `waving`, `talking`, `walking`, `thinking`, `happy`, `excited`, `playfully_angry`, `concerned`, `disappointed`, `celebrating`, `waiting`, `sleeping`

Right now, only the primary reference sprite exists (`../mayakannan.png`), so all states use honest, non-distorting fallback motion until dedicated artwork is added here.
