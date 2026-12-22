"""Puts the photos in images/gallery and images/services on the website.

    python tools/update_images.py

Gallery:  images/gallery/1.jpg to 15.jpg (gaps are fine; .png and .webp work)
Services: images/services/3d-printing, product-design and prototyping

For each gallery photo the script picks the tile size that cuts off the least
and keeps it sharpest, crops around the busiest part of the picture, and
rewrites the gallery list in index.html. The cropped copies go to images/built;
the photos you added are never changed. Needs Pillow: pip install pillow
"""

import re
import sys
from html import escape
from pathlib import Path

try:
    from PIL import Image, ImageFilter, ImageOps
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

# Output size of each tile: twice its largest size on screen (see gallery.css)
TILES = {
    "small": (786, 544),
    "big": (1596, 1112),
    "tall": (786, 1112),
    "wide": (1596, 544),
}
# About how much of the gallery should be each size, so it stays mixed
SHARE = {"big": 0.2, "tall": 0.1, "wide": 0.1}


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
            if photo.mode in ("RGBA", "LA", "P"):
                photo = photo.convert("RGBA")
                white = Image.new("RGBA", photo.size, "white")
                photo = Image.alpha_composite(white, photo)
            return photo.convert("RGB")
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


def pick_tiles(photos):
    """Choose a tile per photo with the lowest total cost.

    Small tiles stack in pairs, and a wide tile needs a pair under it, so only
    mixes that leave no gaps are allowed.
    """
    best = {(0, 0, 0): (0, ())}  # (big, tall, wide) -> cost, tiles so far
    for photo in photos:
        costs = {tile: tile_cost(photo, tile) for tile in TILES}
        step = {}
        for (big, tall, wide), (cost, tiles) in best.items():
            for tile in TILES:
                key = (big + (tile == "big"), tall + (tile == "tall"), wide + (tile == "wide"))
                option = (cost + costs[tile], tiles + (tile,))
                if key not in step or option[0] < step[key][0]:
                    step[key] = option
        best = step

    total = len(photos)
    mixes = []
    for (big, tall, wide), (cost, tiles) in best.items():
        spare = total - big - tall - wide - 2 * wide
        if spare < 0 or spare % 2:
            continue
        uneven = sum(
            abs(count - SHARE[tile] * total)
            for tile, count in (("big", big), ("tall", tall), ("wide", wide))
        )
        mixes.append((cost + 0.5 * uneven, tiles))
    return min(mixes)[1]


def arrange(numbers, tiles):
    """Order the photos so blocks of the same kind are kept apart."""
    waiting = {tile: [n for n, t in zip(numbers, tiles) if t == tile] for tile in TILES}
    small = waiting["small"]
    blocks = {"pair": [], "big": [], "wide": [], "tall": []}
    blocks["wide"] = [[(n, "wide")] for n in waiting["wide"]]
    pairs = [[(n, "small") for n in small[i:i + 2]] for i in range(0, len(small), 2)]
    for block in reversed(blocks["wide"]):
        block.extend(pairs.pop())
    blocks["pair"] = pairs
    blocks["big"] = [[(n, "big")] for n in waiting["big"]]
    blocks["tall"] = [[(n, "tall")] for n in waiting["tall"]]

    order, last = [], None
    while any(blocks.values()):
        kinds = [kind for kind in blocks if blocks[kind] and kind != last]
        last = max(kinds, key=lambda kind: len(blocks[kind])) if kinds else last
        order.extend(blocks[last].pop(0))
    return order


def busiest_start(edges, length, window):
    """Where a window should start to hold the most detail, leaning to the centre."""
    spare = length - window
    if spare <= 0:
        return 0
    sums = [0]
    for value in edges:
        sums.append(sums[-1] + value)
    everything = sums[-1] or 1

    def score(start):
        a, b = (round(x * len(edges) / length) for x in (start, start + window))
        off_centre = abs(start - spare / 2) / (spare / 2)
        return (sums[b] - sums[a]) / everything - 0.08 * off_centre

    return max((round(spare * i / 40) for i in range(41)), key=score)


def crop(photo, size):
    width, height = crop_size(photo, size)
    outline = photo.convert("L")
    outline.thumbnail((400, 400))
    # The filter marks the picture's own border as an edge, so trim it
    outline = ImageOps.expand(ImageOps.crop(outline.filter(ImageFilter.FIND_EDGES), 2), 2)
    columns = list(outline.resize((outline.width, 1), Image.BOX).tobytes())
    rows = list(outline.resize((1, outline.height), Image.BOX).tobytes())
    left = busiest_start(columns, photo.width, width)
    top = busiest_start(rows, photo.height, height)
    result = photo.crop((left, top, left + width, top + height))
    if width > size[0]:
        result = result.resize(size, Image.LANCZOS)
    return result


def save(photo, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    photo.save(path, quality=84, optimize=True, progressive=True)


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
    found = find_photos(GALLERY)
    numbered = {}
    for name, path in found.items():
        if not name.isdecimal() or not 1 <= int(name) <= MAX_PHOTOS:
            stop(f"Gallery photos are named 1 to {MAX_PHOTOS}, but found {path.name}.")
        if int(name) in numbered:
            stop(f"{numbered[int(name)].name} and {path.name} are the same number. Keep one.")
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
    numbers = sorted(numbered)
    photos = {n: open_photo(numbered[n]) for n in numbers}
    services = {name: open_photo(service_files[name]) for name in SERVICE_NAMES}
    captions = read_captions()
    order = arrange(numbers, pick_tiles([photos[n] for n in numbers]))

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
