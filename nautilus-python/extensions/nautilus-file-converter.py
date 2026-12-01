
#!/usr/bin/env python3

import os
import sys
import shutil
import tempfile
import subprocess
import gi

gi.require_version("Nautilus", "4.1")

from gi.repository import Nautilus, GObject


PDF2DOCX_PYTHON = os.path.expanduser(
    "~/.local/share/file-tools/venv/bin/python"
)

VIDEO_EXT = {
    "mp4", "mkv", "webm", "mov", "avi",
    "flv", "wmv", "m4v", "mpeg", "mpg", "3gp"
}

IMAGE_EXT = {
    "jpg", "jpeg", "png", "webp",
    "bmp", "tiff", "tif", "gif", "heic", "avif"
}

VIDEO_FORMATS = ["MP4", "MKV", "WebM", "MOV", "AVI", "GIF"]
IMAGE_FORMATS = ["JPG", "PNG", "WebP", "TIFF", "BMP"]

EXTENSIONS = {
    "MP4": "mp4",
    "MKV": "mkv",
    "GIF": "gif",
    "WebM": "webm",
    "MOV": "mov",
    "AVI": "avi",
    "JPG": "jpg",
    "PNG": "png",
    "WebP": "webp",
    "TIFF": "tiff",
    "BMP": "bmp",
    "PDF": "pdf",
    "DOCX": "docx"
}


def notify(title, message):
    subprocess.run(
        ["notify-send", title, message],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )


def run(command):
    result = subprocess.run(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True
    )
    return result.returncode == 0


def convert_file(category, fmt, source):
    directory = os.path.dirname(source)
    filename = os.path.splitext(os.path.basename(source))[0]

    output = os.path.join(
        directory,
        f"{filename}_converted.{EXTENSIONS[fmt]}"
    )

    if os.path.exists(output):
        return False

    success = False

    if category == "video":

        if fmt == "GIF":
            command = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel", "error",
                "-nostdin",
                "-n",
                "-i", source,
                "-filter_complex",
                "fps=15,scale=720:-1:flags=lanczos,"
                "split[a][b];"
                "[a]palettegen=stats_mode=diff[p];"
                "[b][p]paletteuse=dither=bayer",
                "-loop", "0",
                "-an",
                output
            ]

        else:
            codecs = {
                "MP4": [
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-movflags", "+faststart"
                ],
                "MKV": [
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac"
                ],
                "WebM": [
                    "-c:v", "libvpx-vp9",
                    "-crf", "32",
                    "-b:v", "0",
                    "-c:a", "libopus"
                ],
                "MOV": [
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac"
                ],
                "AVI": [
                    "-c:v", "mpeg4",
                    "-q:v", "4",
                    "-c:a", "libmp3lame"
                ]
            }

            command = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel", "error",
                "-nostdin",
                "-n",
                "-i", source,
                "-map", "0:v:0",
                "-map", "0:a?",
                *codecs[fmt],
                output
            ]

        success = run(command)

    elif category == "image":
        converter = shutil.which("magick") or shutil.which("convert")

        if not converter:
            return False

        command = [converter, source, "-auto-orient"]

        if fmt == "JPG":
            command += [
                "-background", "white",
                "-alpha", "remove",
                "-alpha", "off"
            ]

        command.append(output)
        success = run(command)

    elif category == "docx":
        with tempfile.TemporaryDirectory() as temp:
            profile = os.path.join(temp, "profile")

            success = run([
                "libreoffice",
                "--headless",
                f"-env:UserInstallation=file://{profile}",
                "--convert-to", "pdf",
                "--outdir", temp,
                source
            ])

            generated = os.path.join(temp, filename + ".pdf")

            if success and os.path.isfile(generated):
                shutil.move(generated, output)
            else:
                success = False

    elif category == "pdf":
        if not os.path.isfile(PDF2DOCX_PYTHON):
            return False

        code = """
import sys
from pdf2docx import Converter

source, destination = sys.argv[1], sys.argv[2]

cv = Converter(source)
try:
    cv.convert(destination)
finally:
    cv.close()
"""

        success = run([
            PDF2DOCX_PYTHON,
            "-c",
            code,
            source,
            output
        ])

    if not success and os.path.exists(output):
        os.remove(output)

    return success and os.path.isfile(output)


def worker(category, fmt, files):
    successful = 0
    failed = 0

    for source in files:
        if not os.path.isfile(source):
            failed += 1
            continue

        try:
            if convert_file(category, fmt, source):
                successful += 1
            else:
                failed += 1
        except Exception:
            failed += 1

    if successful and not failed:
        notify(
            "Conversion complete",
            f"Successfully converted {successful} file(s)."
        )
    elif successful and failed:
        notify(
            "Conversion finished",
            f"Successful: {successful} | Failed: {failed}"
        )
    elif failed:
        notify(
            "Conversion failed",
            f"Could not convert {failed} file(s)."
        )


class FileConverter(GObject.GObject, Nautilus.MenuProvider):

    def get_file_items(self, files):
        selected = {
            "video": [],
            "image": [],
            "docx": [],
            "pdf": []
        }

        for file in files:
            location = file.get_location()
            path = location.get_path()

            if not path or not os.path.isfile(path):
                continue

            ext = os.path.splitext(path)[1][1:].lower()

            if ext in VIDEO_EXT:
                selected["video"].append(path)
            elif ext in IMAGE_EXT:
                selected["image"].append(path)
            elif ext == "docx":
                selected["docx"].append(path)
            elif ext == "pdf":
                selected["pdf"].append(path)

        menus = []

        if selected["docx"] or selected["pdf"]:
            submenu = Nautilus.Menu()

            if selected["docx"]:
                self.add_action(
                    submenu, "DOCX → PDF",
                    "docx", "PDF", selected["docx"]
                )

            if selected["pdf"]:
                self.add_action(
                    submenu, "PDF → DOCX",
                    "pdf", "DOCX", selected["pdf"]
                )

            menus.append(
                self.make_submenu("Convert Document", submenu)
            )

        if selected["video"]:
            submenu = Nautilus.Menu()

            for fmt in VIDEO_FORMATS:
                self.add_action(
                    submenu, fmt,
                    "video", fmt, selected["video"]
                )

            menus.append(
                self.make_submenu("Convert Video", submenu)
            )

        if selected["image"]:
            submenu = Nautilus.Menu()

            for fmt in IMAGE_FORMATS:
                self.add_action(
                    submenu, fmt,
                    "image", fmt, selected["image"]
                )

            menus.append(
                self.make_submenu("Convert Image", submenu)
            )

        return menus

    def make_submenu(self, label, submenu):
        item = Nautilus.MenuItem(
            name="FileConverter::" + label.replace(" ", ""),
            label=label
        )

        item.set_submenu(submenu)
        return item

    def add_action(self, menu, label, category, fmt, paths):
        item = Nautilus.MenuItem(
            name=f"FileConverter::{category}_{fmt}",
            label=label
        )

        item.connect(
            "activate",
            self.convert,
            category,
            fmt,
            list(paths)
        )

        menu.append_item(item)

    def convert(self, menu_item, category, fmt, paths):
        subprocess.Popen(
            [
                sys.executable,
                os.path.abspath(__file__),
                "--worker",
                category,
                fmt,
                *paths
            ],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

    def get_background_items(self, *args):
        return []


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] == "--worker":
        worker(
            sys.argv[2],
            sys.argv[3],
            sys.argv[4:]
        )
        sys.exit(0)
