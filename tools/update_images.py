"""Puts the photos in images/gallery and images/services on the website.

    python tools/update_images.py

Gallery:  images/gallery/1.jpg to 15.jpg (gaps are fine; .png and .webp work)
Services: images/services/3d-printing, product-design and prototyping

Each tile in the gallery gets the photo that fits it best: the least cut off and
the sharpest. The script crops the photos around the centre and rewrites the
gallery list in index.html. The cropped copies go to images/built;
the photos you added are never changed. Needs Pillow: pip install pillow
"""

import re
import sys
from html import escape
from itertools import cycle
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Pillow is missing. Install it with: pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
GALLERY = ROOT / "images" / "gallery"
SERVICES = ROOT / "images" / "services"
BUILT = ROOT / "images" / "built"
PAGE = ROOT / "index.html"

MAX_PHOTOS = 15
SERVICE_NAMES = ("3d-printing", "product-design", "prototyping")
SERVICE_SIZE = (992, 720)
ZOOM_SIZE = (1920, 1920)
TYPES = (".jpg", ".jpeg", ".png", ".webp")

# Output size of each tile: twice its largest size on screen (see main.css)
TILES = {
    "small": (786, 544),
    "big": (1596, 1112),
    "tall": (786, 1112),
    "wide": (1596, 544),
}
# The gallery repeats these blocks. Each one fills both rows, so there are no gaps
BLOCKS = (
    ("big",), ("small", "small"), ("tall",), ("wide", "small", "small"), ("tall",),
    ("big",), ("tall",), ("small", "small"), ("tall",), ("big",), ("tall",),
)


def stop(message):
    sys.exit(f"Nothing was changed. {message}")


def find_photos(folder):
    """Photos in a folder by name, stopping on formats or names that clash."""
    photos = {}
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        name, kind = path.stem.strip().lower(), path.suffix.lower()
        if kind in (".heic", ".heif"):
            stop(f"{path.name} is an iPhone HEIC photo. Save it as JPG first.")
        if kind not in TYPES:
            continue
        if name in photos:
            stop(f"{photos[name].name} and {path.name} have the same name. Keep one.")
        photos[name] = path
    return photos


def open_photo(path):
    try:
        with Image.open(path) as source:
            if source.getexif().get_ifd(0x8825):
                print(f"  Note: {path.name} contains the GPS location where it was taken.")
            photo = ImageOps.exif_transpose(source)
            # Keep the colour profile, or iPhone photos look washed out
            in_colour = source.mode in ("RGB", "RGBA", "P")
            profile = source.info.get("icc_profile") if in_colour else None
            if photo.mode in ("RGBA", "LA", "P"):
                photo = photo.convert("RGBA")
                white = Image.new("RGBA", photo.size, "white")
                photo = Image.alpha_composite(white, photo)
            photo = photo.convert("RGB")
            photo.thumbnail((3200, 3200))  # plenty for every tile, and saves memory
            photo.info = {"icc_profile": profile}
            return photo
    except OSError as error:
        stop(f"{path.name} could not be opened: {error}")


def crop_size(photo, size):
    """The largest area of the photo with the shape of the tile."""
    scale = min(photo.width / size[0], photo.height / size[1])
    return round(size[0] * scale), round(size[1] * scale)


def tile_cost(photo, tile):
    """0 is a perfect fit. Counts what is cut off and any lack of sharpness."""
    width, height = crop_size(photo, TILES[tile])
    cut_off = 1 - (width * height) / (photo.width * photo.height)
    # Squared, so that the sharpest photos are the ones that get the big tiles
    blur = max(0, 1 - width / TILES[tile][0]) ** 2
    return cut_off + blur


def arrange(photos):
    """The gallery in order, as (photo number, tile size)."""
    tiles = []
    for block in cycle(BLOCKS):
        left = len(photos) - len(tiles)
        if not left:
            break
        tiles += block if len(block) <= left else ("big",)

    # The odd shapes choose first, as fewer photos suit them
    waiting, chosen = list(photos), {}
    for shape in ("tall", "wide", "big", "small"):
        for place, tile in enumerate(tiles):
            if tile == shape:
                best = min(waiting, key=lambda number: tile_cost(photos[number], tile))
                waiting.remove(best)
                chosen[place] = best
    return [(chosen[place], tile) for place, tile in enumerate(tiles)]


