"""Render a PNG proof sheet of a built font.

    .venv/bin/python proof.py fonts/Sonoita-Regular.ttf proofs/regular.png
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LINES = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (130, "0123456789 ÄÖÜ äöüß"),
    (110, "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"),
    (130, "Kottbusser Tor"),
    (130, "Schönhauser Allee"),
    (100, "Hamburgefonstiv · Möckernbrücke"),
    (60, "Zurückbleiben bitte! Nächster Halt: Warschauer Straße"),
]


TUCSON = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (130, "0123456789 ÁÉÍÓÚÑ áéíóúñ"),
    (110, "¡Hola! ¿Qué tal? «Sí» 1º 2ª & @ $ %"),
    (130, "Barrio Viejo"),
    (130, "Panadería La Estrella"),
    (100, "Mission San Xavier del Bac · 1797"),
    (60, "Presidio San Agustín del Tucsón, 1775. Raspados, tortillas de harina y café."),
]


LA = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (130, "0123456789 $2.50 ¡Órale!"),
    (130, "Tacos al Pastor"),
    (130, "Canter's Deli · Fairfax"),
    (110, "Silver Lake · Sunset Junction"),
    (100, "Colorado Blvd, Pasadena"),
    (60, "Open 24 hours. Mulitas, horchata, carne asada. Arroyo Seco Parkway, 1940."),
]


PDX = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (130, "0123456789 & ? ! @ $"),
    (130, "Powell's City of Books"),
    (130, "Reed College, 1908"),
    (110, "Burnside Bridge · Old Town"),
    (100, "Hawthorne, Division & Alberta"),
    (60, "Rain all week. Coffee, a used paperback, and the No. 15 bus up Belmont."),
]





FR = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (120, "0123456789 é è ê à ç œ æ î ô ù û ÿ"),
    (120, "É È Ê À Ç Œ Æ Î Ô « » ‹ › …"),
    (130, "Rue des Batignolles"),
    (130, "Shakespeare and Company"),
    (100, "Duroc · Belleville · la Bûcherie"),
    (60, "« Un atelier d’écriture, une librairie, et puis toi. »"),
]


LDN = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (120, "0123456789 \u00a3 \u20ac $ % @ # & \u00d7 \u00f7 \u00b1 \u00a9 \u00ae \u2122"),
    (130, "Highbury Fields"),
    (130, "Leytonstone E11"),
    (100, "Cheapside \u00b7 Poultry \u00b7 Threadneedle Street"),
    (60, "Mind the gap. Q3 revenue up 18% to \u00a34.2m, the roadmap is on slide 12."),
]

NL = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (120, "0123456789 \u0133 \u0132 \u00eb \u00ef \u2019t \u2019s"),
    (130, "Koffie verkeerd"),
    (130, "Haarlemmerstraat"),
    (100, "Het Spui \u00b7 Athenaeum \u00b7 Paradiso"),
    (60, "Boekenmarkt op vrijdag, een tweedehands fiets en de hele stad open."),
]


def main(font_path, out, which="berlin"):
    global LINES
    LINES = {"tucson": TUCSON, "la": LA, "pdx": PDX, "nl": NL, "fr": FR, "ldn": LDN}.get(which, LINES)
    W = 2400
    pad = 60
    ys = []
    y = pad
    for size, _ in LINES:
        ys.append(y)
        y += int(size * 1.25)
    # drawn 4x and scaled down: FreeType auto-hints unhinted fonts at small
    # sizes and snaps flared stems to the pixel grid, which fakes notches
    S = 4
    img = Image.new("RGB", (W * S, (y + pad) * S), (243, 236, 220))  # enamel cream
    d = ImageDraw.Draw(img)
    for (size, text), y in zip(LINES, ys):
        f = ImageFont.truetype(font_path, size * S)
        d.text((pad * S, y * S), text, font=f, fill=(20, 32, 78))  # BVG-ish deep blue
    img = img.resize((W, img.height // S), Image.LANCZOS)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
