#!/usr/bin/env python3
"""Generate native AXML launcher and notification icons from the canonical web icon."""
from pathlib import Path
import math
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

ROOT = Path(".")
# маленький белый значок уведомлений строится из прежнего значка (белый круг с вырезанной X), а не из новогоднего рисунка
SOURCE = ROOT / "mobile/notification-source.png"
if not SOURCE.is_file():
    raise SystemExit(f"Missing canonical icon: {SOURCE}")

icon = Image.open(SOURCE).convert("RGBA")
if icon.size != (512, 512):
    raise SystemExit(f"Expected 512x512 icon, got {icon.size}")

# Новые значки AXML: квадратный (запуск, адаптивный значок) и круглый (устройства и темы с круглыми значками, заставка).
SQUARE_SOURCE = ROOT / "www/icons/icon-512.png"
ROUND_SOURCE = ROOT / "www/icons/icon-round-512.png"
ny = Image.open(SQUARE_SOURCE).convert("RGBA")
rnd = Image.open(ROUND_SOURCE).convert("RGBA")
for name, picture in (("square", ny), ("round", rnd)):
    if picture.size != (512, 512):
        raise SystemExit(f"Expected 512x512 {name} icon, got {picture.size}")

BLUE = "#328CE8"
ANDROID = ROOT / "android/app/src/main"

def save_png(image, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)