def crop(photo, size):
    # Never enlarge a small photo: the browser does that
    return ImageOps.fit(photo, min(size, crop_size(photo, size)), Image.LANCZOS)


def save(photo, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    photo.save(
        path, quality=84, optimize=True, progressive=True, icc_profile=photo.info["icc_profile"]
    )


def read_captions():
    path = GALLERY / "captions.txt"
    captions = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            match = re.match(r"\s*(\d+)\s*=\s*(.+?)\s*$", line)
            if match:
                captions[int(match[1])] = match[2]
    return captions


def main():
    numbered = {}
    for name, path in find_photos(GALLERY).items():
        if name not in map(str, range(1, MAX_PHOTOS + 1)):
            stop(f"Gallery photos are named 1 to {MAX_PHOTOS}, but found {path.name}.")
        numbered[int(name)] = path
    if not numbered:
        stop("There are no numbered photos in images/gallery.")

    service_files = find_photos(SERVICES)
    for name in SERVICE_NAMES:
        if name not in service_files:
            stop(f"images/services needs a photo named {name}.jpg.")

    with PAGE.open(encoding="utf-8", newline="") as file:
        page = file.read()
    marked = re.compile(r"(<!-- gallery:start[^\n]*-->).*?([ \t]*<!-- gallery:end -->)", re.S)
    if len(marked.findall(page)) != 1:
        stop("The gallery:start and gallery:end markers are missing from index.html.")

    # Open everything first, so a bad file stops the script before it writes
    photos = {number: open_photo(numbered[number]) for number in sorted(numbered)}
    services = {name: open_photo(service_files[name]) for name in SERVICE_NAMES}
    captions = read_captions()
    order = arrange(photos)

    for old in (BUILT / "gallery").glob("*.jpg"):
        old.unlink()

    lines = []
    print("Gallery, in the order it appears:")
    for number, tile in order:
        tile_photo = crop(photos[number], TILES[tile])
        zoom_photo = photos[number].copy()
        zoom_photo.thumbnail(ZOOM_SIZE, Image.LANCZOS)
        save(tile_photo, BUILT / "gallery" / f"{number}.jpg")
        save(zoom_photo, BUILT / "gallery" / f"{number}-zoom.jpg")

        notes = []
        if number not in captions:
            notes.append("no caption")
        if tile_photo.width < TILES[tile][0] / 2:
            notes.append("low resolution, may look soft")
        print(f"  {numbered[number].name:10} {tile:6}{' - ' + ', '.join(notes) if notes else ''}")

        style = "tile" if tile == "small" else f"tile tile-{tile}"
        caption = escape(captions.get(number, f"Trakeeb project photo {number}"))
        lines.append(
            f'\t\t\t\t\t\t<li class="{style}"><button type="button" aria-haspopup="dialog">'
            f'<img src="images/built/gallery/{number}.jpg" '
            f'width="{tile_photo.width}" height="{tile_photo.height}" '
            f'data-zoom="images/built/gallery/{number}-zoom.jpg" '
            f'data-zoom-width="{zoom_photo.width}" data-zoom-height="{zoom_photo.height}" '
            f'alt="{caption}" draggable="false" /></button></li>'
        )

    for name, photo in services.items():
        save(crop(photo, SERVICE_SIZE), BUILT / "services" / f"{name}.jpg")

    newline = "\r\n" if "\r\n" in page else "\n"
    items = newline.join(lines)
    page = marked.sub(lambda m: m[1] + newline + items + newline + m[2], page)
    with PAGE.open("w", encoding="utf-8", newline="") as file:
        file.write(page)
    print(f"Done: {len(order)} gallery photos and {len(services)} service photos.")


if __name__ == "__main__":
    main()
