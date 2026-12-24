"""Product folder ingestion helper — reads deskripsi.txt, photos, and raw footage."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from shopee_studio.models.product import ProductInput

_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}

_SPEC_LABELS = [
    "Merek",
    "Motif",
    "Gaya",
    "Asal Produk",
    "Ukuran Jumbo",
    "Produk Custom",
    "Mystery Box",
    "Panjang Atasan",
    "Bahan Non Halal",
    "Sertifikat Halal",
    "No. Sertifikasi (Halal)",
    "Bahan",
    "Acara",
    "Dikirim Dari",
    "Stok",
]


def _parse_deskripsi_txt(text: str) -> tuple[str, Optional[str], Dict[str, str], List[str], str]:
    lines = [ln.strip() for ln in text.replace("\r\n", "\n").splitlines()]
    non_empty = [ln for ln in lines if ln]
    if not non_empty:
        return "", None, {}, [], ""

    detected_url: Optional[str] = None
    remaining: List[str] = []
    for ln in non_empty:
        m_url = re.match(r"^(?:link|url)\s*:\s*(https?://\S+?)[,;.\s]*$", ln, flags=re.IGNORECASE)
        if m_url and detected_url is None:
            detected_url = m_url.group(1).strip()
            continue
        remaining.append(ln)
    non_empty = remaining
    if not non_empty:
        return "", detected_url, {}, [], ""

    title = non_empty[0]
    specs: Dict[str, str] = {}
    offers: List[str] = []
    desc_lines: List[str] = []

    # 1. Shopee two-line key/value specification block
    label_set = {lbl.lower(): lbl for lbl in _SPEC_LABELS}
    i = 0
    while i < len(non_empty):
        cur = non_empty[i]
        cur_low = cur.lower()
        if cur_low in label_set and i + 1 < len(non_empty):
            next_val = non_empty[i + 1]
            if next_val.lower() not in label_set and not next_val.startswith("("):
                specs[label_set[cur_low]] = next_val
                i += 2
                continue
        # 2. Bullet/colon specs from product description (e.g. "-Bahan Utama: Taslan Waterproof...")
        m_colon = re.match(r"^[-•*]?\s*(Bahan Utama|Isi Dakron|Furing|Pilihan Ukuran)\s*:\s*(.+)$", cur, flags=re.IGNORECASE)
        if m_colon:
            specs[m_colon.group(1).strip()] = m_colon.group(2).strip()
            i += 1
            continue
        # 3. Explicit free-gift / offer lines
        if re.search(r"(gratis|free|bonus|diskon|promo)", cur, flags=re.IGNORECASE):
            offers.append(cur)
            i += 1
            continue
        # 4. Keep clean descriptive sentences (skip noisy UI breadcrumb words)
        if cur_low not in {
            "warna",
            "ukuran",
            "spesifikasi produk",
            "kategori",
            "shopee",
            "icon arrow right",
            "tabel ukuran",
            "panduan ukuran",
            "deskripsi produk",
            "masukkan ukuransize profile entrance cta icon",
        } and not cur.startswith("Rekomendasi ukuran") and not cur.startswith("Belum ada rekomendasi"):
            cleaned = re.sub(r"^Deskripsi Produk\s*:\s*", "", cur, flags=re.IGNORECASE).strip()
            if len(cleaned.split()) >= 5 and cleaned != title:
                desc_lines.append(cleaned)
        i += 1

    # Capture sizes & colors cleanly if present
    sizes = [ln for ln in non_empty if re.match(r"^(M|L|XL|XXL)(\s*\+\s*Tas)?$", ln)]
    if sizes:
        specs["Pilihan Ukuran"] = ", ".join(dict.fromkeys(sizes))

    # Build concise description without duplicating non-sentence noise
    clean_desc = " ".join(desc_lines[:10])
    return title, detected_url, specs, offers, clean_desc


def load_product_folder(
    folder_path: Path,
    *,
    slug: Optional[str] = None,
    shopee_url: Optional[str] = None,
    price_display: Optional[str] = None,
    creative_direction: str = "",
    language: str = "id",
) -> ProductInput:
    """Ingest a local product folder containing deskripsi.txt, images, and raw videos."""
    folder = Path(folder_path)
    if not folder.is_dir():
        raise FileNotFoundError(f"Product folder not found: {folder}")

    project_slug = slug or folder.name
    photos: List[str] = []
    videos: List[str] = []
    for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        ext = entry.suffix.lower()
        if ext in _IMAGE_EXTS:
            photos.append(str(entry))
        elif ext in _VIDEO_EXTS:
            videos.append(str(entry))

    title = project_slug
    detected_url: Optional[str] = None
    specs: Dict[str, str] = {}
    offers: List[str] = []
    description = ""
    desc_file = folder / "deskripsi.txt"
    if desc_file.is_file():
        parsed_title, detected_url, specs, offers, description = _parse_deskripsi_txt(
            desc_file.read_text(encoding="utf-8", errors="replace")
        )
        if parsed_title:
            title = parsed_title

    return ProductInput(
        project_slug=project_slug,
        product_title=title,
        shopee_url=shopee_url or detected_url,
        description=description,
        specifications=specs,
        price_display=price_display,
        offers=offers,
        photo_paths=photos,
        footage_paths=videos,
        creative_direction=creative_direction,
        language=language,
    )
