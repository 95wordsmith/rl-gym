"""Deterministic seed generator for the E-commerce & Order Management gym.

Called once per gym version to build the immutable template database. Everything is derived from
``rng`` (seeded with ``SEED``) and ``initial_time`` (the gym's frozen start time), so the output is
identical on every machine.

Layout: hand-written *fixtures* (the customers, products and orders the oracle tasks and tool cases
rely on, including deliberate look-alikes) plus a realistic bulk of generated records around them.

Bulk generation keeps out of the fixtures' way:

* bulk customers never use a first or last name that contains a fixture name token, so a name search
  for a fixture customer returns only the hand-written look-alikes;
* bulk orders are never placed for fixture customers;
* products of the fixture model lines (``FIXTURE_STEMS``) appear in bulk orders only when the order is
  old enough to be finished, so every open reservation on those products comes from a fixture order
  and their stock levels are exactly the hand-written ones.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from rlgym_sdk import to_iso

SEED = 20260210

FREE_SHIPPING_SUBTOTAL_CENTS = 7500
SHIPPING_FEES = {"standard": 599, "express": 1499, "overnight": 2999}
REFUND_APPROVAL_THRESHOLD_CENTS = 50000
TRACKING_PREFIX = {"UPS": "1Z", "FedEx": "FX", "USPS": "US", "DHL": "DH"}
FIRST_ORDER_NUMBER = 10001
LAST_ORDER_NUMBER = 10600
HISTORY_DAYS = 120

# --------------------------------------------------------------------------- staff
# (id, name, role, title, team, active)
STAFF = [
    ("staff_001", "Renee Castillo", "admin", "Operations Director", "Operations", 1),
    ("staff_002", "Imani Brooks", "support_lead", "Support Team Lead", "Customer Support", 1),
    ("staff_003", "Gareth Lowe", "support_lead", "Support Team Lead", "Customer Support", 1),
    ("staff_004", "Jordan Avery", "support_agent", "Support Specialist", "Customer Support", 1),
    ("staff_005", "Mina Park", "support_agent", "Support Specialist", "Customer Support", 1),
    ("staff_006", "Luis Ortega", "support_agent", "Support Specialist", "Customer Support", 1),
    ("staff_007", "Farah Siddiqui", "support_agent", "Senior Support Specialist", "Customer Support", 1),
    ("staff_008", "Connor Walsh", "support_agent", "Support Specialist", "Customer Support", 0),
    ("staff_009", "Bea Lindholm", "support_agent", "Support Specialist", "Customer Support", 1),
    ("staff_010", "Priyanka Desai", "catalog_manager", "Catalog Manager", "Merchandising", 1),
    ("staff_011", "Otto Reinhardt", "catalog_manager", "Inventory Planner", "Merchandising", 1),
    ("staff_012", "Shauna Kelly", "viewer", "Finance Analyst", "Finance", 1),
    ("staff_013", "Dmitri Volkov", "viewer", "Marketing Analyst", "Marketing", 1),
    ("staff_014", "Alice Fontaine", "support_agent", "Support Specialist", "Customer Support", 1),
    ("staff_015", "Kenji Morita", "catalog_manager", "Merchandising Assistant", "Merchandising", 1),
    ("staff_016", "Zoe Abbott", "viewer", "Operations Intern", "Operations", 1),
]
SUPPORT_AGENTS = ["staff_004", "staff_005", "staff_006", "staff_007", "staff_009", "staff_014"]
SUPPORT_LEADS = ["staff_002", "staff_003"]
CATALOG_STAFF = ["staff_010", "staff_011", "staff_015"]

# --------------------------------------------------------------------------- catalog
# (id, name, parent_id, description)
CATEGORIES = [
    ("cat_01", "Lighting", None, "Lamps and smart lighting for home and office."),
    ("cat_02", "Kitchen", None, "Appliances, cookware and tools for the kitchen."),
    ("cat_03", "Office", None, "Furniture, accessories and stationery for the workspace."),
    ("cat_04", "Drinkware & Travel", None, "Mugs, bottles, bags and travel gear."),
    ("cat_05", "Home & Living", None, "Bedding, storage and home fragrance."),
    ("cat_06", "Desk Lamps", "cat_01", "Task and accent lamps for desks and bedside tables."),
    ("cat_07", "Floor & Ceiling Lamps", "cat_01", "Floor lamps, torchieres and pendant lights."),
    ("cat_08", "Smart Lighting", "cat_01", "App-controlled bulbs, strips and plugs."),
    ("cat_09", "Small Appliances", "cat_02", "Countertop appliances."),
    ("cat_10", "Cookware", "cat_02", "Pots, pans and cookware sets."),
    ("cat_11", "Kitchen Tools", "cat_02", "Knives, boards and utensils."),
    ("cat_12", "Desks & Chairs", "cat_03", "Desks, standing desks and seating."),
    ("cat_13", "Desk Accessories", "cat_03", "Organizers, stands and cable management."),
    ("cat_14", "Stationery", "cat_03", "Notebooks, pens and paper goods."),
    ("cat_15", "Drinkware", "cat_04", "Mugs, tumblers and bottles."),
    ("cat_16", "Bags & Backpacks", "cat_04", "Backpacks, totes and laptop bags."),
    ("cat_17", "Travel Accessories", "cat_04", "Small gear for trips."),
    ("cat_18", "Bedding & Throws", "cat_05", "Sheets, duvets, pillows and blankets."),
    ("cat_19", "Storage & Organization", "cat_05", "Baskets, shelves and storage furniture."),
    ("cat_20", "Candles & Fragrance", "cat_05", "Candles, diffusers and accessories."),
]

# Variant spec: "Label[=price_cents][@CODE][~status]". The SKU is "<stem>-<CODE>".
# (stem, name, category_id, base_price_cents, description, variants)
CATALOG = [
    # ---- Desk Lamps
    ("DLM-AUR", "Aurora Desk Lamp", "cat_06", 5999, "Dimmable LED desk lamp with a weighted base, three colour temperatures and a USB-C charging port.",
     ["Matte Black@BLK", "Warm White@WHT", "Brushed Brass@BRS", "Warm White (2024 model)=5499@WHT-V1~discontinued", "Sage Green@SGE~draft"]),
    ("DLM-AUM", "Aurora Mini Desk Lamp", "cat_06", 3999, "Compact version of the Aurora lamp for small desks and bedside tables; dimmable, USB powered.",
     ["Matte Black@BLK", "Warm White@WHT"]),
    ("DLM-PIX", "Pixie Clip Lamp", "cat_06", 2499, "Rechargeable clip-on reading lamp with a flexible neck and three brightness levels.",
     ["Black@BLK", "White@WHT", "Mint@MNT"]),
    ("DLM-HAL", "Halo Architect Lamp", "cat_06", 8900, "Swing-arm architect lamp with a clamp mount and a glare-free ring light.", ["Black", "Silver"]),
    ("DLM-EMB", "Ember Banker's Lamp", "cat_06", 7400, "Classic banker's lamp with a glass shade and pull-chain switch.", ["Green", "Amber~discontinued"]),
    ("DLM-LUM", "Lumen LED Task Light", "cat_06", 4500, "Slim LED task light with touch dimming and a memory function.", ["White", "Graphite"]),
    # ---- Floor & Ceiling Lamps
    ("FLM-ARC", "Arc Floor Lamp", "cat_07", 15900, "Arched floor lamp with a marble base and a linen drum shade.", ["Black", "Brass"]),
    ("FLM-TRI", "Tripod Floor Lamp", "cat_07", 12900, "Solid-wood tripod floor lamp with a cotton shade.", ["Oak", "Walnut"]),
    ("FLM-DOM", "Dome Pendant Light", "cat_07", 9900, "Spun-metal dome pendant with an adjustable cord.", ["Black", "White", "Copper~discontinued"]),
    ("FLM-LIN", "Linea Torchiere", "cat_07", 11900, "Slim LED torchiere with a foot dimmer.", ["Black", "Nickel"]),
    # ---- Smart Lighting
    ("SML-GLO", "Glow Smart Bulb", "cat_08", 1599, "Colour-changing Wi-Fi bulb that works with voice assistants.", ["Single=1599@1PK", "2-Pack=2899@2PK", "4-Pack=4999@4PK"]),
    ("SML-STR", "Strand LED Light Strip", "cat_08", 2499, "Adhesive LED strip with app control and music sync.", ["2 m=2499@2M", "5 m=3999@5M"]),
    ("SML-NOV", "Nova Smart Plug", "cat_08", 1499, "Compact smart plug with energy monitoring and schedules.", ["Single=1499@1PK", "2-Pack=2499@2PK"]),
    ("SML-DSK", "Dusk Motion Night Light", "cat_08", 1899, "Rechargeable night light that switches on with motion.", ["White", "Warm Grey@WGR"]),
    # ---- Small Appliances
    ("APL-VTX", "Vortex Blender", "cat_09", 12900, "1200 W countertop blender with a 64 oz jar and five preset programs.",
     ["Black@BLK", "Silver@SLV", "Red@RED"]),
    ("APL-VTM", "Vortex Mini Blender", "cat_09", 6900, "Personal 600 W blender with two 20 oz travel cups.", ["Black@BLK", "Red@RED"]),
    ("APL-JUN", "Juno Stand Mixer", "cat_09", 54900, "5.5 qt tilt-head stand mixer with ten speeds, a dough hook, a flat beater and a wire whip.",
     ["Sage@SGE", "Cream@CRM", "Black@BLK"]),
    ("APL-ATL", "Atlas Espresso Machine", "cat_09", 64900, "Semi-automatic espresso machine with a built-in steam wand and pressure gauge.", ["Steel", "Black"]),
    ("APL-BRZ", "Breeze Electric Kettle", "cat_09", 5900, "1.7 L gooseneck kettle with variable temperature control.", ["White", "Black", "Steel"]),
    ("APL-TST", "Crisp Two-Slice Toaster", "cat_09", 4900, "Wide-slot toaster with seven browning levels and a bagel mode.", ["Cream~discontinued", "Black"]),
    ("APL-SLW", "Hearth Slow Cooker", "cat_09", 6900, "Programmable slow cooker with a ceramic insert and a keep-warm mode.", ["4 qt=6900@4QT", "6 qt=8900@6QT"]),
    ("APL-GRN", "Burr Coffee Grinder", "cat_09", 9900, "Conical burr grinder with 40 grind settings.", ["Black", "Steel"]),
    # ---- Cookware
    ("CKW-FRG", "Forge Cast Iron Dutch Oven", "cat_10", 28900, "Enamelled 5.5 qt cast iron dutch oven, oven safe to 500 F.", ["Red", "Blue", "Black"]),
    ("CKW-SKL", "Forge Cast Iron Skillet", "cat_10", 4900, "Pre-seasoned cast iron skillet with a helper handle.", ["10 in=4900@10", "12 in=6400@12"]),
    ("CKW-NST", "Glide Nonstick Frying Pan", "cat_10", 3400, "Ceramic nonstick frying pan, induction compatible.", ["8 in=3400@08", "10 in=4200@10", "12 in=4900@12"]),
    ("CKW-STK", "Harbor Stock Pot", "cat_10", 7900, "Tri-ply stainless stock pot with a glass lid.", ["8 qt=7900@8QT", "12 qt=9900@12Q"]),
    ("CKW-SAU", "Harbor Saucepan", "cat_10", 4400, "Tri-ply stainless saucepan with a pouring rim.", ["2 qt=4400@2QT", "3 qt=5200@3QT"]),
    ("CKW-SET", "Harbor 10-Piece Cookware Set", "cat_10", 55900, "Complete tri-ply stainless cookware set: two frying pans, two saucepans, a saute pan and a stock pot with lids.", ["Stainless Steel@STL"]),
    # ---- Kitchen Tools
    ("KTL-KNF", "Edge Chef's Knife", "cat_11", 5900, "Forged high-carbon steel chef's knife with a full tang.", ["6 in=5900@6IN", "8 in=7400@8IN"]),
    ("KTL-BRD", "Grain Cutting Board", "cat_11", 2900, "End-grain maple cutting board with a juice groove.", ["Small=2900@SM", "Large=4400@LG"]),
    ("KTL-UTN", "Stir Silicone Utensil Set", "cat_11", 2600, "Five heat-resistant silicone utensils with a holder.", ["Grey", "Red", "Navy~discontinued"]),
    ("KTL-SCL", "Tare Kitchen Scale", "cat_11", 2200, "Digital kitchen scale, 1 g precision, up to 5 kg.", ["Black", "White"]),
    ("KTL-MSR", "Level Measuring Cup Set", "cat_11", 1900, "Stainless measuring cups and spoons, nine pieces.", ["Steel"]),
    ("KTL-PPR", "Twist Pepper Mill", "cat_11", 3200, "Ceramic-burr pepper mill with adjustable coarseness.", ["Oak", "Black"]),
    # ---- Desks & Chairs
    ("DSK-RIS", "Rise Standing Desk", "cat_12", 44900, "Electric height-adjustable standing desk with a bamboo top, dual motors and four memory presets.",
     ["48 in=44900@48", "60 in=49900@60", "72 in=56900@72"]),
    ("DSK-SUM", "Summit Ergonomic Chair", "cat_12", 38900, "Mesh-back ergonomic chair with adjustable lumbar support and 4D armrests.", ["Black", "Grey"]),
    ("DSK-PRC", "Perch Drafting Stool", "cat_12", 16900, "Height-adjustable drafting stool with a foot ring.", ["Black", "Blue"]),
    ("DSK-WRT", "Scribe Writing Desk", "cat_12", 32900, "Solid-wood writing desk with two drawers.", ["Oak", "Walnut"]),
    ("DSK-CMP", "Compact Laptop Desk", "cat_12", 14900, "Space-saving laptop desk with a cable shelf.", ["White", "Oak"]),
    ("DSK-EXE", "Summit Executive Chair", "cat_12", 62900, "High-back executive chair in full-grain leather with a synchro-tilt mechanism.", ["Black Leather@BLK", "Brown Leather@BRN"]),
    # ---- Desk Accessories
    ("ACC-TDY", "Tidy Cable Tray", "cat_13", 2400, "Under-desk steel cable tray, screws included.", ["Black@BLK", "White@WHT"]),
    ("ACC-FLT", "Felt Desk Mat", "cat_13", 3400, "Wool-blend felt desk mat, 31 x 12 in, with a non-slip backing.", ["Grey@GRY", "Charcoal@CHR", "Moss@MOS"]),
    ("ACC-FLX", "Felt Desk Mat XL", "cat_13", 4900, "Extra-large wool-blend felt desk mat, 47 x 16 in, with a non-slip backing.", ["Grey@GRY", "Moss@MOS"]),
    ("ACC-ORG", "Orbit Desk Organizer", "cat_13", 3900, "Rotating wooden desk organizer with five compartments.", ["Oak@OAK", "Walnut@WAL"]),
    ("ACC-PVT", "Pivot Monitor Arm", "cat_13", 8900, "Gas-spring monitor arm with a clamp mount, for screens up to 32 in.", ["Single=8900@SGL", "Dual=13900@DUO"]),
    ("ACC-LFT", "Lift Laptop Stand", "cat_13", 4900, "Aluminium laptop stand with adjustable height.", ["Silver", "Space Grey@SPG"]),
    ("ACC-DCK", "Dock Headphone Stand", "cat_13", 2900, "Weighted headphone stand with a cable hook.", ["Black", "Walnut"]),
    ("ACC-RST", "Cloud Wrist Rest", "cat_13", 1900, "Memory-foam keyboard wrist rest.", ["Black", "Grey"]),
    ("ACC-MNT", "Plinth Monitor Riser", "cat_13", 5400, "Wooden monitor riser with a storage slot.", ["Oak", "Black"]),
    ("ACC-CLP", "Snap Cable Clips", "cat_13", 900, "Self-adhesive silicone cable clips.", ["6-Pack=900@6PK", "12-Pack=1500@12P"]),
    # ---- Stationery
    ("STN-NTB", "Ledger Hardcover Notebook", "cat_14", 1800, "A5 dotted notebook, 192 pages of 100 gsm paper.", ["Black", "Navy", "Forest~discontinued"]),
    ("STN-PEN", "Glide Gel Pen Set", "cat_14", 1200, "Set of six 0.5 mm gel pens.", ["Black Ink@BKI", "Blue Ink@BLI", "Assorted@AST"]),
    ("STN-PLN", "Compass Weekly Planner", "cat_14", 2400, "Undated weekly planner with monthly overviews.", ["Black", "Tan"]),
    ("STN-FLD", "Stack File Folder Set", "cat_14", 1400, "Twelve recycled-card file folders.", ["Kraft", "Pastel"]),
    ("STN-STK", "Tack Sticky Notes", "cat_14", 700, "Pack of eight sticky-note pads.", ["Yellow", "Neon Mix@NEO"]),
    ("STN-MRK", "Bold Dry-Erase Markers", "cat_14", 900, "Low-odour dry-erase markers with a chisel tip.", ["4-Pack=900@4PK", "8-Pack=1600@8PK"]),
    # ---- Drinkware
    ("DRK-CMP", "Camp Enamel Mug", "cat_15", 1950, "12 oz enamel-coated steel mug with a rolled rim.", ["Navy@NVY", "Cream@CRM", "Red@RED"]),
    ("DRK-ROM", "Roam Travel Tumbler", "cat_15", 2400, "Double-wall stainless steel tumbler, 12 oz, with a leak-proof slide lid. Keeps drinks hot for 6 hours.",
     ["Black@BLK", "White@WHT", "Blush@BLS", "Olive=2200@OLV~discontinued"]),
    ("DRK-RMX", "Roam Travel Tumbler XL", "cat_15", 2900, "Double-wall stainless steel tumbler, 20 oz, with a leak-proof slide lid and a carry loop.", ["Black@BLK", "White@WHT"]),
    ("DRK-ALP", "Alpine Insulated Bottle", "cat_15", 2800, "Vacuum-insulated steel bottle with a wide mouth.", ["18 oz=2800@18", "24 oz=3400@24", "32 oz=3900@32~draft"]),
    ("DRK-GLS", "Clear Glass Water Bottle", "cat_15", 2200, "Borosilicate glass bottle with a silicone sleeve.", ["Clear@CLR", "Smoke@SMK"]),
    ("DRK-ESP", "Demi Espresso Cup Set", "cat_15", 3200, "Set of four stoneware espresso cups with saucers.", ["White", "Speckled"]),
    ("DRK-STN", "Stoneware Coffee Mug", "cat_15", 1600, "Hand-glazed 14 oz stoneware mug.", ["Sand", "Slate", "Rust"]),
    ("DRK-PCH", "Pour Glass Carafe", "cat_15", 2700, "Heat-resistant glass carafe with a cork stopper.", ["1 L@1L"]),
    # ---- Bags & Backpacks
    ("BAG-TRK", "Trek Commuter Backpack", "cat_16", 8900, "Water-resistant 22 L backpack with a padded laptop sleeve.", ["Black", "Olive", "Navy~draft"]),
    ("BAG-MSG", "Courier Messenger Bag", "cat_16", 7400, "Waxed-canvas messenger bag for laptops up to 15 in.", ["Black", "Tan"]),
    ("BAG-TOT", "Market Canvas Tote", "cat_16", 2400, "Heavy cotton canvas tote with an inner pocket.", ["Natural", "Black", "Stripe~discontinued"]),
    ("BAG-DFL", "Weekender Duffel", "cat_16", 11900, "Carry-on sized duffel with a shoe compartment.", ["Charcoal", "Navy"]),
    ("BAG-SLV", "Sleeve Laptop Case", "cat_16", 2900, "Padded neoprene laptop sleeve.", ["13 in=2900@13", "15 in=3400@15"]),
    ("BAG-SLG", "Dash Sling Bag", "cat_16", 4900, "Compact cross-body sling with a hidden pocket.", ["Black", "Sand"]),
    # ---- Travel Accessories
    ("TRV-PLW", "Nod Travel Pillow", "cat_17", 2900, "Memory-foam neck pillow with a washable cover.", ["Grey", "Navy"]),
    ("TRV-ADP", "Globe Travel Adapter", "cat_17", 3400, "Universal adapter with two USB-C ports.", ["Universal@UNI"]),
    ("TRV-ORG", "Pack Packing Cubes", "cat_17", 2600, "Lightweight zip packing cubes.", ["3-Set=2600@3ST", "6-Set=3900@6ST"]),
    ("TRV-TAG", "Mark Luggage Tag", "cat_17", 1100, "Leather luggage tag with a privacy flap.", ["Black", "Red~discontinued", "Tan"]),
    ("TRV-KIT", "Dopp Toiletry Bag", "cat_17", 3200, "Water-resistant toiletry bag with a hanging hook.", ["Black", "Olive"]),
    ("TRV-LCK", "Latch TSA Lock", "cat_17", 1500, "Combination luggage locks accepted by the TSA.", ["2-Pack@2PK"]),
    # ---- Bedding & Throws
    ("BED-LNN", "Linen Sheet Set", "cat_18", 14900, "Stone-washed linen sheet set: fitted sheet, flat sheet and two pillowcases.",
     ["Queen White=14900@QWH", "Queen Sand=14900@QSD", "King White=17900@KWH", "King Sand=17900@KSD"]),
    ("BED-THR", "Knit Throw Blanket", "cat_18", 6900, "Chunky cotton knit throw, 50 x 60 in.", ["Oatmeal", "Charcoal", "Rust~draft"]),
    ("BED-PLW", "Loft Down Pillow", "cat_18", 5900, "Medium-firm down pillow with a cotton sateen shell.", ["Standard=5900@STD", "King=7400@KNG"]),
    ("BED-DVT", "Cloud Duvet Insert", "cat_18", 18900, "All-season down-alternative duvet insert.", ["Queen=18900@QN", "King=21900@KG"]),
    ("BED-QLT", "Meadow Quilt", "cat_18", 16900, "Hand-stitched cotton quilt with a botanical print.", ["Queen=16900@QN", "King=19900@KG"]),
    # ---- Storage & Organization
    ("STO-BSK", "Woven Storage Basket", "cat_19", 2400, "Hand-woven seagrass basket with handles.", ["Small=2400@SM", "Medium=3400@MD", "Large=4400@LG"]),
    ("STO-SHF", "Ladder Bookshelf", "cat_19", 13900, "Five-tier leaning ladder bookshelf.", ["Oak", "Black"]),
    ("STO-BIN", "Stack Storage Bin", "cat_19", 2900, "Stackable storage bins with lids, set of two.", ["Clear@CLR", "Grey@GRY"]),
    ("STO-HKS", "Peg Wall Hooks", "cat_19", 2200, "Set of five solid metal wall hooks.", ["Brass", "Black"]),
    ("STO-RCK", "Entry Shoe Rack", "cat_19", 4900, "Bamboo shoe rack for the entryway.", ["2-Tier=4900@2T", "3-Tier=6400@3T"]),
    ("STO-CAB", "Harbor Storage Cabinet", "cat_19", 52900, "Solid-wood storage cabinet with adjustable shelves and soft-close doors.", ["White", "Oak"]),
    # ---- Candles & Fragrance
    ("CND-SOY", "Hearthside Soy Candle", "cat_20", 2400, "Hand-poured 8 oz soy candle, 45 hour burn time.", ["Cedar", "Fig", "Sea Salt@SEA", "Lavender~discontinued"]),
    ("CND-DIF", "Still Reed Diffuser", "cat_20", 3400, "Reed diffuser with natural rattan reeds, 100 ml.", ["Bergamot", "Sandalwood"]),
    ("CND-TPR", "Taper Candle Set", "cat_20", 1800, "Set of six dripless taper candles.", ["Ivory", "Black"]),
    ("CND-WAX", "Melt Wax Warmer", "cat_20", 2900, "Ceramic electric wax warmer with a timer.", ["White", "Stone"]),
    ("CND-MTC", "Strike Match Cloche", "cat_20", 1400, "Glass cloche with 120 safety matches and a striker.", ["Amber"]),
]

VARIANT_CODES = {
    "Black": "BLK", "White": "WHT", "Grey": "GRY", "Silver": "SLV", "Navy": "NVY", "Red": "RED", "Blue": "BLU", "Green": "GRN",
    "Cream": "CRM", "Oak": "OAK", "Walnut": "WAL", "Steel": "STL", "Brass": "BRS", "Olive": "OLV", "Tan": "TAN", "Charcoal": "CHR",
}

# Model lines reserved for hand-written fixtures (see module docstring).
FIXTURE_STEMS = (
    "DLM-AUR", "DLM-AUM", "DLM-PIX", "APL-VTX", "APL-VTM", "APL-JUN", "DSK-RIS", "ACC-TDY", "ACC-FLT", "ACC-FLX",
    "ACC-ORG", "ACC-PVT", "DRK-CMP", "DRK-ROM", "DRK-RMX",
)
FIXTURE_PRODUCT_MAX_BULK_AGE_DAYS = 15.0
NEW_ARRIVAL_STEMS = ("SML-DSK", "KTL-PPR", "BAG-SLG", "CND-WAX")

# Old price = current price + delta, valid until `days` days before the start time.
PRICE_CHANGES = {
    "DRK-CMP": (-150, 12.0),
    "APL-BRZ": (-500, 40.0),
    "BAG-TRK": (-500, 25.0),
    "CKW-NST": (300, 55.0),
    "STN-NTB": (-200, 80.0),
    "BED-THR": (1000, 18.0),
}
# Days before the start time at which a discontinued / draft fixture product last changed.
PRODUCT_AGE_OVERRIDES = {"DLM-AUR-WHT-V1": 95.0, "DRK-ROM-OLV": 40.0, "DLM-AUR-SGE": 6.0}

# Exact sellable stock (on hand minus reserved) of every fixture product.
FIXTURE_AVAILABLE = {
    "DLM-AUR-BLK": 34, "DLM-AUR-WHT": 2, "DLM-AUR-BRS": 0, "DLM-AUR-WHT-V1": 6, "DLM-AUR-SGE": 0,
    "DLM-AUM-BLK": 21, "DLM-AUM-WHT": 14,
    "DLM-PIX-BLK": 15, "DLM-PIX-WHT": 9, "DLM-PIX-MNT": 12,
    "APL-VTX-BLK": 11, "APL-VTX-SLV": 7, "APL-VTX-RED": 0,
    "APL-VTM-BLK": 9, "APL-VTM-RED": 6,
    "APL-JUN-SGE": 4, "APL-JUN-CRM": 3, "APL-JUN-BLK": 6,
    "DSK-RIS-48": 5, "DSK-RIS-60": 8, "DSK-RIS-72": 2,
    "ACC-TDY-BLK": 40, "ACC-TDY-WHT": 18,
    "ACC-FLT-GRY": 22, "ACC-FLT-CHR": 9, "ACC-FLT-MOS": 14,
    "ACC-FLX-GRY": 12, "ACC-FLX-MOS": 7,
    "ACC-ORG-OAK": 13, "ACC-ORG-WAL": 10,
    "ACC-PVT-SGL": 16, "ACC-PVT-DUO": 5,
    "DRK-CMP-NVY": 25, "DRK-CMP-CRM": 30, "DRK-CMP-RED": 0,
    "DRK-ROM-BLK": 44, "DRK-ROM-WHT": 3, "DRK-ROM-BLS": 17, "DRK-ROM-OLV": 2,
    "DRK-RMX-BLK": 19, "DRK-RMX-WHT": 8,
}

# --------------------------------------------------------------------------- customers
# number -> (name, email, segment, [(label, line1, line2, city, state, postal_code), ...]); first address is the default.
FIXTURE_CUSTOMERS = {
    9: ("Gloria Mendez-Ortiz", "gloria.mendezortiz@postbox.example", "retail", [("Home", "2714 Blanco Road", None, "San Antonio", "TX", "78212")]),
    12: ("Gloria Mendez", "gloria.mendez@mailbox.example", "retail", [("Home", "905 East Speedway Boulevard", "Apt 14", "Tucson", "AZ", "85719")]),
    19: ("Marcus Bellamy", "marcus.bellamy@mailbox.example", "retail", [("Home", "388 Neil Avenue", None, "Columbus", "OH", "43215")]),
    23: ("Marcus Bell", "marcus.bell@mailbox.example", "retail", [
        ("Home", "1521 North Wells Street", "Unit 3F", "Chicago", "IL", "60610"),
        ("Office", "200 West Adams Street", "Floor 9", "Chicago", "IL", "60606"),
    ]),
    42: ("Katherine Marsh", "katherine.marsh@postbox.example", "retail", [
        ("Home", "77 Congress Street", "Apt 4", "Portland", "ME", "04101"),
        ("Work", "12 Commercial Wharf", None, "Portland", "ME", "04101"),
    ]),
    51: ("Aisha Rahmani", "aisha.rahmani@inbox.example", "retail", [("Home", "6120 Schaefer Road", None, "Dearborn", "MI", "48126")]),
    55: ("Hanna Lindqvist", "hanna.lindqvist@postbox.example", "retail", [("Home", "3340 Hennepin Avenue", "Apt 5", "Minneapolis", "MN", "55408")]),
    58: ("Aisha Rahman", "aisha.rahman@inbox.example", "retail", [("Home", "77 Hudson Street", "Apt 2204", "Jersey City", "NJ", "07302")]),
    61: ("Daniela Okoye", "daniela.okoye@postbox.example", "retail", [("Home", "4402 Montrose Boulevard", None, "Houston", "TX", "77006")]),
    68: ("Daniel Okoye", "daniel.okoye@postbox.example", "retail", [
        ("Home", "1640 Wazee Street", "Unit 5", "Denver", "CO", "80202"),
        ("Office", "999 18th Street", "Floor 12", "Denver", "CO", "80202"),
    ]),
    72: ("Yelena Sokolova", "yelena.sokolova@mailbox.example", "retail", [("Home", "2411 North 30th Street", None, "Tacoma", "WA", "98407")]),
    77: ("Elena Sokolova", "elena.sokolova@mailbox.example", "retail", [
        ("Home", "5218 Ballard Avenue NW", "Apt 301", "Seattle", "WA", "98107"),
        ("Studio", "1400 Western Avenue", None, "Seattle", "WA", "98101"),
    ]),
    91: ("Anna Lindqvist", "anna.lindqvist@postbox.example", "retail", [("Home", "1877 Grand Avenue", None, "Saint Paul", "MN", "55105")]),
    98: ("Tomasz Herrera", "tomasz.herrera@inbox.example", "retail", [("Home", "3105 Central Avenue NE", None, "Albuquerque", "NM", "87106")]),
    104: ("Tomas Herrera", "tomas.herrera@inbox.example", "retail", [("Home", "742 Canyon Road", None, "Santa Fe", "NM", "87501")]),
    113: ("Katherine Marshall", "k.marshall@inbox.example", "retail", [("Home", "5300 Burnet Road", "Apt 118", "Austin", "TX", "78756")]),
    155: ("Johanna Lindqvist", "johanna.lindqvist@inbox.example", "retail", [("Home", "2209 East Superior Street", None, "Duluth", "MN", "55812")]),
    160: ("Peter Vandenbergh", "peter.vandenbergh@mailbox.example", "retail", [("Home", "815 Cherry Street SE", None, "Grand Rapids", "MI", "49506")]),
    166: ("Peter Vandenberg", "peter.vandenberg@mailbox.example", "retail", [("Home", "264 College Avenue", None, "Holland", "MI", "49423")]),
    187: ("Katherine Marsh", "katherine.marsh@mailbox.example", "retail", [
        ("Home", "418 Alder Street", "Apt 2B", "Portland", "OR", "97205"),
        ("Work", "2200 NW Front Avenue", "Suite 310", "Portland", "OR", "97209"),
    ]),
    199: ("Victor Almeida", "victor.almeida@postbox.example", "retail", [
        ("Home", "61 Hope Street", None, "Providence", "RI", "02906"),
        ("Work", "10 Dorrance Street", "Suite 700", "Providence", "RI", "02903"),
    ]),
    240: ("Fenwick Design Studio", "orders@fenwickdesign.example", "wholesale", [
        ("Studio", "155 Water Street", "Floor 4", "Brooklyn", "NY", "11201"),
        ("Warehouse", "68 Jay Street", "Unit 12", "Brooklyn", "NY", "11201"),
    ]),
}
CUSTOMER_COUNT = 250
WHOLESALE_NUMBERS = (5, 22, 39, 56, 73, 90, 107, 124, 141, 158, 175, 192, 209, 226, 243)
BUSINESS_NAMES = [
    "Larkspur Coffee Roasters", "Bright Path Yoga Studio", "Copperline Architects", "Tidewater Coworking", "Northfield Dental Group",
    "Juniper and Vine Florals", "Slate Street Books", "Harborlight Hotel", "Maple and Main Bakery", "Second Story Interiors",
    "Riverbend Veterinary Clinic", "Blue Heron Kayak Tours", "Pine Ridge Montessori", "Ironwood Fitness Club", "Quill and Press Print Shop",
]

# Bulk name pools. No entry may contain a fixture name token (gloria, mendez, marcus, bell, katherine, marsh,
# aisha, rahman, daniel, okoye, elena, sokolov, anna, lindqvist, tomas, herrera, peter, vandenberg, victor, almeida).
FIRST_NAMES = [
    "Olivia", "Liam", "Emma", "Noah", "Ava", "Ethan", "Sophia", "Mason", "Mia", "Lucas", "Amelia", "Logan", "Harper", "Elijah",
    "Evelyn", "Aiden", "Abigail", "Carter", "Emily", "Grayson", "Ella", "Jackson", "Scarlett", "Sebastian", "Grace", "Mateo",
    "Chloe", "Owen", "Lily", "Wyatt", "Nora", "Caleb", "Zoey", "Henry", "Riley", "Leo", "Layla", "Julian", "Aria", "Isaac",
    "Penelope", "Levi", "Camila", "Nathan", "Stella", "Hunter", "Hazel", "Eli", "Miles", "Violet", "Adrian", "Naomi", "Jonah",
    "Ruby", "Felix", "Ivy", "Oscar", "Alice", "Theo", "Clara", "Hugo", "Maya", "Silas", "Rohan", "Priya", "Mei", "Kenji", "Yusuf",
    "Fatima", "Omar", "Leila", "Andre", "Simone", "Diego", "Lucia", "Rafael", "Ines", "Sven", "Ingrid", "Nadia", "Tariq", "Chidi",
    "Amara", "Kofi", "Zainab", "Hiro", "Sakura", "Anya",
]
LAST_NAMES = [
    "Anderson", "Baker", "Chen", "Clark", "Collins", "Cooper", "Cruz", "Davies", "Diaz", "Edwards", "Evans", "Fischer", "Flores",
    "Foster", "Garcia", "Gomez", "Gray", "Green", "Gupta", "Hall", "Harris", "Hayes", "Hill", "Hoffman", "Howard", "Hughes", "Ito",
    "James", "Jensen", "Johnson", "Jones", "Kaur", "Kelly", "Kim", "King", "Kowalski", "Lee", "Lewis", "Long", "Lopez", "Martin",
    "Martinez", "Meyer", "Miller", "Moore", "Morgan", "Morris", "Murphy", "Nakamura", "Nelson", "Nguyen", "Novak", "O'Brien",
    "Olsen", "Ortiz", "Owens", "Parker", "Patel", "Perez", "Petrov", "Phillips", "Powell", "Price", "Ramirez", "Reed", "Reyes",
    "Richardson", "Rivera", "Roberts", "Robinson", "Rogers", "Ross", "Russo", "Sanchez", "Sato", "Schmidt", "Scott", "Shah",
    "Silva", "Singh", "Smith", "Stewart", "Suzuki", "Taylor", "Thompson", "Torres", "Turner", "Walker", "Wang", "Ward", "Watson",
    "White", "Williams", "Wilson", "Wood", "Wright", "Yamamoto", "Young", "Zhang",
]
EMAIL_DOMAINS = ["mailbox.example", "postbox.example", "inbox.example", "fastmail.example", "webmail.example"]
CITIES = [
    ("Portland", "OR", "972"), ("Seattle", "WA", "981"), ("San Francisco", "CA", "941"), ("Los Angeles", "CA", "900"),
    ("San Diego", "CA", "921"), ("Sacramento", "CA", "958"), ("Phoenix", "AZ", "850"), ("Denver", "CO", "802"),
    ("Boulder", "CO", "803"), ("Salt Lake City", "UT", "841"), ("Austin", "TX", "787"), ("Dallas", "TX", "752"),
    ("Houston", "TX", "770"), ("Kansas City", "MO", "641"), ("Minneapolis", "MN", "554"), ("Madison", "WI", "537"),
    ("Chicago", "IL", "606"), ("Detroit", "MI", "482"), ("Ann Arbor", "MI", "481"), ("Columbus", "OH", "432"),
    ("Cleveland", "OH", "441"), ("Pittsburgh", "PA", "152"), ("Philadelphia", "PA", "191"), ("Boston", "MA", "021"),
    ("Providence", "RI", "029"), ("Hartford", "CT", "061"), ("New York", "NY", "100"), ("Brooklyn", "NY", "112"),
    ("Buffalo", "NY", "142"), ("Baltimore", "MD", "212"), ("Washington", "DC", "200"), ("Richmond", "VA", "232"),
    ("Raleigh", "NC", "276"), ("Charlotte", "NC", "282"), ("Atlanta", "GA", "303"), ("Nashville", "TN", "372"),
    ("Miami", "FL", "331"), ("Tampa", "FL", "336"), ("New Orleans", "LA", "701"), ("Boise", "ID", "837"),
]
STREETS = [
    "Maple Street", "Oak Avenue", "Cedar Lane", "Elm Street", "Pine Road", "Birch Drive", "Walnut Street", "Willow Way",
    "Chestnut Avenue", "Spruce Court", "Hickory Lane", "Juniper Road", "Magnolia Boulevard", "Sycamore Street", "Poplar Avenue",
    "Aspen Court", "Laurel Lane", "Linden Street", "Hawthorne Avenue", "Dogwood Drive", "Lakeview Drive", "Hillcrest Road",
    "Riverside Drive", "Park Avenue", "Main Street", "Church Street", "Mill Road", "Station Road", "Orchard Lane", "Meadow Lane",
    "Sunset Boulevard", "Highland Avenue", "Franklin Street", "Jefferson Avenue", "Madison Street", "Lincoln Avenue",
    "Washington Street", "Grant Street", "Monroe Street", "Adams Street",
]
NOTE_TEMPLATES = [
    "Customer called to confirm the delivery address; no change needed.",
    "Customer asked for a delivery estimate; quoted the carrier's current ETA.",
    "Gift order: customer asked that no price slip is included in the parcel.",
    "Customer reported the parcel as late; opened a trace with the carrier.",
    "Customer asked whether the items could ship together; confirmed a single parcel.",
    "Left a voicemail about the order; waiting for the customer to call back.",
    "Customer requested a signature on delivery; passed on to the carrier.",
    "Customer asked for an invoice copy; sent by email.",
    "Customer asked about the return policy; explained the 30-day window.",
    "Warehouse confirmed the item was double-boxed as requested.",
]
PAYMENT_FAILURES = ["card_declined", "insufficient_funds", "expired_card"]


# --------------------------------------------------------------------------- helpers
def _variant_code(label: str) -> str:
    if label in VARIANT_CODES:
        return VARIANT_CODES[label]
    return re.sub(r"[^A-Za-z0-9]", "", label).upper()[:3]


def _parse_variant(spec: str, base_price: int) -> dict:
    status = "active"
    if "~" in spec:
        spec, status = spec.split("~", 1)
    code = None
    if "@" in spec:
        spec, code = spec.split("@", 1)
    price = base_price
    if "=" in spec:
        spec, raw = spec.split("=", 1)
        price = int(raw)
    label = spec.strip()
    return {"label": label, "code": code or _variant_code(label), "price": price, "status": status}


def _pick(rng, weighted):
    total = sum(weight for _value, weight in weighted)
    roll = rng.uniform(0, total)
    acc = 0.0
    for value, weight in weighted:
        acc += weight
        if roll <= acc:
            return value
    return weighted[-1][0]


def _clean(row: dict) -> dict:
    return {key: value for key, value in row.items() if not key.startswith("_")}


def shipping_fee(method: str, subtotal_cents: int) -> int:
    if method == "standard" and subtotal_cents >= FREE_SHIPPING_SUBTOTAL_CENTS:
        return 0
    return SHIPPING_FEES[method]


def nominal_age_days(number: int) -> float:
    """Age of order ``number`` in days: the store grows, so recent order numbers are packed closer together."""
    span = LAST_ORDER_NUMBER - FIRST_ORDER_NUMBER + 1
    return HISTORY_DAYS * ((LAST_ORDER_NUMBER - number + 0.5) / span) ** 1.6


# --------------------------------------------------------------------------- seed
def seed(db, rng, initial_time: datetime) -> None:  # noqa: C901 - linear data script
    cutoff = initial_time - timedelta(minutes=3)

    def ago(days: float = 0.0, hours: float = 0.0, minutes: float = 0.0) -> datetime:
        return initial_time - timedelta(seconds=int(round(days * 86400 + hours * 3600 + minutes * 60)))

    def plus(base: datetime, days: float = 0.0, hours: float = 0.0, minutes: float = 0.0) -> datetime:
        return base + timedelta(seconds=max(1, int(round(days * 86400 + hours * 3600 + minutes * 60))))

    def between(start: datetime, end: datetime, fraction: float) -> datetime:
        return start + timedelta(seconds=max(1, int((end - start).total_seconds() * fraction)))

    # ------------------------------------------------------------------ staff, categories
    db.insert_many(
        "staff",
        [
            {
                "id": sid, "name": name, "email": name.lower().replace(" ", ".") + "@fernhill.example", "role": role, "title": title,
                "team": team, "is_active": active, "created_at": to_iso(ago(days=980 - 55 * index)),
            }
            for index, (sid, name, role, title, team, active) in enumerate(STAFF)
        ],
    )
    db.insert_many("categories", [{"id": cid, "name": name, "parent_id": parent, "description": text} for cid, name, parent, text in CATEGORIES])

    # ------------------------------------------------------------------ products
    products: list[dict] = []
    product_by_sku: dict[str, dict] = {}
    for stem, name, category_id, base_price, description, variants in CATALOG:
        if stem in NEW_ARRIVAL_STEMS:
            model_created = ago(days=rng.uniform(9, 34))
        else:
            model_created = ago(days=rng.uniform(135, 420))
        for spec in variants:
            variant = _parse_variant(spec, base_price)
            sku = f"{stem}-{variant['code']}"
            if sku in product_by_sku:
                raise ValueError(f"duplicate SKU {sku}")
            created = model_created
            changed = None
            if sku in PRODUCT_AGE_OVERRIDES:
                changed = ago(days=PRODUCT_AGE_OVERRIDES[sku])
            elif variant["status"] == "discontinued":
                changed = ago(days=rng.uniform(22, 75))
            elif variant["status"] == "draft":
                changed = ago(days=rng.uniform(2, 9))
            if variant["status"] == "draft":
                created = changed
            price_change = None
            if stem in PRICE_CHANGES and variant["status"] == "active":
                delta, days = PRICE_CHANGES[stem]
                price_change = (variant["price"] + delta, ago(days=days))
                changed = price_change[1]
            row = {
                "id": f"prod_{len(products) + 1:04d}",
                "sku": sku,
                "name": name,
                "variant": variant["label"],
                "description": description,
                "category_id": category_id,
                "price_cents": variant["price"],
                "status": variant["status"],
                "created_at": to_iso(created),
                "updated_at": to_iso(changed or created),
                "_stem": stem,
                "_created": created,
                "_retired": changed if variant["status"] == "discontinued" else None,
                "_price_change": price_change,
            }
            products.append(row)
            product_by_sku[sku] = row
    db.insert_many("products", [_clean(row) for row in products])

    def price_at(sku: str, moment: datetime) -> int:
        product = product_by_sku[sku]
        change = product["_price_change"]
        if change is not None and moment < change[1]:
            return change[0]
        return product["price_cents"]

    # ------------------------------------------------------------------ customers and addresses
    customers: list[dict] = []
    addresses: list[dict] = []
    addresses_of: dict[str, list[dict]] = {}
    customer_created: dict[str, datetime] = {}
    used_names: dict[str, bool] = {}
    used_emails: dict[str, bool] = {email: True for _n, email, _s, _a in FIXTURE_CUSTOMERS.values()}
    business_names = list(BUSINESS_NAMES)

    def add_address(customer_id: str, recipient: str, label: str, line1: str, line2, city: str, state: str, postal: str, created: datetime) -> None:
        row = {
            "id": f"addr_{len(addresses) + 1:04d}", "customer_id": customer_id, "label": label, "recipient_name": recipient,
            "line1": line1, "line2": line2, "city": city, "state": state, "postal_code": postal, "country": "US",
            "is_default": 0 if addresses_of.get(customer_id) else 1, "created_at": to_iso(created), "updated_at": to_iso(created),
        }
        addresses.append(row)
        addresses_of.setdefault(customer_id, []).append(row)

    def random_address(customer_id: str, recipient: str, label: str, created: datetime, *, business: bool = False) -> None:
        city, state, prefix = rng.choice(CITIES)
        line1 = f"{rng.randint(11, 9899)} {rng.choice(STREETS)}"
        roll = rng.random()
        if business or label in ("Work", "Office"):
            line2 = f"Suite {rng.randint(1, 9)}{rng.choice(['00', '10', '20', '50'])}" if roll < 0.7 else None
        else:
            line2 = f"Apt {rng.randint(1, 40)}{rng.choice(['', 'A', 'B', 'C'])}" if roll < 0.3 else (f"Unit {rng.randint(1, 24)}" if roll < 0.4 else None)
        add_address(customer_id, recipient, label, line1, line2, city, state, f"{prefix}{rng.randint(1, 99):02d}", created)

    for number in range(1, CUSTOMER_COUNT + 1):
        customer_id = f"cust_{number:04d}"
        phone = f"+1-{rng.randint(201, 989)}-555-{rng.randint(100, 199):04d}"
        if number in FIXTURE_CUSTOMERS:
            name, email, segment, fixture_addresses = FIXTURE_CUSTOMERS[number]
            created = ago(days=rng.uniform(150, 400))
            customers.append({"id": customer_id, "name": name, "email": email, "phone": phone, "segment": segment, "created_at": to_iso(created)})
            for label, line1, line2, city, state, postal in fixture_addresses:
                add_address(customer_id, name, label, line1, line2, city, state, postal, created)
        elif number in WHOLESALE_NUMBERS:
            name = business_names.pop(0)
            slug = re.sub(r"[^a-z]", "", name.lower())[:18]
            email = f"{rng.choice(['orders', 'purchasing', 'office'])}@{slug}.example"
            created = ago(days=rng.uniform(140, 410))
            customers.append({"id": customer_id, "name": name, "email": email, "phone": phone, "segment": "wholesale", "created_at": to_iso(created)})
            random_address(customer_id, name, rng.choice(["Storefront", "Office"]), created, business=True)
            if rng.random() < 0.5:
                random_address(customer_id, name, "Warehouse", plus(created, days=rng.uniform(1, 60)), business=True)
        else:
            while True:
                name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                if name not in used_names:
                    used_names[name] = True
                    break
            first, last = name.lower().split(" ", 1)
            last = re.sub(r"[^a-z]", "", last)
            style = rng.random()
            local = f"{first}.{last}" if style < 0.6 else (f"{first[0]}{last}" if style < 0.8 else f"{first}{last}{rng.randint(2, 98)}")
            domain = rng.choice(EMAIL_DOMAINS)
            email = f"{local}@{domain}"
            while email in used_emails:
                email = f"{local}{rng.randint(2, 98)}@{domain}"
            used_emails[email] = True
            created = ago(days=rng.uniform(3, 118)) if rng.random() < 0.12 else ago(days=rng.uniform(125, 420))
            customers.append({"id": customer_id, "name": name, "email": email, "phone": phone, "segment": "retail", "created_at": to_iso(created)})
            random_address(customer_id, name, "Home", created)
            extra = _pick(rng, [(0, 32), (1, 50), (2, 18)])
            labels = ["Work", rng.choice(["Parents", "Cabin", "Partner"])]
            for label in labels[:extra]:
                random_address(customer_id, name, label, between(created, cutoff, rng.uniform(0.05, 0.6)))
        customer_created[customer_id] = created
    db.insert_many("customers", customers)
    db.insert_many("addresses", addresses)
    customer_by_id = {row["id"]: row for row in customers}
    fixture_customer_ids = {f"cust_{number:04d}": True for number in FIXTURE_CUSTOMERS}

    # ------------------------------------------------------------------ order building blocks
    orders: dict[int, dict] = {}
    order_times: dict[int, dict] = {}
    order_lines: dict[int, list[dict]] = {}
    payments: list[dict] = []
    refunds: list[dict] = []
    shipments: list[dict] = []
    notes: list[dict] = []
    audit: list[dict] = []
    used_tokens: dict[str, bool] = {}

    def token(prefix: str, alphabet: str, length: int) -> str:
        while True:
            value = prefix + "".join(rng.choice(alphabet) for _ in range(length))
            if value not in used_tokens:
                used_tokens[value] = True
                return value

    def add_audit(at: datetime, actor: str, action: str, entity_type: str, entity, *, order_no: int | None = None, old=None, new=None, note=None) -> None:
        audit.append({
            "actor_id": actor, "action": action, "entity_type": entity_type, "entity_id": None,
            "order_id": f"ORD-{order_no}" if order_no is not None else None,
            "old_value": None if old is None else str(old), "new_value": None if new is None else str(new), "note": note,
            "created_at": to_iso(at), "_at": at, "_entity": entity,
        })

    def make_order(number: int, customer_id: str, lines, *, status: str, created: datetime, method: str = "standard", channel: str = "web",
                   address: dict | None = None, paid=None, fulfilled=None, shipped=None, delivered=None, cancelled=None, returned=None,
                   cancel_reason: str | None = None) -> dict:
        if number in orders:
            raise ValueError(f"order number {number} used twice")
        order_id = f"ORD-{number}"
        ship_to = address or addresses_of[customer_id][0]
        items = []
        subtotal = 0
        for sku, quantity, unit_price in lines:
            unit = unit_price if unit_price is not None else price_at(sku, created)
            items.append({
                "id": None, "order_id": order_id, "product_id": product_by_sku[sku]["id"], "quantity": quantity,
                "unit_price_cents": unit, "line_total_cents": unit * quantity, "_sku": sku,
            })
            subtotal += unit * quantity
        shipping = shipping_fee(method, subtotal)
        stamps = [stamp for stamp in (created, paid, fulfilled, shipped, delivered, cancelled, returned) if stamp is not None]
        if any(later <= earlier for earlier, later in zip(stamps, stamps[1:], strict=False)) or stamps[-1] >= initial_time:
            raise ValueError(f"inconsistent timeline for {order_id}")
        order = {
            "id": order_id, "customer_id": customer_id, "status": status, "channel": channel, "currency": "USD",
            "subtotal_cents": subtotal, "shipping_cents": shipping, "total_cents": subtotal + shipping, "shipping_method": method,
            "shipping_address_id": ship_to["id"], "ship_name": ship_to["recipient_name"], "ship_line1": ship_to["line1"],
            "ship_line2": ship_to["line2"], "ship_city": ship_to["city"], "ship_state": ship_to["state"],
            "ship_postal_code": ship_to["postal_code"], "ship_country": ship_to["country"],
            "created_at": to_iso(created), "updated_at": to_iso(stamps[-1]),
            "paid_at": None if paid is None else to_iso(paid), "fulfilled_at": None if fulfilled is None else to_iso(fulfilled),
            "shipped_at": None if shipped is None else to_iso(shipped), "delivered_at": None if delivered is None else to_iso(delivered),
            "cancelled_at": None if cancelled is None else to_iso(cancelled), "returned_at": None if returned is None else to_iso(returned),
            "cancel_reason": cancel_reason,
        }
        orders[number] = order
        order_lines[number] = items
        order_times[number] = {
            "created": created, "paid": paid, "fulfilled": fulfilled, "shipped": shipped, "delivered": delivered,
            "cancelled": cancelled, "returned": returned,
        }
        return order

    def add_payment(number: int, method: str, status: str, *, amount: int | None = None, created: datetime | None = None, captured=None, voided=None,
                    failure_reason: str | None = None) -> dict:
        order = orders[number]
        made = created or order_times[number]["created"]
        row = {
            "id": None, "order_id": order["id"], "method": method, "status": status,
            "amount_cents": order["total_cents"] if amount is None else amount, "refunded_cents": 0,
            "reference": token("ch_", "0123456789abcdef", 16),
            "card_last4": f"{rng.randint(0, 9999):04d}" if method == "card" else None,
            "failure_reason": failure_reason, "created_at": to_iso(made),
            "captured_at": None if captured is None else to_iso(captured), "voided_at": None if voided is None else to_iso(voided),
            "_at": made, "_number": number,
        }
        payments.append(row)
        return row

    def add_refund(payment: dict, amount: int, reason: str, status: str, *, created: datetime, by: str, reviewer: str | None = None,
                   reviewed: datetime | None = None, item: dict | None = None, note: str | None = None) -> dict:
        if status == "processed":
            processed_at = reviewed or created
            payment["refunded_cents"] += amount
        else:
            processed_at = None
        if payment["refunded_cents"] > payment["amount_cents"] or payment["status"] != "captured":
            raise ValueError(f"bad refund on {payment['order_id']}")
        row = {
            "id": None, "payment_id": None, "order_id": payment["order_id"], "order_item_id": None, "amount_cents": amount,
            "reason": reason, "status": status, "note": note, "requested_by": by, "reviewed_by": reviewer,
            "created_at": to_iso(created), "processed_at": None if processed_at is None else to_iso(processed_at),
            "reviewed_at": None if reviewed is None else to_iso(reviewed), "_at": created, "_payment": payment, "_item": item,
        }
        refunds.append(row)
        needs_approval = reviewer is not None or status != "processed"
        add_audit(created, by, "refund.created", "refund", row, order_no=payment["_number"],
                  new="pending_approval" if needs_approval else "processed", note=f"{amount} cents, {reason}")
        if reviewer is not None and reviewed is not None:
            add_audit(reviewed, reviewer, "refund.approved" if status == "processed" else "refund.rejected", "refund", row,
                      order_no=payment["_number"], old="pending_approval", new=status)
        return row

    def add_shipment(number: int, carrier: str, status: str, *, created: datetime, updated: datetime | None = None, shipped=None, delivered=None) -> dict:
        order = orders[number]
        row = {
            "id": None, "order_id": order["id"], "carrier": carrier, "service": order["shipping_method"],
            "tracking_number": token(TRACKING_PREFIX[carrier], "0123456789ABCDEF", 14), "status": status,
            "created_at": to_iso(created), "updated_at": to_iso(updated or delivered or shipped or created),
            "shipped_at": None if shipped is None else to_iso(shipped), "delivered_at": None if delivered is None else to_iso(delivered),
            "_at": created,
        }
        shipments.append(row)
        return row

    def add_note(number: int, author: str, body: str, at: datetime) -> None:
        notes.append({"id": None, "order_id": f"ORD-{number}", "author_id": author, "body": body, "created_at": to_iso(at), "_at": at})

    def pick_carrier(method: str) -> str:
        if method == "standard":
            return _pick(rng, [("USPS", 45), ("UPS", 35), ("FedEx", 20)])
        if method == "express":
            return _pick(rng, [("UPS", 45), ("FedEx", 45), ("DHL", 10)])
        return _pick(rng, [("FedEx", 55), ("UPS", 35), ("DHL", 10)])

    def standard_flow(number: int, *, pay: str = "card", carrier: str | None = None, label: bool = True, shipment_status: str | None = None) -> dict:
        """Add the payment and shipment rows an ordinary order in this state would have. Returns the payment."""
        order = orders[number]
        times = order_times[number]
        status = order["status"]
        if status == "pending":
            payment = add_payment(number, pay, "authorized")
        elif status == "cancelled" and times["paid"] is None:
            payment = add_payment(number, pay, "voided", voided=times["cancelled"])
        else:
            payment = add_payment(number, pay, "captured", captured=times["paid"])
        chosen = carrier or pick_carrier(order["shipping_method"])
        if times["shipped"] is not None:
            label_at = between(times["fulfilled"], times["shipped"], 0.3)
            if status == "shipped":
                add_shipment(number, chosen, shipment_status or "in_transit", created=label_at, shipped=times["shipped"])
            elif times["delivered"] is not None:
                add_shipment(number, chosen, "delivered", created=label_at, shipped=times["shipped"], delivered=times["delivered"])
            else:  # sent back by the carrier before delivery
                add_shipment(number, chosen, "returned", created=label_at, shipped=times["shipped"], updated=times["returned"])
        elif times["fulfilled"] is not None and label:
            label_at = plus(times["fulfilled"], minutes=35)
            if status == "fulfilled" and label_at < cutoff:
                add_shipment(number, chosen, "label_created", created=label_at)
            elif status == "cancelled" and label_at < times["cancelled"]:
                add_shipment(number, chosen, "cancelled", created=label_at, updated=times["cancelled"])
        return payment

    def slot(number: int) -> datetime:
        return min(ago(days=nominal_age_days(number)), initial_time - timedelta(seconds=90))

    def cust(number: int) -> str:
        return f"cust_{number:04d}"

    def address_of(number: int, label: str) -> dict:
        for row in addresses_of[cust(number)]:
            if row["label"] == label:
                return row
        raise KeyError(label)

    def fixture(number: int, customer_number: int, lines, status: str, *, method: str = "standard", channel: str = "web", address_label: str | None = None,
                paid_h: float | None = None, fulfilled_h: float | None = None, shipped_h: float | None = None, delivered_h: float | None = None,
                cancelled_h: float | None = None, returned_h: float | None = None, cancel_reason: str | None = None) -> datetime:
        """Create a hand-written order; the ``*_h`` arguments are hours after the order was placed."""
        created = slot(number)

        def at(hours: float | None):
            return None if hours is None else plus(created, hours=hours)

        make_order(
            number, cust(customer_number), [(sku, quantity, unit) for sku, quantity, unit in lines], status=status, created=created, method=method,
            channel=channel, address=address_of(customer_number, address_label) if address_label else None, paid=at(paid_h),
            fulfilled=at(fulfilled_h), shipped=at(shipped_h), delivered=at(delivered_h), cancelled=at(cancelled_h), returned=at(returned_h),
            cancel_reason=cancel_reason,
        )
        return created

    # ------------------------------------------------------------------ fixture orders
    # Easy tasks: a shipped order to mark delivered, a pending order to cancel, a bank transfer to capture.
    fixture(10529, 12, [("ACC-ORG-WAL", 1, None), ("ACC-FLT-GRY", 1, None)], "shipped", paid_h=0.2, fulfilled_h=20, shipped_h=28)
    standard_flow(10529, carrier="UPS")
    fixture(10531, 9, [("ACC-ORG-OAK", 1, None), ("ACC-TDY-BLK", 2, None)], "shipped", paid_h=0.3, fulfilled_h=19, shipped_h=27)
    standard_flow(10531, carrier="FedEx")

    fixture(10584, 166, [("ACC-TDY-WHT", 2, None), ("DLM-PIX-MNT", 1, None)], "pending")
    standard_flow(10584)
    fixture(10581, 160, [("ACC-TDY-BLK", 1, None), ("DLM-PIX-WHT", 1, None)], "pending")
    standard_flow(10581)

    placed = fixture(10541, 58, [("DLM-PIX-BLK", 1, None), ("ACC-FLT-GRY", 1, None)], "pending")
    add_payment(10541, "card", "failed", failure_reason="card_declined")
    add_payment(10541, "bank_transfer", "authorized", created=plus(placed, minutes=14))
    fixture(10545, 51, [("ACC-DCK-BLK", 1, None), ("ACC-RST-GRY", 1, None)], "pending")
    standard_flow(10545, pay="bank_transfer")

    # Medium "ship to the work address": two customers called Katherine Marsh, both in a city called Portland.
    fixture(10172, 187, [("STN-NTB-BLK", 2, None), ("DRK-STN-SAN", 2, None)], "delivered", paid_h=0.2, fulfilled_h=22, shipped_h=31, delivered_h=120)
    standard_flow(10172, carrier="USPS")
    fixture(10527, 187, [("ACC-LFT-SLV", 1, None), ("ACC-CLP-6PK", 2, None)], "shipped", paid_h=0.1, fulfilled_h=22, shipped_h=30)
    standard_flow(10527, carrier="USPS")
    fixture(10572, 187, [("ACC-FLT-CHR", 1, None), ("ACC-ORG-OAK", 1, None)], "paid", paid_h=0.1)
    standard_flow(10572)
    fixture(10310, 42, [("CND-SOY-FIG", 2, None), ("STO-BSK-MD", 1, None)], "delivered", paid_h=0.3, fulfilled_h=18, shipped_h=26, delivered_h=110)
    standard_flow(10310, carrier="UPS")
    fixture(10567, 42, [("ACC-FLT-CHR", 1, None), ("ACC-ORG-WAL", 1, None)], "paid", paid_h=0.15)
    standard_flow(10567)
    fixture(10560, 113, [("ACC-LFT-SPG", 1, None), ("ACC-RST-BLK", 1, None)], "paid", paid_h=0.2)
    standard_flow(10560)

    # Medium "phone order": Daniel vs Daniela Okoye; a wholesale order holds three of the five Warm White lamps.
    fixture(10290, 68, [("DLM-PIX-WHT", 1, None), ("STN-PLN-BLK", 1, None)], "delivered", paid_h=0.2, fulfilled_h=20, shipped_h=29, delivered_h=118)
    standard_flow(10290, carrier="USPS")
    fixture(10511, 61, [("DLM-AUM-WHT", 1, None), ("ACC-FLX-MOS", 1, None)], "delivered", method="express", paid_h=0.2, fulfilled_h=8, shipped_h=14, delivered_h=77)
    standard_flow(10511, carrier="FedEx")
    fixture(10330, 240, [("DRK-CMP-CRM", 12, None), ("DRK-ROM-BLK", 6, None)], "delivered", address_label="Studio", paid_h=1.5, fulfilled_h=26, shipped_h=40, delivered_h=140)
    standard_flow(10330, carrier="UPS")
    fixture(10562, 240, [("DLM-AUR-WHT", 3, None), ("DLM-AUR-BLK", 3, None)], "paid", address_label="Studio", paid_h=0.5)
    standard_flow(10562)

    # Medium "damaged mug": the Lindqvists. The mugs were bought at the old price of $18.00.
    fixture(10245, 91, [("DRK-CMP-CRM", 2, None)], "delivered", paid_h=0.2, fulfilled_h=21, shipped_h=30, delivered_h=125)
    standard_flow(10245, carrier="USPS")
    fixture(10520, 91, [("DRK-CMP-NVY", 2, 1800), ("DRK-ROM-BLK", 1, None)], "delivered", paid_h=0.1, fulfilled_h=7, shipped_h=12, delivered_h=84)
    standard_flow(10520, carrier="USPS")
    fixture(10516, 55, [("DRK-CMP-NVY", 2, 1800)], "delivered", paid_h=0.2, fulfilled_h=9, shipped_h=15, delivered_h=91)
    standard_flow(10516, carrier="USPS")
    fixture(10388, 155, [("DRK-CMP-RED", 4, None), ("DRK-GLS-CLR", 1, None)], "delivered", paid_h=0.3, fulfilled_h=20, shipped_h=28, delivered_h=115)
    standard_flow(10388, carrier="UPS")

    # Hard "return and refund above the approval threshold": Marcus Bell vs Marcus Bellamy.
    fixture(10243, 23, [("APL-JUN-SGE", 1, None)], "delivered", paid_h=0.2, fulfilled_h=24, shipped_h=34, delivered_h=120)
    standard_flow(10243, carrier="UPS")
    fixture(10399, 23, [("KTL-SCL-BLK", 1, None), ("KTL-MSR-STL", 1, None)], "delivered", paid_h=0.2, fulfilled_h=19, shipped_h=27, delivered_h=108)
    standard_flow(10399, carrier="USPS")
    fixture(10477, 23, [("APL-JUN-CRM", 1, None)], "delivered", method="express", paid_h=0.15, fulfilled_h=18, shipped_h=26, delivered_h=79)
    standard_flow(10477, carrier="UPS")
    fixture(10485, 19, [("APL-JUN-BLK", 1, None)], "delivered", paid_h=0.25, fulfilled_h=20, shipped_h=28, delivered_h=86)
    standard_flow(10485, carrier="FedEx")

    # Hard "cancel and refund what is still owed": Elena vs Yelena Sokolova; a price adjustment was already refunded.
    placed = fixture(10523, 77, [("DSK-RIS-60", 1, None)], "shipped", paid_h=0.1, fulfilled_h=33, shipped_h=48)
    standard_flow(10523, carrier="FedEx")
    placed = fixture(10550, 77, [("DSK-RIS-48", 1, None), ("ACC-PVT-SGL", 1, None)], "paid", paid_h=0.12)
    payment = standard_flow(10550)
    add_refund(payment, 5000, "price_adjustment", "processed", created=plus(placed, hours=26), by="staff_006",
               note="Matched the weekend promotion price on the desk.")
    fixture(10569, 72, [("DSK-RIS-48", 1, None)], "paid", paid_h=0.2)
    standard_flow(10569)

    # Hard "restock, fulfil and ship": Tomas vs Tomasz Herrera; both red blenders on the shelf are reserved.
    fixture(10200, 104, [("APL-BRZ-BLK", 1, None), ("DRK-STN-SLA", 2, None)], "delivered", paid_h=0.2, fulfilled_h=23, shipped_h=32, delivered_h=122)
    standard_flow(10200, carrier="UPS")
    fixture(10540, 104, [("APL-VTX-RED", 1, None)], "paid", method="express", paid_h=0.15)
    standard_flow(10540)
    fixture(10577, 104, [("APL-VTX-RED", 1, None), ("DRK-CMP-NVY", 2, None)], "pending")
    standard_flow(10577, pay="bank_transfer")
    fixture(10553, 98, [("APL-VTX-BLK", 1, None)], "paid", paid_h=0.3)
    standard_flow(10553)

    # Victor Almeida: one order per interesting state, used by the tool cases.
    placed = fixture(10436, 199, [("STO-CAB-WHT", 1, None)], "delivered", paid_h=0.2, fulfilled_h=30, shipped_h=44, delivered_h=101)
    payment = standard_flow(10436, carrier="UPS")
    add_refund(payment, 52900, "returned_item", "rejected", created=ago(days=6.0), by="staff_007", reviewer="staff_003", reviewed=ago(days=5.5),
               note="Customer wants to return the cabinet. Rejected: the return has not arrived at the warehouse yet.")
    add_refund(payment, 52900, "returned_item", "pending_approval", created=ago(days=2.1), by="staff_005",
               note="Cabinet received back at the warehouse in good condition.")
    placed = fixture(10458, 199, [("BAG-MSG-TAN", 1, None), ("TRV-KIT-BLK", 1, None)], "shipped", paid_h=0.2, fulfilled_h=24, shipped_h=36)
    add_payment(10458, "card", "captured", captured=order_times[10458]["paid"])
    add_shipment(10458, "UPS", "returned", created=plus(placed, hours=27), shipped=order_times[10458]["shipped"], updated=ago(days=2.0))
    fixture(10508, 199, [("DSK-EXE-BLK", 1, None)], "delivered", method="express", paid_h=0.2, fulfilled_h=16, shipped_h=24, delivered_h=72)
    standard_flow(10508, carrier="FedEx")
    placed = fixture(10518, 199, [("ACC-LFT-SLV", 1, None)], "cancelled", paid_h=0.2, cancelled_h=29, cancel_reason="customer_request")
    add_payment(10518, "card", "captured", captured=order_times[10518]["paid"])
    add_audit(order_times[10518]["cancelled"], "staff_007", "order.cancelled", "order", orders[10518], order_no=10518, old="paid", new="cancelled", note="customer_request")
    fixture(10565, 199, [("DLM-PIX-WHT", 2, None)], "fulfilled", paid_h=0.1, fulfilled_h=20)
    standard_flow(10565, carrier="UPS")
    fixture(10571, 199, [("DLM-PIX-BLK", 1, None)], "fulfilled", paid_h=0.1, fulfilled_h=19)
    standard_flow(10571, label=False)
    fixture(10586, 199, [("ACC-RST-BLK", 1, None), ("ACC-DCK-BLK", 1, None)], "pending")
    standard_flow(10586)
    # A second refund waiting in the leads' approval queue (on the look-alike of the "mark delivered" customer).
    fixture(10420, 9, [("APL-ATL-STL", 1, None)], "delivered", paid_h=0.2, fulfilled_h=22, shipped_h=30, delivered_h=112)
    payment = standard_flow(10420, carrier="UPS")
    add_refund(payment, 64900, "damaged_item", "pending_approval", created=ago(days=1.2), by="staff_009",
               note="Machine arrived with a cracked housing (photos on file). Customer does not want a replacement.")

    add_note(10550, "staff_006", "Customer saw the weekend promotion after ordering; refunded the $50.00 difference on the desk.", plus(slot(10550), hours=26.1))
    add_note(10540, "staff_009", "Red Vortex blender is waiting on the next supplier delivery; customer agreed to wait.", plus(slot(10540), hours=20))
    add_note(10436, "staff_005", "Return received at the warehouse; full refund is waiting for lead approval.", ago(days=2.09))
    add_note(10458, "staff_014", "Carrier returned the parcel to sender: recipient not available after three attempts.", ago(days=1.9))
    add_note(10518, "staff_007", "Cancelled on the customer's request by phone. Refund of the captured payment still has to be issued.", plus(slot(10518), hours=29.1))

    # ------------------------------------------------------------------ bulk orders
    bulk_customers = [row["id"] for row in customers if row["id"] not in fixture_customer_ids]
    activity = {}
    for customer_id in bulk_customers:
        activity[customer_id] = 5 if customer_by_id[customer_id]["segment"] == "wholesale" else rng.choice([0, 1, 1, 1, 2, 2, 3, 3, 4, 6])
    sellable = [row for row in products if row["status"] != "draft"]

    for number in range(FIRST_ORDER_NUMBER, LAST_ORDER_NUMBER + 1):
        if number in orders:
            continue
        age = nominal_age_days(number)
        step = age - nominal_age_days(number + 1) if number < LAST_ORDER_NUMBER else age
        created = min(ago(days=age + rng.uniform(-0.3, 0.3) * step), initial_time - timedelta(seconds=90))
        eligible = [cid for cid in bulk_customers if activity[cid] > 0 and customer_created[cid] < created]
        customer_id = rng.choices(eligible, weights=[activity[cid] for cid in eligible], k=1)[0]
        wholesale = customer_by_id[customer_id]["segment"] == "wholesale"
        own_addresses = [row for row in addresses_of[customer_id] if row["created_at"] < to_iso(created)]
        address = own_addresses[0] if rng.random() < 0.8 else rng.choice(own_addresses)
        method = _pick(rng, [("standard", 72), ("express", 21), ("overnight", 7)])
        channel = _pick(rng, [("web", 62), ("mobile", 33), ("phone", 5)])
        pool = [
            row for row in sellable
            if row["_created"] < created
            and (row["_retired"] is None or created < row["_retired"])
            and (row["_stem"] not in FIXTURE_STEMS or (age > FIXTURE_PRODUCT_MAX_BULK_AGE_DAYS and row["status"] == "active"))
        ]
        line_count = _pick(rng, [(1, 26), (2, 33), (3, 23), (4, 12), (5, 6)])
        lines = []
        for product in rng.sample(pool, line_count):
            if wholesale:
                quantity = 1 if product["price_cents"] > 20000 else rng.randint(3, 10)
            else:
                quantity = 1 if product["price_cents"] > 20000 else _pick(rng, [(1, 76), (2, 17), (3, 5), (4, 2)])
            lines.append((product["sku"], quantity, None))

        pay_method = _pick(rng, [("card", 64), ("paypal", 18), ("bank_transfer", 9), ("gift_card", 9)])
        if pay_method == "bank_transfer":
            capture_minutes = rng.uniform(9 * 60, 46 * 60)
        elif pay_method == "card":
            capture_minutes = rng.uniform(4, 75)
        elif pay_method == "paypal":
            capture_minutes = rng.uniform(2, 25)
        else:
            capture_minutes = rng.uniform(1, 3)
        t_paid = plus(created, minutes=capture_minutes)
        t_fulfilled = plus(t_paid, hours=rng.uniform(2.5, 30))
        t_shipped = plus(t_fulfilled, hours=rng.uniform(1.5, 20))
        transit = {"standard": rng.uniform(2.4, 6.0), "express": rng.uniform(1.2, 2.8), "overnight": rng.uniform(0.7, 1.2)}[method]
        t_delivered = plus(t_shipped, days=transit)
        fate = rng.random()
        lead = rng.choice(SUPPORT_LEADS)
        agent = lead if wholesale else rng.choice(SUPPORT_AGENTS)  # wholesale accounts are handled by the leads

        if fate < 0.035:  # the first payment attempt failed and the order never got paid
            t_auto_cancel = plus(created, days=rng.uniform(2.0, 2.5))
            if t_auto_cancel < cutoff:
                make_order(number, customer_id, lines, status="cancelled", created=created, method=method, channel=channel, address=address,
                           cancelled=t_auto_cancel, cancel_reason="payment_failed")
                add_payment(number, "card", "failed", failure_reason=rng.choice(PAYMENT_FAILURES))
            else:
                make_order(number, customer_id, lines, status="pending", created=created, method=method, channel=channel, address=address)
                add_payment(number, "card", "failed", failure_reason=rng.choice(PAYMENT_FAILURES))
                retry = plus(created, minutes=rng.uniform(10, 120))
                if rng.random() < 0.5 and retry < cutoff:
                    add_payment(number, rng.choice(["card", "paypal"]), "authorized", created=retry)
        elif fate < 0.105:  # cancelled before it shipped
            t_cancel = between(plus(created, minutes=4), min(t_shipped, cutoff), rng.uniform(0.02, 0.98))
            reason = _pick(rng, [("customer_request", 60), ("duplicate_order", 15), ("out_of_stock", 10), ("fraud_suspected", 5), ("other", 10)])
            was_paid = t_paid < t_cancel
            was_fulfilled = t_fulfilled < t_cancel
            make_order(number, customer_id, lines, status="cancelled", created=created, method=method, channel=channel, address=address,
                       paid=t_paid if was_paid else None, fulfilled=t_fulfilled if was_fulfilled else None, cancelled=t_cancel, cancel_reason=reason)
            payment = standard_flow(number, pay=pay_method, label=rng.random() < 0.5)
            by_staff = rng.random() < 0.7
            if by_staff:
                add_audit(t_cancel, agent, "order.cancelled", "order", orders[number], order_no=number,
                          old="fulfilled" if was_fulfilled else ("paid" if was_paid else "pending"), new="cancelled", note=reason)
            if was_paid:
                t_refund = plus(t_cancel, minutes=rng.uniform(3, 240))
                if t_refund < cutoff:
                    amount = payment["amount_cents"]
                    if amount > REFUND_APPROVAL_THRESHOLD_CENTS:
                        add_refund(payment, amount, "order_cancelled", "processed", created=t_refund, by=lead)
                    else:
                        add_refund(payment, amount, "order_cancelled", "processed", created=t_refund, by=agent)
        else:
            failed_first = rng.random() < 0.05
            if t_delivered < cutoff:
                status = "delivered"
            elif t_shipped < cutoff:
                status = "shipped"
            elif t_fulfilled < cutoff:
                status = "fulfilled"
            elif t_paid < cutoff:
                status = "paid"
            else:
                status = "pending"
            t_returned = None
            if status == "delivered" and rng.random() < 0.055:
                candidate = plus(t_delivered, days=rng.uniform(1.5, 14))
                if candidate < cutoff:
                    status, t_returned = "returned", candidate
            make_order(
                number, customer_id, lines, status=status, created=created, method=method, channel=channel, address=address,
                paid=t_paid if status != "pending" else None,
                fulfilled=t_fulfilled if status in ("fulfilled", "shipped", "delivered", "returned") else None,
                shipped=t_shipped if status in ("shipped", "delivered", "returned") else None,
                delivered=t_delivered if status in ("delivered", "returned") else None, returned=t_returned,
            )
            order = orders[number]
            total = order["total_cents"]
            exception = status == "shipped" and rng.random() < 0.08 and plus(t_shipped, days=1) < cutoff
            split = status != "pending" and total >= 8000 and pay_method == "card" and rng.random() < 0.05
            if failed_first:
                add_payment(number, "card", "failed", failure_reason=rng.choice(PAYMENT_FAILURES))
            if split:
                gift = rng.choice([2500, 5000])
                add_payment(number, "gift_card", "captured", amount=gift, captured=t_paid)
                payment = add_payment(number, "card", "captured", amount=total - gift, captured=t_paid)
                chosen = pick_carrier(method)
                if order_times[number]["shipped"] is not None:
                    label_at = between(t_fulfilled, t_shipped, 0.3)
                    if status == "shipped":
                        add_shipment(number, chosen, "in_transit", created=label_at, shipped=t_shipped)
                    else:
                        add_shipment(number, chosen, "delivered", created=label_at, shipped=t_shipped, delivered=t_delivered)
            else:
                first_try = plus(created, minutes=rng.uniform(2, 3)) if failed_first else None
                payment = standard_flow(number, pay=pay_method, label=rng.random() < 0.7, shipment_status="exception" if exception else None)
                if first_try is not None and first_try < (order_times[number]["paid"] or cutoff):
                    payment["created_at"] = to_iso(first_try)
                    payment["_at"] = first_try
            if exception:
                shipments[-1]["updated_at"] = to_iso(plus(t_shipped, days=rng.uniform(0.5, 1.0)))
                add_audit(plus(t_shipped, days=1), agent, "shipment.status_changed", "shipment", shipments[-1], order_no=number, old="in_transit", new="exception")
            if channel == "phone":
                add_audit(created, agent, "order.created", "order", order, order_no=number, new="pending")

            items = order_lines[number]
            if status == "returned":
                t_refund = plus(t_returned, hours=rng.uniform(1, 30))
                amount = min(order["subtotal_cents"], payment["amount_cents"])
                if t_refund < cutoff:
                    if amount > REFUND_APPROVAL_THRESHOLD_CENTS and not wholesale:
                        if plus(t_refund, days=3) > cutoff:
                            add_refund(payment, amount, "returned_item", "pending_approval", created=t_refund, by=agent)
                        else:
                            add_refund(payment, amount, "returned_item", "processed", created=t_refund, by=agent, reviewer=lead,
                                       reviewed=plus(t_refund, hours=rng.uniform(1, 20)))
                    else:
                        add_refund(payment, amount, "returned_item", "processed", created=t_refund, by=agent)
            elif status == "delivered" and rng.random() < 0.085:
                t_refund = plus(t_delivered, days=rng.uniform(0.3, 6))
                reason = _pick(rng, [("damaged_item", 38), ("wrong_item", 17), ("price_adjustment", 20), ("goodwill", 15), ("not_received", 10)])
                item = None
                if reason in ("damaged_item", "wrong_item"):
                    item = rng.choice(items)
                    amount = item["unit_price_cents"]
                elif reason == "price_adjustment":
                    amount = (order["subtotal_cents"] * rng.choice([10, 15, 20])) // 100
                elif reason == "goodwill":
                    amount = rng.choice([500, 1000, 1500])
                else:
                    amount = payment["amount_cents"]
                amount = max(100, min(amount, payment["amount_cents"]))
                if t_refund < cutoff:
                    if amount > REFUND_APPROVAL_THRESHOLD_CENTS and not wholesale:
                        if plus(t_refund, days=3) > cutoff:
                            add_refund(payment, amount, reason, "pending_approval", created=t_refund, by=agent, item=item)
                        elif rng.random() < 0.2:
                            add_refund(payment, amount, reason, "rejected", created=t_refund, by=agent, reviewer=lead,
                                       reviewed=plus(t_refund, hours=rng.uniform(1, 20)), item=item)
                        else:
                            add_refund(payment, amount, reason, "processed", created=t_refund, by=agent, reviewer=lead,
                                       reviewed=plus(t_refund, hours=rng.uniform(1, 20)), item=item)
                    else:
                        add_refund(payment, amount, reason, "processed", created=t_refund, by=agent, item=item)
        if rng.random() < 0.09:
            last = max(stamp for stamp in order_times[number].values() if stamp is not None)
            add_note(number, rng.choice(SUPPORT_AGENTS), rng.choice(NOTE_TEMPLATES), between(created, max(last, plus(created, minutes=30)), rng.uniform(0.2, 0.95)))

    # ------------------------------------------------------------------ assign ids in chronological order, then insert
    ordered_numbers = sorted(orders)
    item_rows: list[dict] = []
    for number in ordered_numbers:
        for item in order_lines[number]:
            item["id"] = f"oi_{len(item_rows) + 1:05d}"
            item_rows.append(item)
    payments.sort(key=lambda row: (row["_at"], row["order_id"], row["reference"]))
    for index, row in enumerate(payments, start=1):
        row["id"] = f"pay_{index:05d}"
    refunds.sort(key=lambda row: (row["_at"], row["order_id"], row["amount_cents"]))
    for index, row in enumerate(refunds, start=1):
        row["id"] = f"ref_{index:04d}"
        row["payment_id"] = row["_payment"]["id"]
        row["order_item_id"] = None if row["_item"] is None else row["_item"]["id"]
    shipments.sort(key=lambda row: (row["_at"], row["order_id"]))
    for index, row in enumerate(shipments, start=1):
        row["id"] = f"shp_{index:05d}"
    notes.sort(key=lambda row: (row["_at"], row["order_id"]))
    for index, row in enumerate(notes, start=1):
        row["id"] = f"note_{index:04d}"

    db.insert_many("orders", [orders[number] for number in ordered_numbers])
    db.insert_many("order_items", [_clean(row) for row in item_rows])
    db.insert_many("payments", [_clean(row) for row in payments])
    db.insert_many("refunds", [_clean(row) for row in refunds])
    db.insert_many("shipments", [_clean(row) for row in shipments])
    db.insert_many("order_notes", [_clean(row) for row in notes])

    # ------------------------------------------------------------------ inventory
    reserved: dict[str, int] = {}
    for number in ordered_numbers:
        if orders[number]["status"] in ("pending", "paid"):
            for item in order_lines[number]:
                reserved[item["product_id"]] = reserved.get(item["product_id"], 0) + item["quantity"]
    aisle_of = {category_id: chr(ord("A") + index) for index, (category_id, _n, _p, _d) in enumerate(CATEGORIES[5:])}
    inventory_rows = []
    for index, product in enumerate(products):
        held = reserved.get(product["id"], 0)
        if product["sku"] in FIXTURE_AVAILABLE:
            available = FIXTURE_AVAILABLE[product["sku"]]
        elif product["status"] == "draft":
            available = 0
        elif product["status"] == "discontinued":
            available = rng.choice([0, 0, 1, 2, 3, 5])
        else:
            available = _pick(rng, [(0, 6), (rng.randint(1, 5), 12), (rng.randint(6, 40), 52), (rng.randint(41, 140), 30)])
        moved = ago(days=rng.uniform(0.2, 20))
        inventory_rows.append({
            "product_id": product["id"], "quantity_on_hand": held + available, "quantity_reserved": held,
            "reorder_level": rng.choice([5, 8, 10, 12, 15, 20]),
            "bin_location": f"{aisle_of[product['category_id']]}-{index % 24 + 1:02d}-{index % 4 + 1}",
            "updated_at": to_iso(max(moved, product["_created"])),
        })
    db.insert_many("inventory", inventory_rows)

    # ------------------------------------------------------------------ remaining audit trail
    stocked = [row for row in products if row["status"] == "active" and row["_stem"] not in FIXTURE_STEMS]
    for _ in range(64):
        product = rng.choice(stocked)
        received = rng.choice([12, 24, 24, 36, 48, 60])
        before = rng.randint(0, 30)
        at = max(ago(days=rng.uniform(1.5, 70)), plus(product["_created"], hours=2))
        add_audit(at, rng.choice(CATALOG_STAFF), "inventory.adjusted", "inventory", product, old=before, new=before + received, note="receipt")
    for product in products:
        if product["_stem"] in NEW_ARRIVAL_STEMS or product["status"] == "draft":
            add_audit(product["_created"], rng.choice(CATALOG_STAFF), "product.created", "product", product, new=product["sku"])
    for row in rng.sample([row for row in addresses if row["customer_id"] not in fixture_customer_ids], 14):
        at = between(customer_created[row["customer_id"]], cutoff, rng.uniform(0.5, 0.98))
        row_line = f"{row['line1']}, {row['city']}, {row['state']} {row['postal_code']}"
        add_audit(at, rng.choice(SUPPORT_AGENTS), "address.updated", "address", row, old=f"{rng.randint(11, 9899)} {rng.choice(STREETS)}, {row['city']}, {row['state']} {row['postal_code']}", new=row_line)
        db.update("addresses", {"updated_at": to_iso(at)}, {"id": row["id"]})

    audit.sort(key=lambda row: (row["_at"], row["action"], row["order_id"] or "", row["_entity"].get("id") or row["_entity"].get("product_id") or ""))
    audit_rows = []
    for index, row in enumerate(audit, start=1):
        entity = row["_entity"]
        row["id"] = index
        row["entity_id"] = entity["id"]
        audit_rows.append(_clean(row))
    db.insert_many("audit_log", audit_rows)
