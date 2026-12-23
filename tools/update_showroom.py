"""Builds the Showroom page from the folders in showroom/. GitHub runs this by itself
when photos are pushed (.github/workflows/showroom.yml). To run it by hand:

    python tools/update_showroom.py

Every folder in showroom/ is a group, and every photo in it is shown. main.txt in the
folder can describe them: image name = caption = description (optional)

A photo that cannot be used is skipped with a warning, so one bad file never holds
up the rest. The photos you added are never changed. Needs Pillow: pip install pillow
"""

import hashlib
import os
import re
import sys
from html import escape

sys.dont_write_bytecode = True  # no __pycache__ folder in the project
from update_images import BUILT, ROOT, TYPES, Image, load_photo, save

SHOWROOM = ROOT / "showroom"
OUT = BUILT / "showroom"
PAGE = ROOT / "showroom.html"
MARKED = re.compile(r"(<!-- showroom:start[^\n]*-->).*?([ \t]*<!-- showroom:end -->)", re.S)

# Largest size of each copy: in the rows on the page, and zoomed in
SIZES = {"row": (1200, 800), "zoom": (1920, 1920)}


def warn(message):
    # GitHub shows lines that start like this on the page of the run
    print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "  Warning: ") + message)


def in_order(name):
    """Sorts 2 before 10."""
    return [(int(part), "") if part.isdigit() else (0, part)
            for part in re.split(r"([0-9]+)", name.casefold())]


def read_notes(folder):
    """The lines of main.txt as {image name: (caption, description)}, in order."""
    notes = {}
    # Any .txt will do: Windows can hide that a file is really main.txt.txt
    for path in sorted(folder.glob("*.txt")):
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                name, caption, description = (*map(str.strip, line.split("=", 2)), "", "")[:3]
                notes[name.casefold()] = (caption, description)
    return notes


def find_photos(folder):
    """The photos of a group, in order, as (path, caption, description)."""
    notes = read_notes(folder)
    photos = {}
    for path in sorted(folder.iterdir(), key=lambda path: in_order(path.name)):
        if path.suffix.lower() in TYPES:
            # main.txt can name a photo with or without .jpg
            names = (path.name.casefold(), path.stem.casefold())
            photos[path] = next((name for name in names if name in notes), None)
        elif path.is_file() and path.suffix.lower() != ".txt" and path.name[0] != ".":
            warn(f"{folder.name}/{path.name} was skipped. Save it as JPG, PNG or WebP.")
    for name in notes:
        if name not in photos.values():
            warn(f"{folder.name}: main.txt describes '{name}', but there is no such photo.")

    places = {name: place for place, name in enumerate(notes)}
    ordered = sorted(photos, key=lambda path: places.get(photos[path], len(places)))
    return [(path, *notes.get(photos[path], ("", ""))) for path in ordered]


def publish(path):
    """Makes the copies for the website, as {size name: (file name, width, height)}."""
    # Named after the content: a changed photo gets a new address, so browsers never
    # show an old copy, and photos that did not change are not made again
    key = hashlib.sha256(repr(SIZES).encode() + path.read_bytes()).hexdigest()[:16]
    files = {size: OUT / f"{key}-{size}.jpg" for size in SIZES}
    if not all(file.exists() for file in files.values()):
        photo = load_photo(path)
        for size, file in files.items():
            copy = photo.copy()
            copy.thumbnail(SIZES[size], Image.LANCZOS)
            save(copy, file)
    copies = {}
    for size, file in files.items():
        with Image.open(file) as copy:
            copies[size] = (file.name, *copy.size)
    return copies


def photo_item(copies, caption, description):
    name, width, height = copies["row"]
    zoom_name, zoom_width, zoom_height = copies["zoom"]
    more = f' data-description="{escape(description)}"' if description else ""
    return (
        f'<li class="tile" style="--ratio: {width / height:.3f}">'
        f'<button type="button" aria-haspopup="dialog">'
        f'<img loading="lazy" src="images/built/showroom/{name}" width="{width}" height="{height}" '
        f'data-zoom="images/built/showroom/{zoom_name}" '
        f'data-zoom-width="{zoom_width}" data-zoom-height="{zoom_height}" '
        f'alt="{escape(caption)}"{more} draggable="false" /></button></li>'
    )


def main():
    page = PAGE.read_bytes().decode("utf-8")
    if len(MARKED.findall(page)) != 1:
        sys.exit("Nothing was changed. The showroom markers are missing from showroom.html.")

    lines, used, groups = [], set(), 0
    folders = [path for path in SHOWROOM.iterdir() if path.is_dir()] if SHOWROOM.is_dir() else []
    for folder in sorted(folders, key=lambda path: in_order(path.name)):
        # "1 - Figures" is shown as "Figures"
        title = re.sub(r"^[0-9]+\s*[-._)]\s*(?=\S)", "", folder.name)
        items = []
        for path, caption, description in find_photos(folder):
            try:
                copies = publish(path)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                warn(f"{folder.name}/{path.name} was skipped. It could not be opened: {error}")
                continue
            used.update(name for name, *_ in copies.values())
            items.append("\t\t" + photo_item(copies, caption or title, description))
        print(f"  {title}: {len(items)} photos")
        if items:
            groups += 1
            lines += [
                "<section>", f'\t<h2 dir="auto">{escape(title)}</h2>',
                '\t<ul class="photo-grid">', *items, "\t</ul>", "</section>",
            ]
    if not lines:
        lines = ["<p>New photos are on their way.</p>"]

    for old in OUT.glob("*.jpg"):
        if old.name not in used:
            old.unlink()

    newline = "\r\n" if "\r\n" in page else "\n"
    body = "".join("\t\t\t\t" + line + newline for line in lines)
    page = MARKED.sub(lambda m: m[1] + newline + body + m[2], page)
    PAGE.write_bytes(page.encode("utf-8"))
    print(f"Done: {groups} groups on the Showroom page.")


if __name__ == "__main__":
    main()
