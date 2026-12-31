"""Authoritative 30-product Pakistani FMCG demonstration catalogue for PakBrand AI."""

from __future__ import annotations

from typing import Any, Dict, List

from config.settings import CUSTOM_AI_CLASS_LABEL, get_supported_classes

DEMO_IMAGE_DIR_REL = "assets/products/demo"
DEMO_PROVENANCE_NOTE = (
    "Illustrative AI-generated ecommerce studio mockup created for university demonstration "
    "(no fake QR codes or authentication seals)."
)


def _resolve_ai_class(preferred_class: str | None) -> tuple[str, bool]:
    """Read supported AI classes dynamically from assets/config.json — never force unrelated classes."""
    supported = set(get_supported_classes())
    if preferred_class and preferred_class in supported:
        return preferred_class, True
    return CUSTOM_AI_CLASS_LABEL, False


RAW_DEMO_PRODUCTS: List[Dict[str, Any]] = [
    # CHIPS AND SNACKS (01–10)
    {
        "num": 1, "product_name": "Lay's Masala", "brand_name": "Lay's",
        "manufacturer_name": "PepsiCo Pakistan (Frito-Lay)", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "34g", "price": 50.0,
        "sku": "PKB-LAY-MAS-034", "batch_number": "DEMO-LAY-26001",
        "mfg": "2026-10-15", "exp": "2027-04-15", "ai_class": None,
        "image_file": "lays_masala.webp",
        "description": "Classic spiced masala potato chips (demo catalogue record).",
    },
    {
        "num": 2, "product_name": "Lay's French Cheese", "brand_name": "Lay's",
        "manufacturer_name": "PepsiCo Pakistan (Frito-Lay)", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "34g", "price": 50.0,
        "sku": "PKB-LAY-FCH-034", "batch_number": "DEMO-LAY-26002",
        "mfg": "2026-10-18", "exp": "2027-04-18", "ai_class": None,
        "image_file": "lays_french_cheese.webp",
        "description": "French cheese seasoned potato chips (demo catalogue record).",
    },
    {
        "num": 3, "product_name": "Lay's Salted", "brand_name": "Lay's",
        "manufacturer_name": "PepsiCo Pakistan (Frito-Lay)", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "34g", "price": 50.0,
        "sku": "PKB-LAY-SLT-034", "batch_number": "DEMO-LAY-26003",
        "mfg": "2026-10-20", "exp": "2027-04-20", "ai_class": None,
        "image_file": "lays_salted.webp",
        "description": "Classic lightly salted potato chips (demo catalogue record).",
    },
    {
        "num": 4, "product_name": "Kurkure Chutney Chaska", "brand_name": "Kurkure",
        "manufacturer_name": "PepsiCo Pakistan (Frito-Lay)", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "40g", "price": 50.0,
        "sku": "PKB-KRK-CHC-040", "batch_number": "DEMO-KRK-26004",
        "mfg": "2026-10-22", "exp": "2027-04-22", "ai_class": None,
        "image_file": "kurkure_chutney_chaska.webp",
        "description": "Crunchy corn puffs with tangy chutney seasoning (demo catalogue record).",
    },
    {
        "num": 5, "product_name": "Cheetos Flamin' Hot", "brand_name": "Cheetos",
        "manufacturer_name": "PepsiCo Pakistan (Frito-Lay)", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "35g", "price": 60.0,
        "sku": "PKB-CHT-FLH-035", "batch_number": "DEMO-CHT-26005",
        "mfg": "2026-10-24", "exp": "2027-04-24", "ai_class": None,
        "image_file": "cheetos_flamin_hot.webp",
        "description": "Fiery spicy crunchy cheese snacks (demo catalogue record).",
    },
    {
        "num": 6, "product_name": "Cheetos Cheese", "brand_name": "Cheetos",
        "manufacturer_name": "PepsiCo Pakistan (Frito-Lay)", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "35g", "price": 60.0,
        "sku": "PKB-CHT-CHE-035", "batch_number": "DEMO-CHT-26006",
        "mfg": "2026-10-25", "exp": "2027-04-25", "ai_class": None,
        "image_file": "cheetos_cheese.webp",
        "description": "Baked crunchy cheese-flavored corn puffs (demo catalogue record).",
    },
    {
        "num": 7, "product_name": "Kolson Slanty Jalapeno", "brand_name": "Kolson",
        "manufacturer_name": "Lotte Kolson (Pvt.) Ltd", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "18g", "price": 50.0,
        "sku": "PKB-SLT-JAL-018", "batch_number": "DEMO-SLT-26007",
        "mfg": "2026-11-01", "exp": "2027-05-01", "ai_class": "Kolson Slanty",
        "image_file": "slanty_jalapeno.webp",
        "description": "Jalapeno-flavored crunchy extruded snack (demo catalogue record).",
    },
    {
        "num": 8, "product_name": "Kolson Slanty Salted", "brand_name": "Kolson",
        "manufacturer_name": "Lotte Kolson (Pvt.) Ltd", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "18g", "price": 50.0,
        "sku": "PKB-SLT-SLT-018", "batch_number": "DEMO-SLT-26008",
        "mfg": "2026-11-02", "exp": "2027-05-02", "ai_class": "Kolson Slanty",
        "image_file": "slanty_salted.webp",
        "description": "Classic salted crunchy extruded snack (demo catalogue record).",
    },
    {
        "num": 9, "product_name": "Super Crisp BBQ", "brand_name": "Super Crisp",
        "manufacturer_name": "Popular Food Industries", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "30g", "price": 50.0,
        "sku": "PKB-SCR-BBQ-030", "batch_number": "DEMO-SCR-26009",
        "mfg": "2026-11-04", "exp": "2027-05-04", "ai_class": "Super Crisp",
        "image_file": "super_crisp_bbq.webp",
        "description": "Smoky barbecue seasoned potato chips (demo catalogue record).",
    },
    {
        "num": 10, "product_name": "Super Crisp Salted", "brand_name": "Super Crisp",
        "manufacturer_name": "Popular Food Industries", "category": "Chips & Snacks",
        "country_of_origin": "Pakistan", "weight_volume": "30g", "price": 50.0,
        "sku": "PKB-SCR-SLT-030", "batch_number": "DEMO-SCR-26010",
        "mfg": "2026-11-05", "exp": "2027-05-05", "ai_class": "Super Crisp",
        "image_file": "super_crisp_salted.webp",
        "description": "Golden salted potato chips (demo catalogue record).",
    },
    # BISCUITS (11–18)
    {
        "num": 11, "product_name": "Peek Freans Sooper", "brand_name": "Peek Freans",
        "manufacturer_name": "English Biscuit Manufacturers (EBM)", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "80g", "price": 60.0,
        "sku": "PKB-PFR-SOP-080", "batch_number": "DEMO-SOP-26011",
        "mfg": "2026-11-06", "exp": "2027-07-06", "ai_class": "Sooper",
        "image_file": "sooper_original.webp",
        "description": "Original egg and milk baked biscuits (demo catalogue record).",
    },
    {
        "num": 12, "product_name": "LU Prince", "brand_name": "LU",
        "manufacturer_name": "Continental Biscuits Limited (CBL)", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "120g", "price": 100.0,
        "sku": "PKB-LU-PRC-120", "batch_number": "DEMO-PRC-26012",
        "mfg": "2026-11-08", "exp": "2027-07-08", "ai_class": "LU Prince",
        "image_file": "lu_prince.webp",
        "description": "Chocolate cream sandwich biscuits (demo catalogue record).",
    },
    {
        "num": 13, "product_name": "LU Candi", "brand_name": "LU",
        "manufacturer_name": "Continental Biscuits Limited (CBL)", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "84g", "price": 60.0,
        "sku": "PKB-LU-CND-084", "batch_number": "DEMO-CND-26013",
        "mfg": "2026-11-09", "exp": "2027-07-09", "ai_class": "LU Candi",
        "image_file": "lu_candi.webp",
        "description": "Caramelized brown sugar crisp biscuits (demo catalogue record).",
    },
    {
        "num": 14, "product_name": "Peek Freans Gluco", "brand_name": "Peek Freans",
        "manufacturer_name": "English Biscuit Manufacturers (EBM)", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "110g", "price": 50.0,
        "sku": "PKB-PFR-GLU-110", "batch_number": "DEMO-GLU-26014",
        "mfg": "2026-11-10", "exp": "2027-07-10", "ai_class": None,
        "image_file": "gluco_biscuit.webp",
        "description": "Classic wheat glucose energy biscuits (demo catalogue record).",
    },
    {
        "num": 15, "product_name": "Peek Freans Rio", "brand_name": "Peek Freans",
        "manufacturer_name": "English Biscuit Manufacturers (EBM)", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "82g", "price": 50.0,
        "sku": "PKB-PFR-RIO-082", "batch_number": "DEMO-RIO-26015",
        "mfg": "2026-11-11", "exp": "2027-07-11", "ai_class": None,
        "image_file": "peek_freans_rio.webp",
        "description": "Chocolate biscuit with vanilla cream filling (demo catalogue record).",
    },
    {
        "num": 16, "product_name": "LU Gala", "brand_name": "LU",
        "manufacturer_name": "Continental Biscuits Limited (CBL)", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "78g", "price": 50.0,
        "sku": "PKB-LU-GAL-078", "batch_number": "DEMO-GAL-26016",
        "mfg": "2026-11-12", "exp": "2027-07-12", "ai_class": None,
        "image_file": "lu_gala.webp",
        "description": "Crisp egg biscuit snack pack (demo catalogue record).",
    },
    {
        "num": 17, "product_name": "Oreo Original", "brand_name": "Oreo",
        "manufacturer_name": "Mondelēz International", "category": "Biscuits",
        "country_of_origin": "Imported / Multi-origin", "weight_volume": "133g", "price": 180.0,
        "sku": "PKB-ORE-ORI-133", "batch_number": "DEMO-ORE-26017",
        "mfg": "2026-10-12", "exp": "2027-08-12", "ai_class": None,
        "image_file": "oreo_original.webp",
        "description": "Cocoa sandwich cookies with vanilla creme (demo catalogue record).",
    },
    {
        "num": 18, "product_name": "Bisconni Cocomo", "brand_name": "Bisconni",
        "manufacturer_name": "Ismail Industries Limited", "category": "Biscuits",
        "country_of_origin": "Pakistan", "weight_volume": "45g", "price": 50.0,
        "sku": "PKB-BSC-COC-045", "batch_number": "DEMO-COC-26018",
        "mfg": "2026-11-14", "exp": "2027-07-14", "ai_class": None,
        "image_file": "bisconni_cocomo.webp",
        "description": "Mini crunchy shells filled with chocolate cream (demo catalogue record).",
    },
    # CONFECTIONERY (19–22)
    {
        "num": 19, "product_name": "CandyLand ABC Jelly", "brand_name": "CandyLand",
        "manufacturer_name": "Ismail Industries Limited", "category": "Confectionery",
        "country_of_origin": "Pakistan", "weight_volume": "65g", "price": 60.0,
        "sku": "PKB-CNL-ABC-065", "batch_number": "DEMO-ABC-26019",
        "mfg": "2026-11-15", "exp": "2027-11-15", "ai_class": None,
        "image_file": "abc_jelly.webp",
        "description": "Assorted fruit-flavored alphabet jelly candies (demo catalogue record).",
    },
    {
        "num": 20, "product_name": "CandyLand Chilli Milli", "brand_name": "CandyLand",
        "manufacturer_name": "Ismail Industries Limited", "category": "Confectionery",
        "country_of_origin": "Pakistan", "weight_volume": "65g", "price": 60.0,
        "sku": "PKB-CNL-CHM-065", "batch_number": "DEMO-CHM-26020",
        "mfg": "2026-11-16", "exp": "2027-11-16", "ai_class": None,
        "image_file": "chilli_milli.webp",
        "description": "Tangy chili-shaped gummy jelly candies (demo catalogue record).",
    },
    {
        "num": 21, "product_name": "Ding Dong Bubble Gum", "brand_name": "Ding Dong",
        "manufacturer_name": "Hilal Foods (Pvt.) Ltd", "category": "Confectionery",
        "country_of_origin": "Pakistan", "weight_volume": "30g", "price": 40.0,
        "sku": "PKB-DNG-BBL-030", "batch_number": "DEMO-DNG-26021",
        "mfg": "2026-11-18", "exp": "2028-05-18", "ai_class": None,
        "image_file": "ding_dong_bubble.webp",
        "description": "Sweet fruit bubble gum pouch (demo catalogue record).",
    },
    {
        "num": 22, "product_name": "Cadbury Dairy Milk", "brand_name": "Cadbury",
        "manufacturer_name": "Mondelēz International", "category": "Confectionery",
        "country_of_origin": "Imported / Multi-origin", "weight_volume": "90g", "price": 320.0,
        "sku": "PKB-CAD-DMK-090", "batch_number": "DEMO-CAD-26022",
        "mfg": "2026-10-05", "exp": "2027-10-05", "ai_class": None,
        "image_file": "cadbury_dairy_milk.webp",
        "description": "Creamy milk chocolate bar (demo catalogue record).",
    },
    # TEA (23–26)
    {
        "num": 23, "product_name": "Tapal Danedar", "brand_name": "Tapal",
        "manufacturer_name": "Tapal Tea (Pvt.) Ltd", "category": "Tea",
        "country_of_origin": "Pakistan (Blended)", "weight_volume": "190g", "price": 450.0,
        "sku": "PKB-TAP-DAN-190", "batch_number": "DEMO-TAP-26023",
        "mfg": "2026-11-01", "exp": "2028-11-01", "ai_class": "Tapal Danedar",
        "image_file": "tapal_danedar.webp",
        "description": "Rich granular black leaf tea blend (demo catalogue record).",
    },
    {
        "num": 24, "product_name": "Brooke Bond Supreme Tea", "brand_name": "Brooke Bond Supreme",
        "manufacturer_name": "Unilever Pakistan Limited", "category": "Tea",
        "country_of_origin": "Pakistan (Blended)", "weight_volume": "190g", "price": 440.0,
        "sku": "PKB-BBS-SUP-190", "batch_number": "DEMO-SUP-26024",
        "mfg": "2026-11-03", "exp": "2028-11-03", "ai_class": "Supreme Tea",
        "image_file": "brooke_bond_supreme.webp",
        "description": "Signature strong black tea blend (demo catalogue record).",
    },
    {
        "num": 25, "product_name": "Islamabad Tea", "brand_name": "Islamabad Tea",
        "manufacturer_name": "Islamabad Tea Company", "category": "Tea",
        "country_of_origin": "Pakistan (Blended)", "weight_volume": "200g", "price": 420.0,
        "sku": "PKB-ISB-TEA-200", "batch_number": "DEMO-ISB-26025",
        "mfg": "2026-11-05", "exp": "2028-11-05", "ai_class": "Islamabad Tea",
        "image_file": "islamabad_tea.webp",
        "description": "Traditional aromatic Pakistani black tea (demo catalogue record).",
    },
    {
        "num": 26, "product_name": "Meezan Ultra Rich Tea", "brand_name": "Meezan",
        "manufacturer_name": "Meezan Group", "category": "Tea",
        "country_of_origin": "Pakistan (Blended)", "weight_volume": "190g", "price": 430.0,
        "sku": "PKB-MZN-URT-190", "batch_number": "DEMO-MZN-26026",
        "mfg": "2026-11-07", "exp": "2028-11-07", "ai_class": "Meezan Ultra Rich Tea",
        "image_file": "meezan_ultra_rich_tea.webp",
        "description": "Full-bodied ultra-rich black tea (demo catalogue record).",
    },
    # BEVERAGES AND DAIRY (27–30)
    {
        "num": 27, "product_name": "Shezan Apple", "brand_name": "Shezan",
        "manufacturer_name": "Shezan International Limited", "category": "Beverages & Dairy",
        "country_of_origin": "Pakistan", "weight_volume": "250ml", "price": 70.0,
        "sku": "PKB-SHZ-APP-250", "batch_number": "DEMO-SHZ-26027",
        "mfg": "2026-11-10", "exp": "2027-08-10", "ai_class": "Shezan Apple",
        "image_file": "shezan_apple.webp",
        "description": "Chilled apple juice drink tetra pack (demo catalogue record).",
    },
    {
        "num": 28, "product_name": "Fresher Guava Nectar", "brand_name": "Fresher",
        "manufacturer_name": "Al-Hilal Industries (Pvt.) Ltd", "category": "Beverages & Dairy",
        "country_of_origin": "Pakistan", "weight_volume": "250ml", "price": 75.0,
        "sku": "PKB-FRS-GUV-250", "batch_number": "DEMO-FRS-26028",
        "mfg": "2026-11-12", "exp": "2027-08-12", "ai_class": "Fresher Guava",
        "image_file": "fresher_guava.webp",
        "description": "Tropical pink guava nectar juice pack (demo catalogue record).",
    },
    {
        "num": 29, "product_name": "Pakola Ice Cream Soda", "brand_name": "Pakola",
        "manufacturer_name": "Mehran Bottlers (Pvt.) Ltd", "category": "Beverages & Dairy",
        "country_of_origin": "Pakistan", "weight_volume": "500ml", "price": 120.0,
        "sku": "PKB-PKL-ICS-500", "batch_number": "DEMO-PKL-26029",
        "mfg": "2026-11-14", "exp": "2027-05-14", "ai_class": None,
        "image_file": "pakola_ice_cream_soda.webp",
        "description": "Iconic green carbonated ice cream soda (demo catalogue record).",
    },
    {
        "num": 30, "product_name": "Olper's Milk", "brand_name": "Olper's",
        "manufacturer_name": "FrieslandCampina Engro Pakistan", "category": "Beverages & Dairy",
        "country_of_origin": "Pakistan", "weight_volume": "1L", "price": 310.0,
        "sku": "PKB-OLP-MLK-1000", "batch_number": "DEMO-OLP-26030",
        "mfg": "2026-11-15", "exp": "2027-02-15", "ai_class": None,
        "image_file": "olpers_milk.webp",
        "description": "UHT full-cream dairy milk tetra pack (demo catalogue record).",
    },
]


def get_demo_catalog() -> List[Dict[str, Any]]:
    """Return enriched 30-product demo records with dynamic AI class compatibility."""
    items: List[Dict[str, Any]] = []
    for row in RAW_DEMO_PRODUCTS:
        num = int(row["num"])
        ai_class, ai_supported = _resolve_ai_class(row.get("ai_class"))
        items.append(
            {
                **row,
                "product_code": f"PKB-DEMO-{num:04d}",
                "serial_number": f"PKB-DEMO-SN-{num:06d}",
                "nfc_ref": f"SIM-NFC-PK-{num:06d}",
                "market": "Pakistan",
                "currency": "PKR",
                "status": "active",
                "ai_class_name": ai_class,
                "ai_supported": ai_supported,
                "is_demo": True,
                "image_provenance": DEMO_PROVENANCE_NOTE,
                "image_source_url": "local-generated://nano-banana-studio-mockup",
            }
        )
    return items