# Android launcher icons: legacy density assets.
density_sizes = {
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}
if ANDROID.is_dir():
    for density, size in density_sizes.items():
        save_png(ny.resize((size, size), Image.Resampling.LANCZOS),
                 ANDROID / f"res/mipmap-{density}/ic_launcher.png")
        save_png(rnd.resize((size, size), Image.Resampling.LANCZOS),
                 ANDROID / f"res/mipmap-{density}/ic_launcher_round.png")

    # Adaptive foreground (квадратный значок): рисунок чуть меньше видимой зоны, углы скруглённого значка заливаем цветом строки,
    # чтобы на любой маске лаунчера не было видно рамки.
    foreground = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    solid = ny.copy()
    spx, npx = solid.load(), ny.load()
    for y in range(512):
        xs = [x for x in range(512) if npx[x, y][3] >= 250]
        if not xs:
            continue
        left, right = xs[0], xs[-1]
        lc = npx[min(left + 16, 255), y][:3]
        rc = npx[max(right - 16, 256), y][:3]
        for x in range(512):
            if x < left + 16:
                spx[x, y] = lc + (255,)
            elif x > right - 16:
                spx[x, y] = rc + (255,)
            elif npx[x, y][3] < 255:
                spx[x, y] = npx[x, y][:3] + (255,)
    # 264 px из 432: так и круглая, и скруглённая маска лаунчера не режут шапку, буквы и гирлянду
    inner = solid.resize((264, 264), Image.Resampling.LANCZOS)
    foreground.paste(inner, (84, 84), inner)
    for density, size in {"mdpi":108,"hdpi":162,"xhdpi":216,"xxhdpi":324,"xxxhdpi":432}.items():
        save_png(foreground.resize((size, size), Image.Resampling.LANCZOS),
                 ANDROID / f"res/mipmap-{density}/ic_launcher_foreground.png")
    # Adaptive foreground (круглый значок): круг чуть больше видимой окружности маски
    round_fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    round_inner = rnd.resize((300, 300), Image.Resampling.LANCZOS)
    round_fg.paste(round_inner, (66, 66), round_inner)
    for density, size in {"mdpi":108,"hdpi":162,"xhdpi":216,"xxhdpi":324,"xxxhdpi":432}.items():
        save_png(round_fg.resize((size, size), Image.Resampling.LANCZOS),
                 ANDROID / f"res/mipmap-{density}/ic_launcher_round_foreground.png")
    # Фон адаптивного значка: тот же вертикальный градиент, что у значка, чтобы края не были видны.
    gradient = Image.new("RGBA", (432, 432))
    gdraw = ImageDraw.Draw(gradient)
    for y in range(432):
        t = y / 431
        gdraw.line([(0, y), (432, y)], fill=(int(70 + (36 - 70) * t), int(166 + (112 - 166) * t), int(247 + (214 - 247) * t), 255))
    for density, size in {"mdpi":108,"hdpi":162,"xhdpi":216,"xxhdpi":324,"xxxhdpi":432}.items():
        save_png(gradient.resize((size, size), Image.Resampling.LANCZOS),
                 ANDROID / f"res/mipmap-{density}/ic_launcher_bg_ny.png")

    values = ANDROID / "res/values"
    values.mkdir(parents=True, exist_ok=True)
    # Capacitor's generated Android project already defines this color in
    # ic_launcher_background.xml. Update that resource in place instead of
    # creating a second resource with the same name.
    color_file = None
    color = None
    for candidate in sorted(values.glob("*.xml")):
        candidate_tree = ET.parse(candidate)
        candidate_root = candidate_tree.getroot()
        candidate_color = candidate_root.find("./color[@name='ic_launcher_background']")
        if candidate_color is not None:
            color_file, color, tree, root = candidate, candidate_color, candidate_tree, candidate_root
            break
    if color is None:
        color_file = values / "colors.xml"
        tree = ET.ElementTree(ET.Element("resources"))
        root = tree.getroot()
        color = ET.SubElement(root, "color", {"name":"ic_launcher_background"})
    color.text = BLUE
    tree.write(color_file, encoding="utf-8", xml_declaration=True)

    strings = values / "strings.xml"
    if strings.exists():
        tree = ET.parse(strings)
        root = tree.getroot()
    else:
        root = ET.Element("resources")
        tree = ET.ElementTree(root)
    app_name = root.find("./string[@name='app_name']")
    if app_name is None:
        app_name = ET.SubElement(root, "string", {"name":"app_name"})
    app_name.text = "AXML"
    tree.write(strings, encoding="utf-8", xml_declaration=True)

    adaptive_dir = ANDROID / "res/mipmap-anydpi-v26"
    adaptive_dir.mkdir(parents=True, exist_ok=True)
    (adaptive_dir / "ic_launcher.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@mipmap/ic_launcher_bg_ny" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        '    <monochrome android:drawable="@drawable/ic_stat_axml" />\n'
        '</adaptive-icon>\n', encoding="utf-8")
    # круглый вариант: система берёт его на устройствах и в темах, где значки приложений круглые
    (adaptive_dir / "ic_launcher_round.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@mipmap/ic_launcher_bg_ny" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_round_foreground" />\n'
        '    <monochrome android:drawable="@drawable/ic_stat_axml" />\n'
        '</adaptive-icon>\n', encoding="utf-8")

    # Android requires a monochrome small notification icon. Reproduce the
    # complete app mark as a white circular badge with the X cut out, rather
    # than showing only a standalone X glyph.
    alpha = Image.new("L", (512, 512), 0)
    alpha_px = alpha.load()
    source_px = icon.load()
    for y in range(512):
        for x in range(512):
            r, g, b, a = source_px[x, y]
            if a > 0 and r > 235 and g > 235 and b > 235:
                alpha_px[x, y] = 255
    bbox = alpha.getbbox()
    if not bbox:
        raise SystemExit("Could not extract the white circular badge from the canonical icon")
    badge = alpha.crop(bbox)
    badge.thumbnail((72, 72), Image.Resampling.LANCZOS)
    stat = Image.new("RGBA", (96, 96), (255, 255, 255, 0))
    stat_alpha = Image.new("L", (96, 96), 0)
    stat_alpha.paste(badge, ((96 - badge.width)//2, (96 - badge.height)//2))
    stat.putalpha(stat_alpha)
    save_png(stat, ANDROID / "res/drawable-nodpi/ic_stat_axml.png")

    # Firebase uses this resource for notification payloads while the app is closed.
    manifest = ANDROID / "AndroidManifest.xml"
    tree = ET.parse(manifest)
    root = tree.getroot()
    ns = "{http://schemas.android.com/apk/res/android}"
    application = root.find("application")
    if application is None:
        raise SystemExit("AndroidManifest.xml has no application element")
    application.set(ns + "icon", "@mipmap/ic_launcher")
    application.set(ns + "roundIcon", "@mipmap/ic_launcher_round")
    meta = application.find(f"meta-data[@{ns}name='com.google.firebase.messaging.default_notification_icon']")
    if meta is None:
        meta = ET.SubElement(application, "meta-data")
    meta.set(ns + "name", "com.google.firebase.messaging.default_notification_icon")
    meta.set(ns + "resource", "@drawable/ic_stat_axml")
    ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
    tree.write(manifest, encoding="utf-8", xml_declaration=True)

# Заставка при запуске: тёмный фон AXML и круглый логотип (как окно загрузки на компьютере), а не белый экран.
if ANDROID.is_dir():
    DARK = "#17212b"
    logo = rnd.copy()
    save_png(logo, ANDROID / "res/drawable-nodpi/splash_logo.png")
    (ANDROID / "res/drawable").mkdir(parents=True, exist_ok=True)
    (ANDROID / "res/drawable/axml_splash.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
        f'    <item><color android:color="{DARK}" /></item>\n'
        '    <item android:gravity="center" android:width="112dp" android:height="112dp">\n'
        '        <bitmap android:src="@drawable/splash_logo" android:gravity="fill" />\n'
        '    </item>\n'
        '</layer-list>\n', encoding="utf-8")
    styles = ANDROID / "res/values/styles.xml"
    if styles.is_file():
        text = styles.read_text(encoding="utf-8")
        if "axml_splash" not in text:
            text = text.replace("@drawable/splash", "@drawable/axml_splash")
            text = text.replace(
                '<item name="android:background">@drawable/axml_splash</item>',
                '<item name="android:background">@drawable/axml_splash</item>\n'
                f'        <item name="windowSplashScreenBackground">{DARK}</item>\n'
                '        <item name="windowSplashScreenAnimatedIcon">@drawable/splash_logo</item>')
            if "windowSplashScreenBackground" not in text:
                raise SystemExit("Could not patch the launch theme in styles.xml")
            styles.write_text(text, encoding="utf-8")

print("AXML native launcher icons, notification glyph and app display names generated.")
