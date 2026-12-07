"""画像のプレビューと簡単な加工（回転・反転・白黒・縮小）。Pillow を使う。

HEIC は pillow-heif が入っている場合のみ表示できる（無ければ例外になる）。
"""
import hashlib
import os
import shutil

from PIL import Image, ImageOps

_heif_ready = False
SAVE_FORMATS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "gif": "GIF", "bmp": "BMP", "webp": "WEBP"}


def _ensure_heif():
    global _heif_ready
    if not _heif_ready:
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except Exception:
            pass
        _heif_ready = True


PREVIEW_COPY_MAX = 50 * 1024 * 1024  # これより大きい画像はキャッシュへ複製せず、元のファイルを表示する


def preview_path(path, cache_dir):
    """表示に使うファイルのパスを返す。HEIC は PNG に変換し、それ以外も複製してキャッシュする。

    同じパスのまま画像を上書きすると表示側のキャッシュが古い画像を出し続けるため、
    ファイルの更新時刻とサイズを名前に入れ、版が変わったら別のファイルとして作り直す。
    """
    st = os.stat(path)
    is_heic = path.lower().endswith(".heic")
    if not is_heic and st.st_size > PREVIEW_COPY_MAX:
        return path
    os.makedirs(cache_dir, exist_ok=True)
    stem = hashlib.md5(path.encode("utf-8")).hexdigest()
    ext = ".png" if is_heic else (os.path.splitext(path)[1].lower() or ".img")
    out = os.path.join(cache_dir, f"{stem}-{st.st_mtime_ns}-{st.st_size}{ext}")
    if os.path.exists(out):
        return out
    # 同じ画像の古い版は消す
    for name in os.listdir(cache_dir):
        if name.startswith(stem + "-"):
            try:
                os.remove(os.path.join(cache_dir, name))
            except OSError:
                pass
    if is_heic:
        _ensure_heif()
        with Image.open(path) as im:
            im.convert("RGBA").save(out, "PNG")
    else:
        shutil.copyfile(path, out)
    return out


def apply_op(src, dst, op, max_side=None):
    """画像を加工して dst に保存する。保存形式は dst の拡張子で決まる。"""
    ext = dst.lower().rsplit(".", 1)[-1]
    fmt = SAVE_FORMATS.get(ext)
    if fmt is None:
        raise ValueError(f"cannot save as .{ext}")
    with Image.open(src) as im:
        im.load()
        if op == "rot_cw":
            out = im.rotate(-90, expand=True)
        elif op == "rot_ccw":
            out = im.rotate(90, expand=True)
        elif op == "rot_180":
            out = im.rotate(180, expand=True)
        elif op == "flip_h":
            out = ImageOps.mirror(im)
        elif op == "flip_v":
            out = ImageOps.flip(im)
        elif op == "gray":
            out = ImageOps.grayscale(im)
        elif op == "resize":
            if not max_side:
                raise ValueError("max_side is required for resize")
            out = im.copy()
            out.thumbnail((max_side, max_side))
        else:
            raise ValueError(f"unknown operation: {op}")
        if fmt == "JPEG" and out.mode not in ("RGB", "L"):
            out = out.convert("RGB")
        if fmt == "JPEG":
            out.save(dst, fmt, quality=92)
        else:
            out.save(dst, fmt)
