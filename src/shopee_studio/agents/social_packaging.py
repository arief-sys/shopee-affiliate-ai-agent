"""Social Packaging Agent — produces platform-distinct copy with mandatory affiliate disclosures."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

from pydantic import BaseModel

from shopee_studio.agents.base import BaseAgent
from shopee_studio.agents.registry import AgentRegistry
from shopee_studio.models.common import PlatformTarget
from shopee_studio.models.product import ProductInput, ProductIntelligence
from shopee_studio.models.production import SocialPackagingBundle, SocialPostCopy
from shopee_studio.models.script import VideoScript


class SocialPackagingInput(BaseModel):
    product_input: ProductInput
    product_intelligence: ProductIntelligence
    script: VideoScript
    output_dir: str


class SocialPackagingOutput(BaseModel):
    social_packaging_path: str
    bundle: SocialPackagingBundle


def _slug_tag(text: str) -> str:
    tokens = [re.sub(r"[^a-zA-Z0-9]", "", t) for t in text.split()[:3]]
    return "".join(t.capitalize() for t in tokens if t) or "ProdukShopee"


class SocialPackagingAgent(BaseAgent):
    """Generates genuinely distinct copy for Shopee Video, TikTok, and Instagram Reels."""

    def __init__(self) -> None:
        self.contract = AgentRegistry().get("social_packaging")

    def run(self, payload: SocialPackagingInput) -> SocialPackagingOutput:
        prod = payload.product_input
        intel = payload.product_intelligence
        is_en = prod.language.lower().startswith("en")
        benefits = intel.features[:3] if intel.features else [prod.product_title]
        base_tag = _slug_tag(prod.product_title)
        cat_tag = _slug_tag(intel.category.replace("_", " "))
        offer_note = f" Info penawaran tercatat: {prod.offers[0]}." if prod.offers else ""
        offer_note_en = f" Listed offer: {prod.offers[0]}." if prod.offers else ""
        price_note = f" Harga tercatat: {prod.price_display}." if prod.price_display else ""
        price_note_en = f" Listed price: {prod.price_display}." if prod.price_display else ""

        cta_map = {c.platform_fit: c.text for c in payload.script.cta_variations}

        if is_en:
            posts: List[SocialPostCopy] = [
                SocialPostCopy(
                    platform=PlatformTarget.SHOPEE_VIDEO,
                    opening_line=f"Quick spec check on {prod.product_title} before you add to cart.",
                    description=f"Verified highlights: {'; '.join(benefits)}.{price_note_en}{offer_note_en}",
                    benefits=benefits,
                    cta=cta_map.get("shopee_video", "Check the product card / basket for current stock and sizing."),
                    hashtags=[f"#{base_tag}", f"#{cat_tag}", "#ShopeeVideo", "#ShopeeAffiliate", "#HonestSpecCheck"],
                    affiliate_disclosure="Affiliate link disclosure: I may earn a small commission at no extra cost to you.",
                    thumbnail_concept=f"Clean hero shot of {prod.product_title} with bold text 'VERIFIED SPECS'.",
                ),
                SocialPostCopy(
                    platform=PlatformTarget.TIKTOK,
                    opening_line=f"No hype — here's what {prod.product_title} actually lists on its spec sheet.",
                    description=f"Breakdown from the listing: {benefits[0]}. Full details in the video link.{offer_note_en}",
                    benefits=benefits,
                    cta=cta_map.get("tiktok", "Open the video product link to compare variants."),
                    hashtags=[f"#{base_tag}", "#TikTokFinds", "#AffiliateReview", "#ProductBreakdown", f"#{cat_tag}"],
                    affiliate_disclosure="Contains affiliate link — commission earned if purchased through the link.",
                    thumbnail_concept=f"Close-up detail frame of {prod.product_title} + question hook overlay.",
                ),
                SocialPostCopy(
                    platform=PlatformTarget.INSTAGRAM_REELS,
                    opening_line=f"Save this quick reference if you're comparing {prod.product_title}.",
                    description=(
                        f"Three verified facts to note: {' | '.join(benefits)}.{price_note_en}"
                        " Always double-check current seller listing details before checkout."
                    ),
                    benefits=benefits,
                    cta=cta_map.get("instagram_reels", "Save this Reel and check the affiliate link in bio."),
                    hashtags=[f"#{base_tag}", "#ReelsReview", "#AffiliateDisclosure", "#SmartShopping", f"#{cat_tag}"],
                    affiliate_disclosure="Ad / Affiliate disclosure: Bio link is an affiliate link.",
                    thumbnail_concept=f"Minimal vertical flatlay/front frame of {prod.product_title} with clean serif title.",
                ),
            ]
        else:
            posts = [
                SocialPostCopy(
                    platform=PlatformTarget.SHOPEE_VIDEO,
                    opening_line=f"Cek spesifikasi asli {prod.product_title} sebelum masuk keranjang.",
                    description=(
                        f"Ringkasan fakta produk: {'; '.join(benefits)}.{price_note}{offer_note} "
                        "Detail stok & varian mengikuti halaman resmi penjual."
                    ),
                    benefits=benefits,
                    cta=cta_map.get(
                        "shopee_video",
                        "Cek keranjang oranye / kartu produk untuk lihat varian dan stok terbaru (link afiliasi).",
                    ),
                    hashtags=[f"#{base_tag}", f"#{cat_tag}", "#ShopeeVideo", "#ShopeeAffiliateID", "#CekFaktaProduk"],
                    affiliate_disclosure="Transparansi afiliasi: tautan ini adalah link afiliasi Shopee; saya dapat memperoleh komisi tanpa biaya tambahan bagi pembeli.",
                    thumbnail_concept=f"Hero shot depan {prod.product_title} dengan teks tegas 'CEK DETAIL ASLI'.",
                ),
                SocialPostCopy(
                    platform=PlatformTarget.TIKTOK,
                    opening_line=f"Tanpa lebay — ini isi spesifikasi {prod.product_title} yang benar-benar tercantum.",
                    description=(
                        f"Poin utama dari deskripsi produk: {benefits[0]}.{offer_note} "
                        "Bandingkan dulu dengan kebutuhan harianmu sebelum checkout."
                    ),
                    benefits=benefits,
                    cta=cta_map.get(
                        "tiktok",
                        "Buka tautan produk di video untuk melihat ukuran dan warna yang tersedia (tautan afiliasi).",
                    ),
                    hashtags=[f"#{base_tag}", "#RacunShopeeJujur", "#ReviewSpesifikasi", "#LinkAfiliasi", f"#{cat_tag}"],
                    affiliate_disclosure="Mengandung tautan afiliasi — pembelian melalui tautan dapat memberikan komisi bagi kreator.",
                    thumbnail_concept=f"Close-up detail tekstur/bahan {prod.product_title} dengan label hook singkat.",
                ),
                SocialPostCopy(
                    platform=PlatformTarget.INSTAGRAM_REELS,
                    opening_line=f"Simpan dulu catatan singkat ini kalau lagi cari {prod.product_title}.",
                    description=(
                        f"Tiga catatan terverifikasi: {' | '.join(benefits)}.{price_note} "
                        "Pastikan cek kembali ketersediaan varian langsung di toko sebelum order."
                    ),
                    benefits=benefits,
                    cta=cta_map.get(
                        "instagram_reels",
                        "Simpan Reels ini untuk referensi, lalu cek link afiliasi di bio untuk detail lengkap.",
                    ),
                    hashtags=[f"#{base_tag}", "#ReelsProduk", "#InfoAfiliasi", "#BelanjaBijak", f"#{cat_tag}"],
                    affiliate_disclosure="Disclosure: tautan di bio adalah tautan afiliasi Shopee.",
                    thumbnail_concept=f"Frame vertikal rapi {prod.product_title} dengan ruang atas untuk judul minimalis.",
                ),
            ]

        bundle = SocialPackagingBundle(posts=posts)
        out_dir = Path(payload.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "social_packaging.json"
        out_path.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")

        return SocialPackagingOutput(
            social_packaging_path=str(out_path),
            bundle=bundle,
        )
