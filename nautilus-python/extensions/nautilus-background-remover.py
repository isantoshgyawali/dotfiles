import os
import sys
import subprocess
import gi

gi.require_version("Nautilus", "4.1")

from gi.repository import Nautilus, GObject

REMBG = os.path.expanduser(
    "~/.local/share/file-tools/venv/bin/rembg"
)

IMAGE_EXT = {
    "jpg", "jpeg", "png", "webp", "bmp", "tiff", "tif"
}


class BackgroundRemover(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):

        selected = []

        for file in files:
            path = file.get_location().get_path()

            if not path or not os.path.isfile(path):
                continue

            ext = os.path.splitext(path)[1][1:].lower()

            if ext in IMAGE_EXT:
                selected.append(path)

        if not selected:
            return []

        item = Nautilus.MenuItem(
            name="BackgroundRemover::Remove",
            label="Remove Background"
        )

        item.connect("activate", self.remove_background, selected)

        return [item]

    def remove_background(self, menu_item, files):

        subprocess.Popen(
            [
                sys.executable,
                os.path.abspath(__file__),
                "--worker",
                *files
            ],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )


def worker(files):

    successful = 0
    failed = 0

    for source in files:

        name = os.path.splitext(source)[0]
        output = name + "_no_bg.png"

        if os.path.exists(output):
            failed += 1
            continue

        result = subprocess.run(
            [REMBG, "i", "-m", "u2net", source, output],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        if result.returncode == 0 and os.path.isfile(output):
            successful += 1
        else:
            if os.path.exists(output):
                os.remove(output)
            failed += 1

    if successful and not failed:
        title = "Background removal complete"
        message = f"Processed {successful} image(s)."

    elif successful:
        title = "Background removal finished"
        message = f"Successful: {successful} | Failed: {failed}"

    else:
        title = "Background removal failed"
        message = f"Could not process {failed} image(s)."

    subprocess.run(
        ["notify-send", title, message],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] == "--worker":
        worker(sys.argv[2:])
