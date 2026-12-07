"""Erzeugt das Anwendungs-Icon (assets/icon.ico) aus Vektor-Grundformen."""

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "assets" / "icon.ico"


def main() -> None:
    size = 256
    img = Image.new("RGBA", (size, size), (31, 78, 121, 255))
    draw = ImageDraw.Draw(img)

    # Weiße Karte mit abgerundeten Ecken
    draw.rounded_rectangle([28, 48, 228, 208], radius=22, fill=(255, 255, 255, 255))

    # Foto-Platzhalter (Person)
    draw.rounded_rectangle([48, 78, 116, 188], radius=8, fill=(190, 215, 238, 255))
    draw.ellipse([66, 92, 98, 124], fill=(31, 78, 121, 255))          # Kopf
    draw.pieslice([56, 126, 108, 178], 180, 360, fill=(31, 78, 121, 255))  # Schultern

    # Textlinien
    for y, w in ((92, 92), (116, 76), (140, 60)):
        draw.rounded_rectangle([132, y, 132 + w, y + 12], radius=6,
                               fill=(31, 78, 121, 255))

    img.save(OUT, sizes=[(256, 256), (128, 128), (64, 64), (32, 32)])
    print(f"Icon geschrieben: {OUT}")


if __name__ == "__main__":
    main()
