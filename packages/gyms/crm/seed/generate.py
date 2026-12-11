"""Deterministic seed generator for the CRM gym.

Called once per gym version to build the immutable template database. Everything is derived from
``rng`` (seeded with ``SEED``) and ``initial_time`` (the gym's frozen start time), so the output is
identical on every machine.

Layout: hand-written *fixtures* (the records oracle tasks and tool cases rely on, including deliberate
look-alikes) plus a realistic bulk of generated records around them. Bulk generation deliberately
avoids the fixture company names, people, campaigns and the departed rep's leads, so the ground truth
of every task stays unambiguous. Bulk notes, tasks and logged interactions are never attached to
fixture records.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from rlgym_sdk import parse_iso, to_iso

SEED = 20260210

STAGE_PROBABILITY = {
    "prospecting": 10,
    "qualification": 25,
    "proposal": 50,
    "negotiation": 75,
    "closed_won": 100,
    "closed_lost": 0,
}
OPEN_STAGES = ["prospecting", "qualification", "proposal", "negotiation"]

# --------------------------------------------------------------------------- sales reps
# (id, name, title, role, team, region, manager_id, is_active)
REPS = [
    ("rep_001", "Helen Marchetti", "Sales Director, North America", "sales_manager", "North America", "north_america", None, 1),
    ("rep_002", "Tobias Lindqvist", "Sales Manager, EMEA", "sales_manager", "EMEA", "emea", None, 1),
    ("rep_003", "Aiko Tanaka", "Sales Manager, APAC", "sales_manager", "APAC", "apac", None, 1),
    ("rep_024", "Priscilla Okoye", "Sales Operations Manager", "sales_ops", "Revenue Operations", "north_america", None, 1),
    ("rep_004", "Gareth Pruitt", "Revenue Operations Analyst", "sales_ops", "Revenue Operations", "north_america", "rep_024", 1),
    ("rep_005", "Andre Fontaine", "Account Executive", "sales_rep", "North America", "north_america", "rep_001", 1),
    ("rep_006", "Lucia Ferrando", "Senior Account Executive", "sales_rep", "North America", "north_america", "rep_001", 1),
    # rep_007 is the default acting principal.
    ("rep_007", "Maya Castillo", "Account Executive", "sales_rep", "North America", "north_america", "rep_001", 1),
    # "Jamie Park" (account executive) vs "Jamie Parker" (SDR in EMEA) is a deliberate look-alike pair.
    ("rep_008", "Jamie Park", "Account Executive", "sales_rep", "North America", "north_america", "rep_001", 1),
    ("rep_009", "Victor Adeyemi", "Account Executive", "sales_rep", "North America", "north_america", "rep_001", 1),
    # rep_010 left the company; his records are still in the system. Bulk generation never gives him leads.
    ("rep_010", "Derek Olsen", "Account Executive", "sales_rep", "North America", "north_america", "rep_001", 0),
    ("rep_011", "Nina Kowalczyk", "Sales Development Representative", "sdr", "North America", "north_america", "rep_001", 1),
    ("rep_012", "Omar Haddad", "Sales Development Representative", "sdr", "North America", "north_america", "rep_001", 1),
    ("rep_013", "Fiona Gallagher", "Account Executive", "sales_rep", "EMEA", "emea", "rep_002", 1),
    ("rep_014", "Matteo Ricci", "Senior Account Executive", "sales_rep", "EMEA", "emea", "rep_002", 1),
    ("rep_015", "Sanne de Vries", "Account Executive", "sales_rep", "EMEA", "emea", "rep_002", 1),
    ("rep_016", "Karim Benali", "Account Executive", "sales_rep", "EMEA", "emea", "rep_002", 1),
    ("rep_017", "Astrid Solberg", "Account Executive", "sales_rep", "EMEA", "emea", "rep_002", 1),
    ("rep_018", "Jamie Parker", "Sales Development Representative", "sdr", "EMEA", "emea", "rep_002", 1),
    ("rep_019", "Pavel Novak", "Sales Development Representative", "sdr", "EMEA", "emea", "rep_002", 1),
    ("rep_020", "Mei Lin Chua", "Account Executive", "sales_rep", "APAC", "apac", "rep_003", 1),
    ("rep_021", "Rahul Menon", "Senior Account Executive", "sales_rep", "APAC", "apac", "rep_003", 1),
    ("rep_022", "Hannah Sterling", "Account Executive", "sales_rep", "APAC", "apac", "rep_003", 1),
    ("rep_023", "Kenji Morita", "Sales Development Representative", "sdr", "APAC", "apac", "rep_003", 1),
    ("rep_025", "Stefan Brandt", "CRM Administrator", "admin", "Revenue Operations", "north_america", "rep_024", 1),
]
PRINCIPAL = "rep_007"
DEPARTED_REP = "rep_010"

# --------------------------------------------------------------------------- fixture accounts
# (id, name, industry, region, country, city, website, phone, employees, tier, status, owner, confidential,
#  created days ago, updated days ago)
FIXTURE_ACCOUNTS = [
    # "Acme Corp" (US) vs "Acme Corporation Ltd" (UK): near-identical names in different regions.
    ("acc_001", "Acme Corp", "manufacturing", "north_america", "United States", "Chicago", "acme-corp.example", "+1 312 555 0110", 2400, "enterprise", "customer", "rep_007", 0, 640, 35),
    ("acc_002", "Acme Corporation Ltd", "manufacturing", "emea", "United Kingdom", "Manchester", "acme-corporation.example", "+44 161 555 0122", 310, "mid_market", "customer", "rep_013", 0, 410, 60),
    # Each of these two accounts has a contact called Daniel Reyes.
    ("acc_003", "Orbis Medical Supply", "healthcare", "north_america", "United States", "Chicago", "orbismedical.example", "+1 312 555 0125", 180, "mid_market", "customer", "rep_007", 0, 520, 20),
    ("acc_004", "Corvane Health Partners", "healthcare", "north_america", "United States", "Denver", "corvanehealth.example", "+1 303 555 0140", 950, "enterprise", "prospect", "rep_005", 0, 300, 44),
    ("acc_005", "Brightwater Logistics", "logistics", "north_america", "United States", "Savannah", "brightwaterlogistics.example", "+1 912 555 0155", 620, "mid_market", "customer", "rep_007", 0, 700, 12),
    ("acc_006", "Brightwater Marine Services", "energy", "north_america", "Canada", "Halifax", "brightwatermarine.example", "+1 902 555 0161", 85, "smb", "prospect", "rep_009", 0, 150, 150),
    ("acc_007", "Kestrel Analytics", "technology", "north_america", "United States", "Austin", "kestrelanalytics.example", "+1 512 555 0170", 140, "mid_market", "prospect", "rep_007", 0, 200, 9),
    # "Castellan Foods" (US customer) vs "Castellan Food Services" (Spanish prospect).
    ("acc_008", "Castellan Foods", "food_beverage", "north_america", "United States", "Minneapolis", "castellanfoods.example", "+1 612 555 0182", 1300, "enterprise", "customer", "rep_007", 0, 830, 4),
    ("acc_009", "Castellan Food Services", "food_beverage", "emea", "Spain", "Valencia", "castellanfoodservices.example", "+34 96 555 0193", 260, "mid_market", "prospect", "rep_016", 0, 120, 5),
    # "Harborline Freight" (Seattle customer) vs "Harbourline Freight Ltd" (Liverpool prospect).
    ("acc_010", "Harborline Freight", "logistics", "north_america", "United States", "Seattle", "harborline.example", "+1 206 555 0104", 480, "mid_market", "customer", "rep_007", 0, 590, 130),
    ("acc_011", "Harbourline Freight Ltd", "logistics", "emea", "United Kingdom", "Liverpool", "harbourline-freight.example", "+44 151 555 0117", 75, "smb", "prospect", "rep_014", 0, 95, 30),
    ("acc_012", "Meridian Biotech", "healthcare", "north_america", "United States", "San Diego", "meridianbiotech.example", "+1 858 555 0136", 400, "mid_market", "prospect", "rep_007", 0, 340, 6),
    # Confidential accounts: acc_013 and acc_015 are hidden from the default principal, acc_014 is her own.
    ("acc_013", "Tessera Robotics", "manufacturing", "north_america", "United States", "Boston", "tesserarobotics.example", "+1 617 555 0148", 3100, "enterprise", "prospect", "rep_006", 1, 180, 15),
    ("acc_014", "Vantage Aerospace Holdings", "manufacturing", "north_america", "United States", "Phoenix", "vantageaerospace.example", "+1 602 555 0159", 5200, "enterprise", "customer", "rep_007", 1, 450, 50),
    ("acc_015", "Nordhaven Defence Systems", "manufacturing", "emea", "Sweden", "Gothenburg", "nordhaven.example", "+46 31 555 0166", 2100, "enterprise", "prospect", "rep_014", 1, 220, 70),
    # Home of "Thomas Vargas", the look-alike of Kestrel Analytics' "Tomas Varga".
    ("acc_016", "Kestrel Aviation Group", "logistics", "north_america", "Canada", "Calgary", "kestrelaviation.example", "+1 403 555 0177", 230, "mid_market", "customer", "rep_008", 0, 380, 90),
]

# (id, account, first, last, email, phone, title, status)
FIXTURE_CONTACTS = [
    ("con_0001", "acc_001", "Joanna", "Whitaker", "joanna.whitaker@acme-group.example", "+1 312 555 0111", "Operations Manager", "active"),
    ("con_0002", "acc_001", "Raymond", "Ostrowski", "raymond.ostrowski@acme-group.example", "+1 312 555 0112", "Procurement Director", "active"),
    ("con_0003", "acc_001", "Elaine", "Chu", "elaine.chu@acme-group.example", "+1 312 555 0113", "Chief Financial Officer", "active"),
    ("con_0004", "acc_002", "Graham", "Pickering", "graham.pickering@acme-group.example", "+44 161 555 0123", "Managing Director", "active"),
    ("con_0005", "acc_002", "Niamh", "Doherty", "niamh.doherty@acme-group.example", "+44 161 555 0124", "Purchasing Lead", "active"),
    ("con_0006", "acc_003", "Daniel", "Reyes", "daniel.reyes@orbismedical.example", "+1 312 555 0126", "Procurement Manager", "active"),
    ("con_0007", "acc_003", "Carla", "Mendoza", "carla.mendoza@orbismedical.example", "+1 312 555 0127", "Director of Operations", "active"),
    ("con_0008", "acc_004", "Daniel", "Reyes", "daniel.reyes@corvanehealth.example", "+1 303 555 0143", "IT Director", "active"),
    ("con_0009", "acc_004", "Bethany", "Marsh", "bethany.marsh@corvanehealth.example", "+1 303 555 0144", "VP Clinical Systems", "active"),
    ("con_0010", "acc_005", "Samuel", "Okafor", "samuel.okafor@brightwaterlogistics.example", "+1 912 555 0156", "VP Supply Chain", "active"),
    ("con_0011", "acc_005", "Renee", "Thibault", "renee.thibault@brightwaterlogistics.example", "+1 912 555 0157", "Procurement Specialist", "active"),
    ("con_0012", "acc_005", "Gordon", "Pryce", "gordon.pryce@brightwaterlogistics.example", None, "Head of Dispatch", "inactive"),
    ("con_0013", "acc_006", "Callum", "Fraser", "callum.fraser@brightwatermarine.example", "+1 902 555 0162", "Operations Lead", "active"),
    ("con_0014", "acc_007", "Tomas", "Varga", "tomas.varga@kestrelanalytics.example", "+1 512 555 0171", "Head of Data Platform", "active"),
    ("con_0015", "acc_007", "Lena", "Hoffman", "lena.hoffman@kestrelanalytics.example", "+1 512 555 0172", "Chief Operating Officer", "active"),
    ("con_0016", "acc_016", "Thomas", "Vargas", "thomas.vargas@kestrelaviation.example", "+1 403 555 0178", "Fleet Systems Lead", "active"),
    ("con_0017", "acc_008", "Miriam", "Okonkwo", "miriam.okonkwo@castellanfoods.example", "+1 612 555 0183", "Chief Financial Officer", "active"),
    ("con_0018", "acc_008", "Peter", "Lindgren", "peter.lindgren@castellanfoods.example", "+1 612 555 0184", "IT Director", "active"),
    ("con_0019", "acc_008", "Sofia", "Brandao", "sofia.brandao@castellanfoods.example", "+1 612 555 0185", "Head of Procurement", "active"),
    ("con_0020", "acc_009", "Javier", "Ortega", "javier.ortega@castellanfoodservices.example", "+34 96 555 0194", "Operations Director", "active"),
    ("con_0021", "acc_010", "Ingrid", "Halvorsen", "ingrid.halvorsen@harborline.example", "+1 206 555 0105", "Fleet Manager", "active"),
    ("con_0022", "acc_010", "Douglas", "Petrie", "douglas.petrie@harborline.example", "+1 206 555 0106", "Chief Financial Officer", "active"),
    ("con_0023", "acc_011", "Alistair", "Greaves", "alistair.greaves@harbourline-freight.example", "+44 151 555 0118", "Managing Director", "active"),
    ("con_0024", "acc_012", "Anita", "Deshmukh", "anita.deshmukh@meridianbiotech.example", "+1 858 555 0137", "VP Research Informatics", "active"),
    ("con_0025", "acc_012", "Colin", "Hartley", "colin.hartley@meridianbiotech.example", "+1 858 555 0138", "Procurement Manager", "active"),
    ("con_0026", "acc_013", "Yuki", "Hasegawa", "yuki.hasegawa@tesserarobotics.example", "+1 617 555 0149", "Director of Automation", "active"),
    ("con_0027", "acc_013", "Brandon", "Leary", "brandon.leary@tesserarobotics.example", "+1 617 555 0150", "Strategic Sourcing Manager", "active"),
    ("con_0028", "acc_014", "Margot", "Delacroix", "margot.delacroix@vantageaerospace.example", "+1 602 555 0160", "VP Supply Chain", "active"),
    ("con_0029", "acc_015", "Henrik", "Aalto", "henrik.aalto@nordhaven.example", "+46 31 555 0167", "Head of Procurement", "active"),
]

# (id, name, account, primary contact, owner, stage, amount_cents, close_date, loss_reason, next_step,
#  created_at, updated_at, closed_at)
FIXTURE_OPPORTUNITIES = [
    # The open deal, its closed-lost look-alike and a second open deal on the same account.
    ("opp_0001", "Meridian Biotech - Lab Data Platform", "acc_012", "con_0024", "rep_007", "proposal", 19_800_000, "2026-02-27", None, "Final contract review with Meridian legal", "2025-11-18T15:10:00Z", "2026-01-23T17:30:00Z", None),
    ("opp_0002", "Meridian Biotech - Lab Data Platform Pilot", "acc_012", "con_0024", "rep_007", "closed_lost", 4_500_000, "2025-06-20", "no_budget", None, "2025-03-11T14:00:00Z", "2025-06-20T16:45:00Z", "2025-06-20T16:45:00Z"),
    ("opp_0003", "Meridian Biotech - Support Renewal", "acc_012", "con_0025", "rep_007", "negotiation", 3_600_000, "2026-03-13", None, "Procurement to confirm the renewal term", "2025-12-09T16:20:00Z", "2026-02-02T15:05:00Z", None),
    ("opp_0004", "Acme Corp - Plant Monitoring Rollout", "acc_001", "con_0002", "rep_007", "qualification", None, "2026-04-30", None, "Scope workshop with the plant managers", "2026-01-08T15:00:00Z", "2026-01-22T16:40:00Z", None),
    ("opp_0005", "Acme Corp - Spare Parts Portal", "acc_001", "con_0002", "rep_007", "closed_won", 7_250_000, "2025-11-14", None, None, "2025-07-02T13:30:00Z", "2025-11-14T18:00:00Z", "2025-11-14T18:00:00Z"),
    ("opp_0006", "Brightwater Logistics - Route Optimization", "acc_005", "con_0010", "rep_007", "prospecting", None, None, None, "Book a discovery call", "2026-01-27T15:00:00Z", "2026-01-27T15:00:00Z", None),
    ("opp_0007", "Kestrel Analytics - Data Warehouse Migration", "acc_007", "con_0014", "rep_007", "negotiation", 15_400_000, "2026-02-20", None, "Redlines back from Kestrel legal", "2025-10-20T14:45:00Z", "2026-02-06T16:10:00Z", None),
    ("opp_0008", "Harborline Freight - Dispatch Console Renewal", "acc_010", "con_0022", "rep_007", "closed_won", 5_400_000, "2025-09-30", None, None, "2025-07-15T16:00:00Z", "2025-09-30T17:20:00Z", "2025-09-30T17:20:00Z"),
    ("opp_0009", "Tessera Robotics - Vision QA Line", "acc_013", "con_0026", "rep_006", "proposal", 31_000_000, "2026-03-31", None, "Technical validation on the pilot line", "2025-11-03T15:30:00Z", "2026-01-30T18:15:00Z", None),
    ("opp_0010", "Castellan Foods - Cold Chain Sensors", "acc_008", "con_0018", "rep_007", "proposal", 6_400_000, "2026-03-20", None, "Pricing review with finance", "2025-12-01T15:45:00Z", "2026-01-29T17:00:00Z", None),
    ("opp_0011", "Orbis Medical Supply - Inventory Sync", "acc_003", "con_0006", "rep_007", "qualification", 2_800_000, "2026-04-10", None, "Confirm integration requirements", "2026-01-12T16:30:00Z", "2026-01-26T15:20:00Z", None),
    ("opp_0012", "Corvane Health Partners - Patient Portal Integration", "acc_004", "con_0008", "rep_005", "proposal", 9_900_000, "2026-03-27", None, "Security review", "2025-11-25T17:00:00Z", "2026-02-03T16:00:00Z", None),
    ("opp_0013", "Vantage Aerospace Holdings - Supplier Quality Hub", "acc_014", "con_0028", "rep_007", "negotiation", 42_000_000, "2026-03-06", None, "Executive sign-off", "2025-09-22T15:15:00Z", "2026-02-05T18:30:00Z", None),
    ("opp_0014", "Acme Corporation Ltd - Warehouse Scanning", "acc_002", "con_0004", "rep_013", "prospecting", None, None, None, "Qualify the budget holder", "2026-01-30T10:30:00Z", "2026-01-30T10:30:00Z", None),
]

LOGISTICS_SUMMIT = "Logistics Summit 2026"
LOGISTICS_SUMMIT_OLD = "Logistics Summit 2025"

# (id, first, last, company, title, email, phone, source, campaign, region, status, owner, disqualification_reason,
#  converted (account, contact, opportunity) or None, created_at, updated_at)
FIXTURE_LEADS = [
    # A lead that duplicates an existing contact (con_0021) of an existing customer account (acc_010).
    ("lead_0001", "Ingrid", "Halvorsen", "Harborline Freight Inc.", "Director of Fleet Operations", "ingrid.halvorsen@harborline.example", "+1 206 555 0105", "web_form", "Website Demo Request", "north_america", "new", "rep_007", None, None, "2026-02-04T18:42:00Z", "2026-02-04T18:42:00Z"),
    ("lead_0002", "Simon", "Halloran", "Harbourline Freight Ltd", "Transport Planner", "simon.halloran@harbourline-freight.example", "+44 151 555 0119", "cold_outreach", "Q1 Outbound - UK Hauliers", "emea", "contacted", "rep_014", None, None, "2026-01-19T10:15:00Z", "2026-01-23T11:00:00Z"),
    # Logistics Summit 2026 leads of the default principal: five stale `new` ones from January ...
    ("lead_0003", "Marcus", "Villanueva", "Trailhead Carriers", "Dispatch Manager", "marcus.villanueva@trailheadcarriers.example", "+1 406 555 0121", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-01-14T16:20:00Z", "2026-01-14T16:20:00Z"),
    ("lead_0004", "Priyanka", "Sood", "Cobblestone Cold Storage", "Operations Director", "priyanka.sood@cobblestonecold.example", "+1 215 555 0132", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-01-14T17:05:00Z", "2026-01-14T17:05:00Z"),
    ("lead_0005", "Gregory", "Ashworth", "Ninefold Distribution", "VP Logistics", "gregory.ashworth@ninefold.example", "+1 614 555 0143", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-01-15T15:40:00Z", "2026-01-15T15:40:00Z"),
    ("lead_0006", "Hannelore", "Fischer", "Blue Heron Intermodal", "Fleet Coordinator", "hannelore.fischer@blueheron.example", "+1 904 555 0154", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-01-16T14:10:00Z", "2026-01-16T14:10:00Z"),
    ("lead_0007", "Dwayne", "Mbeki", "Saltmarsh Trucking", "Owner", "dwayne.mbeki@saltmarshtrucking.example", "+1 843 555 0165", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-01-22T19:30:00Z", "2026-01-22T19:30:00Z"),
    # ... two `new` ones that only arrived in February ...
    ("lead_0008", "Carmen", "Iglesias", "Quickfreight Brokers", "Logistics Analyst", "carmen.iglesias@quickfreight.example", "+1 305 555 0176", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-02-03T15:15:00Z", "2026-02-03T15:15:00Z"),
    ("lead_0009", "Wesley", "Tran", "Longhaul Partners", "Operations Manager", "wesley.tran@longhaulpartners.example", "+1 713 555 0187", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_007", None, None, "2026-02-05T20:05:00Z", "2026-02-05T20:05:00Z"),
    # ... and four that already moved on.
    ("lead_0010", "Bernadette", "Okoro", "Granary Wharf Logistics", "Supply Chain Lead", "bernadette.okoro@granarywharf.example", "+1 410 555 0198", "trade_show", LOGISTICS_SUMMIT, "north_america", "contacted", "rep_007", None, None, "2026-01-15T16:00:00Z", "2026-01-21T15:30:00Z"),
    ("lead_0011", "Felipe", "Arroyo", "Sunbelt Reefer Lines", "Terminal Manager", "felipe.arroyo@sunbeltreefer.example", "+1 602 555 0109", "trade_show", LOGISTICS_SUMMIT, "north_america", "contacted", "rep_007", None, None, "2026-01-16T15:25:00Z", "2026-01-28T17:45:00Z"),
    ("lead_0012", "Ottilie", "Krause", "Meadowlark Freightways", "Chief Operating Officer", "ottilie.krause@meadowlarkfreight.example", "+1 316 555 0120", "trade_show", LOGISTICS_SUMMIT, "north_america", "qualified", "rep_007", None, None, "2026-01-14T18:30:00Z", "2026-02-02T16:20:00Z"),
    ("lead_0013", "Rupert", "Lang", "Paperclip Movers", "Office Manager", "rupert.lang@paperclipmovers.example", "+1 502 555 0131", "trade_show", LOGISTICS_SUMMIT, "north_america", "disqualified", "rep_007", "not_a_fit", None, "2026-01-15T17:10:00Z", "2026-01-17T14:00:00Z"),
    # Same campaign, other owners (two colleagues and one unassigned lead).
    ("lead_0014", "Shirin", "Daneshvar", "Ironhorse Rail Services", "Procurement Manager", "shirin.daneshvar@ironhorserail.example", "+1 402 555 0142", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_005", None, None, "2026-01-14T16:45:00Z", "2026-01-14T16:45:00Z"),
    ("lead_0015", "Callista", "Rhodes", "Pacific Crest Drayage", "Dispatcher", "callista.rhodes@pacificcrestdrayage.example", "+1 562 555 0153", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_005", None, None, "2026-01-15T18:20:00Z", "2026-01-15T18:20:00Z"),
    ("lead_0016", "Tobin", "Ackerley", "Greenlight Courier Co", "Managing Partner", "tobin.ackerley@greenlightcourier.example", "+1 503 555 0164", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", "rep_008", None, None, "2026-01-16T16:35:00Z", "2026-01-16T16:35:00Z"),
    ("lead_0017", "Lourdes", "Pineda", "Mesa Verde Hauling", "Owner", "lourdes.pineda@mesaverdehauling.example", "+1 505 555 0175", "trade_show", LOGISTICS_SUMMIT, "north_america", "new", None, None, None, "2026-01-20T15:50:00Z", "2026-01-20T15:50:00Z"),
    # Last year's edition of the same trade show: also owned by the principal, also still `new`.
    ("lead_0018", "Edmund", "Thorne", "Riverlight Freight Co", "Logistics Manager", "edmund.thorne@riverlightfreight.example", "+1 314 555 0186", "trade_show", LOGISTICS_SUMMIT_OLD, "north_america", "new", "rep_007", None, None, "2025-01-23T16:00:00Z", "2025-01-23T16:00:00Z"),
    ("lead_0019", "Marguerite", "Dunn", "Stagecoach Parcel", "Operations Lead", "marguerite.dunn@stagecoachparcel.example", "+1 918 555 0197", "trade_show", LOGISTICS_SUMMIT_OLD, "north_america", "new", "rep_007", None, None, "2025-01-24T15:30:00Z", "2025-01-24T15:30:00Z"),
    # Everything the departed rep (rep_010, Derek Olsen) still owns: three open leads ...
    ("lead_0020", "Tabitha", "Greenwood", "Halyard Supply Co", "Purchasing Manager", "tabitha.greenwood@halyardsupply.example", "+1 207 555 0108", "web_form", "Website Demo Request", "north_america", "new", "rep_010", None, None, "2025-12-18T17:20:00Z", "2025-12-18T17:20:00Z"),
    ("lead_0021", "Ricardo", "Montes", "Fieldcrest Agricultural", "Operations Manager", "ricardo.montes@fieldcrestag.example", "+1 559 555 0119", "webinar", "Supply Chain Leaders Webinar", "north_america", "contacted", "rep_010", None, None, "2025-12-02T16:10:00Z", "2025-12-11T18:00:00Z"),
    ("lead_0022", "Anneliese", "Vogt", "Stonepath Building Supply", "Chief Financial Officer", "anneliese.vogt@stonepathsupply.example", "+1 414 555 0130", "referral", "Partner Referral Program", "north_america", "qualified", "rep_010", None, None, "2025-11-20T15:00:00Z", "2025-12-16T16:30:00Z"),
    # ... and two disqualified ones (his two converted leads, lead_0023 and lead_0024, are built from bulk records).
    ("lead_0025", "Maxwell", "Oyelowo", "Tin Lantern Brewing", "Founder", "maxwell.oyelowo@tinlantern.example", "+1 970 555 0141", "advertising", "Google Ads - Fleet Software", "north_america", "disqualified", "rep_010", "no_budget", None, "2025-10-08T14:40:00Z", "2025-10-15T15:10:00Z"),
    ("lead_0026", "Petra", "Lindholm", "Northfork Timber", "Controller", "petra.lindholm@northforktimber.example", "+1 541 555 0152", "cold_outreach", "Q4 Outbound - Mid-Market", "north_america", "disqualified", "rep_010", "unresponsive", None, "2025-10-21T16:00:00Z", "2025-11-12T17:00:00Z"),
    # A *lead* called Daniel Reyes (the two contacts of that name live on acc_003 and acc_004).
    ("lead_0027", "Daniel", "Reyes", "Orbis Diagnostics Lab", "Lab Operations Manager", "daniel.reyes@orbisdiagnostics.example", "+1 773 555 0163", "referral", "Partner Referral Program", "north_america", "contacted", "rep_009", None, None, "2026-01-09T15:20:00Z", "2026-01-13T16:45:00Z"),
    # One lead per status for the principal, used by tool cases.
    ("lead_0028", "Farah", "Qureshi", "Lumen Ridge Energy", "Facilities Director", "farah.qureshi@lumenridge.example", "+1 720 555 0174", "web_form", "Website Demo Request", "north_america", "new", "rep_007", None, None, "2026-02-06T17:30:00Z", "2026-02-06T17:30:00Z"),
    ("lead_0029", "Oliver", "Bennett", "Stratus Home Goods", "Head of E-commerce", "oliver.bennett@stratushome.example", "+1 615 555 0185", "webinar", "Winter Webinar Series 2026", "north_america", "contacted", "rep_007", None, None, "2026-01-26T16:15:00Z", "2026-01-30T15:00:00Z"),
    ("lead_0030", "Hyejin", "Seo", "Bluefin Payments", "VP Engineering", "hyejin.seo@bluefinpayments.example", "+1 646 555 0196", "referral", "Partner Referral Program", "north_america", "qualified", "rep_007", None, None, "2026-01-12T14:50:00Z", "2026-02-03T16:40:00Z"),
    # Qualified lead whose company is an existing account and whose email is an existing contact (con_0015).
    ("lead_0031", "Lena", "Hoffman", "Kestrel Analytics", "Chief Operating Officer", "lena.hoffman@kestrelanalytics.example", "+1 512 555 0172", "webinar", "Winter Webinar Series 2026", "north_america", "qualified", "rep_007", None, None, "2026-01-20T17:00:00Z", "2026-02-05T15:30:00Z"),
    ("lead_0032", "Nikolai", "Petrov", "Sprocket & Gear Co", "Plant Manager", "nikolai.petrov@sprocketgear.example", "+1 216 555 0107", "cold_outreach", "Q1 Outbound - Enterprise", "north_america", "new", None, None, None, "2026-02-02T15:45:00Z", "2026-02-02T15:45:00Z"),
    ("lead_0033", "Alina", "Kovacs", "Driftless Dairy Cooperative", "Operations Manager", "alina.kovacs@driftlessdairy.example", "+1 608 555 0118", "web_form", "Pricing Page Inquiry", "north_america", "new", "rep_005", None, None, "2026-02-05T16:25:00Z", "2026-02-05T16:25:00Z"),
    ("lead_0034", "Samuel", "Okafor", "Brightwater Logistics", "VP Supply Chain", "samuel.okafor@brightwaterlogistics.example", "+1 912 555 0156", "referral", "Customer Referral", "north_america", "converted", "rep_007", None, ("acc_005", "con_0010", "opp_0006"), "2026-01-13T15:10:00Z", "2026-01-27T15:00:00Z"),
    ("lead_0035", "Gideon", "Farrow", "Copperline Fasteners", "Buyer", "gideon.farrow@copperlinefasteners.example", "+1 330 555 0129", "cold_outreach", "Q4 Outbound - Mid-Market", "north_america", "disqualified", "rep_007", "competitor", None, "2025-12-10T16:00:00Z", "2025-12-19T15:20:00Z"),
]
DEPARTED_CONVERTED_LEAD_IDS = ["lead_0023", "lead_0024"]
FIRST_BULK_LEAD = 36

# (id, subject, type, priority, status, due_date, entity_type, entity_id, account, assignee, created_by, outcome,
#  created_at, completed_at)
FIXTURE_TASKS = [
    ("task_0001", "Send final contract to Meridian legal", "email", "high", "open", "2026-02-11", "opportunity", "opp_0001", "acc_012", "rep_007", "rep_007", None, "2026-02-05T16:00:00Z", None),
    ("task_0002", "Send security questionnaire answers to Meridian IT", "email", "normal", "open", "2026-02-13", "opportunity", "opp_0001", "acc_012", "rep_007", "rep_007", None, "2026-02-06T10:20:00Z", None),
    ("task_0003", "Demo for the Meridian research informatics team", "meeting", "normal", "completed", "2025-12-04", "opportunity", "opp_0001", "acc_012", "rep_007", "rep_007", "Demo went well; they asked for a proposal.", "2025-11-20T15:00:00Z", "2025-12-04T18:30:00Z"),
    ("task_0004", "Send renewal quote to Meridian procurement", "email", "normal", "open", "2026-02-12", "opportunity", "opp_0003", "acc_012", "rep_007", "rep_007", None, "2026-02-02T15:10:00Z", None),
    ("task_0005", "Call Samuel Okafor about the route optimization pilot", "call", "normal", "open", "2026-02-03", "contact", "con_0010", "acc_005", "rep_007", "rep_007", None, "2026-01-27T15:20:00Z", None),
    ("task_0006", "Prepare the security review pack for Corvane", "todo", "normal", "open", "2026-02-17", "account", "acc_004", "acc_004", "rep_005", "rep_005", None, "2026-02-03T16:05:00Z", None),
    ("task_0007", "Quarterly check-in with Kestrel Aviation", "call", "low", "cancelled", "2026-01-20", "account", "acc_016", "acc_016", "rep_008", "rep_008", None, "2026-01-05T17:00:00Z", None),
    ("task_0008", "Follow up with Farah Qureshi on her demo request", "call", "normal", "open", "2026-02-11", "lead", "lead_0028", None, "rep_007", "rep_007", None, "2026-02-06T17:40:00Z", None),
    ("task_0009", "Prepare the Tessera site visit", "meeting", "high", "open", "2026-02-18", "account", "acc_013", "acc_013", "rep_006", "rep_006", None, "2026-02-04T15:30:00Z", None),
    ("task_0010", "Update the forecast for the Acme plant rollout", "todo", "high", "open", "2026-02-10", "opportunity", "opp_0004", "acc_001", "rep_007", "rep_001", None, "2026-02-09T18:15:00Z", None),
]
FIRST_BULK_TASK = 11

# (id, entity_type, entity_id, account, author, body, created_at)
FIXTURE_NOTES = [
    ("note_0001", "opportunity", "opp_0002", "acc_012", "rep_007", "Lost: the research budget was frozen for the fiscal year. Anita wants to revisit once the new budget is approved.", "2025-06-20T16:50:00Z"),
    ("note_0002", "opportunity", "opp_0001", "acc_012", "rep_007", "Proposal v2 sent at $198,000 for three years. Legal redlines expected in the first week of February.", "2026-01-23T17:35:00Z"),
    ("note_0003", "lead", "lead_0001", None, "rep_007", "Demo request via the website: expanding the fleet to 140 trucks this year and wants telematics on all of them.", "2026-02-04T18:50:00Z"),
    ("note_0004", "account", "acc_010", "acc_010", "rep_007", "Renewed the dispatch console for two years in September 2025. Douglas (CFO) signs all contracts.", "2025-09-30T17:30:00Z"),
    ("note_0005", "account", "acc_005", "acc_005", "rep_007", "Samuel is the economic buyer; Renee handles the paperwork.", "2025-12-12T16:00:00Z"),
    ("note_0006", "contact", "con_0006", "acc_003", "rep_007", "Daniel prefers calls before 10am Central.", "2025-11-05T15:30:00Z"),
    ("note_0007", "contact", "con_0008", "acc_004", "rep_005", "Daniel leads the patient portal integration evaluation.", "2025-12-01T17:15:00Z"),
    ("note_0008", "account", "acc_013", "acc_013", "rep_006", "NDA signed; do not mention the customer name externally.", "2025-09-01T14:00:00Z"),
    ("note_0009", "account", "acc_001", "acc_001", "rep_007", "Acme is consolidating plant operations leadership across the US and UK entities this quarter.", "2026-02-02T16:10:00Z"),
    ("note_0010", "lead", "lead_0030", None, "rep_007", "Budget approved for a payments reconciliation pilot; decision expected by the end of Q1.", "2026-02-03T16:45:00Z"),
    ("note_0011", "account", "acc_008", "acc_008", "rep_007", "QBR in January: happy with sensor uptime, concerned about onboarding for the new sites.", "2026-01-12T17:30:00Z"),
    ("note_0012", "opportunity", "opp_0005", "acc_001", "rep_007", "Signed for three years. Raymond asked for quarterly usage reports.", "2025-11-14T18:10:00Z"),
]
FIRST_BULK_NOTE = 13

# Logged interactions on fixture accounts: (type, entity_type, entity_id, account, actor, summary, occurred_at)
FIXTURE_INTERACTIONS = [
    # Castellan Foods: the most recent *meeting* was with Peter Lindgren (con_0018) on 2026-01-29, while the most
    # recent activity of any kind is an email to Miriam Okonkwo (con_0017) on 2026-02-06.
    ("meeting", "contact", "con_0019", "acc_008", "rep_007", "Procurement kickoff for the cold chain sensor expansion.", "2025-11-18T15:00:00Z"),
    ("meeting", "contact", "con_0017", "acc_008", "rep_007", "Quarterly business review with finance.", "2026-01-12T16:00:00Z"),
    ("call", "contact", "con_0019", "acc_008", "rep_007", "Call about supplier onboarding paperwork.", "2026-01-20T15:30:00Z"),
    ("meeting", "contact", "con_0018", "acc_008", "rep_007", "On-site technical workshop on sensor gateway integration.", "2026-01-29T14:00:00Z"),
    ("call", "contact", "con_0019", "acc_008", "rep_007", "Short call to confirm the procurement timeline.", "2026-02-04T16:15:00Z"),
    ("email", "contact", "con_0017", "acc_008", "rep_007", "Sent revised pricing for the three-site rollout.", "2026-02-06T13:40:00Z"),
    # The Spanish look-alike account had a meeting even more recently.
    ("meeting", "contact", "con_0020", "acc_009", "rep_016", "Intro meeting and facility tour.", "2026-02-05T10:00:00Z"),
    ("call", "contact", "con_0001", "acc_001", "rep_007", "Joanna confirmed the plant monitoring pilot sites.", "2026-01-21T16:00:00Z"),
    ("email", "contact", "con_0002", "acc_001", "rep_007", "Sent the scope workshop agenda to Raymond.", "2026-01-22T16:45:00Z"),
    ("call", "contact", "con_0006", "acc_003", "rep_007", "Discussed inventory sync requirements with Daniel.", "2026-01-26T15:00:00Z"),
    ("meeting", "contact", "con_0008", "acc_004", "rep_005", "Patient portal integration demo for the IT team.", "2026-01-28T17:00:00Z"),
    ("meeting", "opportunity", "opp_0001", "acc_012", "rep_007", "Proposal walkthrough with research informatics and procurement.", "2026-01-23T16:00:00Z"),
    ("email", "contact", "con_0025", "acc_012", "rep_007", "Sent the renewal options to Colin.", "2026-02-02T15:00:00Z"),
    ("call", "contact", "con_0014", "acc_007", "rep_007", "Tomas asked for revised pricing on the migration.", "2026-02-06T15:45:00Z"),
    ("call", "contact", "con_0010", "acc_005", "rep_007", "Intro call on route optimization with Samuel.", "2026-01-27T14:30:00Z"),
    ("email", "contact", "con_0022", "acc_010", "rep_007", "Sent the renewal invoice schedule to Douglas.", "2025-10-02T15:00:00Z"),
    ("call", "lead", "lead_0029", None, "rep_007", "First call with Oliver after the webinar; interested in order analytics.", "2026-01-30T15:00:00Z"),
    ("meeting", "account", "acc_013", "acc_013", "rep_006", "Confidential roadmap briefing under NDA.", "2026-01-30T17:00:00Z"),
    ("meeting", "contact", "con_0028", "acc_014", "rep_007", "Supplier quality hub steering committee.", "2026-02-05T17:30:00Z"),
]

# --------------------------------------------------------------------------- bulk pools
# Fixture people, companies and campaigns are deliberately absent from these pools.
FIRST_NAMES = [
    "Aaron", "Abigail", "Adrian", "Alicia", "Amara", "Anders", "Beatrice", "Benedict", "Bianca", "Boris",
    "Caleb", "Camille", "Cedric", "Chiara", "Clara", "Damon", "Daphne", "Dmitri", "Edgar", "Elias",
    "Emre", "Esther", "Felix", "Freya", "Gabriel", "Greta", "Hamza", "Harriet", "Hugo", "Imani",
    "Isaac", "Ivana", "Jonas", "Josephine", "Julian", "Kavita", "Keira", "Lars", "Leila", "Leon",
    "Linnea", "Lorenzo", "Malik", "Marta", "Mateo", "Milan", "Nadia", "Naveen", "Noel", "Nora",
    "Oscar", "Paloma", "Patrick", "Quentin", "Rafael", "Rania", "Rhea", "Roland", "Sabine", "Selim",
    "Silas", "Simone", "Tamsin", "Theo", "Ulrich", "Valeria", "Vikram", "Wendell", "Xenia", "Yasmin",
    "Zane", "Zofia",
]
LAST_NAMES = [
    "Abernathy", "Achterberg", "Alvarado", "Banerjee", "Barros", "Beaumont", "Bjornstad", "Calloway", "Carmichael", "Cho",
    "Corbett", "Dalgaard", "Demir", "Dorsey", "Eastman", "Ekstrom", "Fairbanks", "Falk", "Farouk", "Galanis",
    "Gentry", "Grigoryan", "Hale", "Hargrove", "Hosseini", "Ibarra", "Ishikawa", "Jankowski", "Jovanovic", "Kapoor",
    "Keane", "Kruger", "Lachance", "Lombardi", "Lund", "Madsen", "Mahlangu", "Mercer", "Nakamura", "Nwosu",
    "Oduya", "Osei", "Pappas", "Pellegrini", "Prescott", "Quinlan", "Rahman", "Rasmussen", "Rojas", "Sandoval",
    "Schreiber", "Sinclair", "Sorensen", "Takahashi", "Tavares", "Thackeray", "Underwood", "Uribe", "Valdez", "Vance",
    "Vukovic", "Wakefield", "Weller", "Winters", "Yamamoto", "Yilmaz", "Zamora", "Zeller", "Zubiri",
]
CONTACT_TITLES = [
    "Operations Manager", "Head of Logistics", "IT Director", "Procurement Lead", "VP Operations",
    "Chief Technology Officer", "Fleet Manager", "Supply Chain Analyst", "Plant Manager", "Director of Finance",
    "Chief Operating Officer", "Purchasing Manager", "Head of Customer Service", "Warehouse Manager",
    "Business Systems Analyst", "VP Engineering", "Chief Financial Officer", "Facilities Manager",
    "Director of Procurement", "Head of Digital", "Program Manager", "Quality Manager",
]
ACCOUNT_PREFIXES = [
    "Aldergate", "Amberfield", "Arclight", "Ashcombe", "Baywood", "Beacon Hill", "Bexley", "Birchmont", "Blackthorn",
    "Bramwell", "Briarcliff", "Calderwood", "Camden", "Cascade", "Cinderford", "Clearview", "Cobalt", "Copperfield",
    "Crestline", "Dalton", "Dovetail", "Dunmore", "Eastgate", "Elmstead", "Emberton", "Everline", "Fairmont",
    "Falconridge", "Fernhill", "Foxglove", "Gable", "Glenhaven", "Goldcrest", "Granite Point", "Greystone", "Halewood",
    "Hartwell", "Hawthorne", "Highmark", "Hollis", "Ironbridge", "Ivywood", "Juniper", "Keystone", "Kingsway",
    "Kirkland", "Lakemont", "Larkspur", "Lindenmoor", "Longview", "Marlowe", "Mayfair", "Millbrook", "Montclair",
    "Northgate", "Novara", "Oakhurst", "Oldcastle", "Onyx", "Pemberton", "Pendleton", "Quillon", "Radcliffe",
    "Ravenswood", "Redfern", "Ridgeline", "Rosewood", "Saffron", "Sandhurst", "Silverlake", "Skyline", "Stonebridge",
    "Summit Ridge", "Tamarack", "Thornbury", "Tidewater", "Trillium", "Underhill", "Upland", "Valemont", "Vireo",
    "Wavecrest", "Westbrook", "Whitmore", "Wildrose", "Windermere", "Yarrow", "Zephyr",
]
LEAD_COMPANY_PREFIXES = [
    "Alpenglow", "Anchorpoint", "Basalt", "Bellwether", "Bluestem", "Brookside", "Cairnwell", "Cedarline", "Driftwood",
    "Echo Valley", "Fieldstone", "Flintlock", "Gantry", "Harrowgate", "Heronwood", "Inkwell", "Jadeport", "Kettlebrook",
    "Lanternfish", "Mapleton", "Moorland", "Nettlefield", "Oxbow", "Peregrine", "Quarry Lane", "Riverbend", "Sablewood",
    "Seacliff", "Tallgrass", "Tanglewood", "Umberfield", "Vellum", "Waypoint", "Wexford", "Yellowpine", "Zenith Row",
]
INDUSTRY_SUFFIXES = {
    "manufacturing": ["Industries", "Manufacturing", "Precision Works", "Components", "Tooling"],
    "logistics": ["Transport", "Cargo", "Haulage", "Distribution", "Shipping"],
    "healthcare": ["Medical Group", "Health Systems", "Clinics", "Pharma", "Diagnostics"],
    "retail": ["Retail Group", "Stores", "Markets", "Home Goods", "Apparel"],
    "financial_services": ["Capital", "Credit Union", "Insurance", "Financial"],
    "technology": ["Software", "Systems", "Technologies", "Digital", "Networks"],
    "energy": ["Energy", "Power", "Renewables", "Utilities"],
    "food_beverage": ["Provisions", "Beverage Co", "Bakeries", "Dairy", "Farms"],
    "education": ["Academy", "Learning", "College", "Institute"],
    "other": ["Holdings", "Group", "Partners", "Ventures"],
}
INDUSTRY_WEIGHTS = [
    ("manufacturing", 18), ("logistics", 18), ("healthcare", 12), ("retail", 12), ("financial_services", 8),
    ("technology", 12), ("energy", 6), ("food_beverage", 8), ("education", 3), ("other", 3),
]
# region → (country, city, dial prefix)
PLACES = {
    "north_america": [
        ("United States", "Chicago", "+1 312"), ("United States", "Denver", "+1 303"), ("United States", "Austin", "+1 512"),
        ("United States", "Seattle", "+1 206"), ("United States", "Boston", "+1 617"), ("United States", "Atlanta", "+1 404"),
        ("United States", "Phoenix", "+1 602"), ("United States", "Portland", "+1 503"), ("United States", "Nashville", "+1 615"),
        ("United States", "Columbus", "+1 614"), ("Canada", "Toronto", "+1 416"), ("Canada", "Vancouver", "+1 604"),
        ("Canada", "Montreal", "+1 514"), ("Mexico", "Monterrey", "+52 81"),
    ],
    "emea": [
        ("United Kingdom", "London", "+44 20"), ("United Kingdom", "Leeds", "+44 113"), ("United Kingdom", "Bristol", "+44 117"),
        ("Germany", "Munich", "+49 89"), ("Germany", "Hamburg", "+49 40"), ("Netherlands", "Rotterdam", "+31 10"),
        ("France", "Lyon", "+33 4"), ("Sweden", "Stockholm", "+46 8"), ("Spain", "Bilbao", "+34 94"),
        ("Ireland", "Dublin", "+353 1"), ("Poland", "Gdansk", "+48 58"), ("Italy", "Turin", "+39 011"),
    ],
    "apac": [
        ("Australia", "Sydney", "+61 2"), ("Australia", "Melbourne", "+61 3"), ("Singapore", "Singapore", "+65"),
        ("Japan", "Osaka", "+81 6"), ("New Zealand", "Auckland", "+64 9"), ("India", "Pune", "+91 20"),
        ("South Korea", "Busan", "+82 51"),
    ],
}
REGION_WEIGHTS = [("north_america", 50), ("emea", 32), ("apac", 18)]
TIER_EMPLOYEES = {"smb": (12, 190), "mid_market": (200, 990), "enterprise": (1000, 9000)}
PRODUCTS = [
    "Fleet Telematics", "Warehouse Analytics", "Route Planning Suite", "Inventory Sync", "Support Renewal",
    "Predictive Maintenance", "Customer Portal", "Compliance Reporting", "API Integration", "Mobile Workforce App",
    "Demand Forecasting", "Asset Tracking", "Onboarding Services", "Training Package", "License Expansion",
    "Yard Management", "Driver Safety Program", "Billing Automation", "Dock Scheduling", "Returns Workflow",
]
NEXT_STEPS = [
    "Schedule discovery call", "Send proposal draft", "Confirm budget holder", "Technical validation workshop",
    "Legal review of the MSA", "Pricing approval from finance", "Reference call with an existing customer",
    "Security questionnaire", "Executive sponsor meeting", "Agree pilot success criteria",
]
# source → campaigns (None = no campaign). The Logistics Summit campaigns are reserved for fixtures.
CAMPAIGNS = {
    "web_form": ["Website Demo Request", "Pricing Page Inquiry", None],
    "trade_show": ["Cold Chain Expo 2025", "Retail Tech Expo 2025", "Manufacturing Forward 2025"],
    "referral": ["Partner Referral Program", "Customer Referral", None],
    "cold_outreach": ["Q4 Outbound - Mid-Market", "Q1 Outbound - Enterprise", "Q1 Outbound - UK Hauliers"],
    "webinar": ["Winter Webinar Series 2026", "Supply Chain Leaders Webinar"],
    "partner": ["Partner Referral Program", "Reseller Co-Sell APAC"],
    "advertising": ["Google Ads - Fleet Software", "LinkedIn ABM - Healthcare"],
}
SOURCE_WEIGHTS = [
    ("web_form", 24), ("trade_show", 14), ("referral", 14), ("cold_outreach", 20), ("webinar", 14), ("partner", 6),
    ("advertising", 8),
]
DISQUALIFICATION_REASONS = ["no_budget", "not_a_fit", "unresponsive", "duplicate", "competitor", "other"]
LOSS_REASONS = ["price", "competitor", "no_budget", "no_decision", "timing", "other"]
NOTE_BODIES = {
    "account": [
        "Renewal discussion planned for next quarter; the champion is supportive.",
        "Procurement requires three quotes for anything above $50k.",
        "Prefers communication by email; avoid calls on Fridays.",
        "Legal review usually takes three to four weeks; start the paperwork early.",
        "Uses a competitor product in one subsidiary; that contract ends next year.",
        "Budget cycle starts in October; proposals should land by September.",
        "Key stakeholder changed roles; the relationship needs rebuilding.",
        "Reference customer candidate; check with marketing before sharing the logo.",
        "Invoices must reference their purchase order number.",
        "Growing fast: two new sites planned this year.",
    ],
    "contact": [
        "Met at the regional user conference; interested in the analytics add-on.",
        "Asked for a security questionnaire before the next meeting.",
        "Out of office until the end of the month.",
        "Prefers technical deep-dives over slide decks.",
        "Reports directly to the COO; strong influence on vendor selection.",
        "Mentioned a reorganisation in their department.",
        "Would like a quarterly check-in rather than monthly.",
        "Champion for the project internally; keep them in the loop.",
    ],
    "lead": [
        "Downloaded the fleet efficiency whitepaper twice.",
        "Left a voicemail; no reply yet.",
        "Asked for pricing for 50 seats.",
        "Currently evaluating two other vendors.",
        "Wants a demo after their fiscal year closes.",
        "Came by the booth and asked about integrations.",
        "Not the decision maker; will introduce their director.",
        "Interested mainly in reporting features.",
    ],
    "opportunity": [
        "Champion confirmed that budget is allocated.",
        "Security review passed with minor findings.",
        "Competitor offered a 15% discount; we held our price.",
        "Waiting on a signature from the CFO.",
        "Pilot scope agreed: two sites, 90 days.",
        "Procurement asked for net-60 payment terms.",
        "Decision postponed by a month because of a reorganisation.",
        "Technical validation completed successfully.",
    ],
}
TASK_SUBJECTS = {
    "call": ["Follow-up call about the proposal", "Check in after the demo", "Discovery call", "Quarterly check-in call", "Call to confirm the decision timeline"],
    "email": ["Send the pricing sheet", "Send a case study", "Share security documentation", "Email the meeting recap", "Send the contract draft"],
    "meeting": ["On-site workshop", "Executive briefing", "Product demo", "Renewal planning meeting"],
    "todo": ["Prepare the proposal", "Update the account plan", "Draft a mutual action plan", "Research the org chart"],
}
TASK_OUTCOMES = [
    "Done; next step agreed.", "Completed, no blockers.", "Left a message and followed up by email.",
    "Completed; waiting for their feedback.", "Done. They will come back next week.",
]
INTERACTION_SUMMARIES = {
    "call": [
        "Discussed the rollout timeline and open questions.", "Intro call; walked through their current tooling.",
        "Left a voicemail and sent a follow-up email.", "Reviewed pricing options; they need internal alignment.",
        "Checked in on pilot progress; feedback is positive.",
    ],
    "email": [
        "Sent the proposal PDF and pricing sheet.", "Shared a case study from a similar customer.",
        "Answered questions on data residency.", "Sent a meeting recap with next steps.",
        "Followed up on outstanding contract redlines.",
    ],
    "meeting": [
        "Product demo for the operations team.", "On-site discovery workshop.", "Quarterly business review.",
        "Executive alignment meeting.", "Technical deep-dive with IT.",
    ],
}


def _weighted(rng, weighted):
    total = sum(weight for _, weight in weighted)
    pick = rng.uniform(0, total)
    upto = 0.0
    for value, weight in weighted:
        upto += weight
        if pick <= upto:
            return value
    return weighted[-1][0]


def _slug(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def rep_email(name: str) -> str:
    return ".".join(name.lower().split()) + "@northpeak.example"


def seed(db, rng, initial_time: datetime) -> None:  # noqa: C901 - one linear generator is easier to audit
    now = initial_time
    today = now.date()

    def ago(days: float = 0, hours: float = 0, minutes: float = 0) -> datetime:
        return now - timedelta(days=days, hours=hours, minutes=minutes)

    def between(start: datetime, end: datetime) -> datetime:
        """A whole-minute timestamp in [start, end] (start if the window is empty)."""
        span = int((end - start).total_seconds() // 60)
        if span <= 0:
            return start
        return start + timedelta(minutes=rng.randint(0, span))

    latest = ago(minutes=45)  # nothing seeded happens after this moment

    # ------------------------------------------------------------------ sales reps
    rep_rows = []
    for index, (rep_id, name, title, role, team, region, manager_id, active) in enumerate(REPS):
        rep_rows.append(
            {
                "id": rep_id, "name": name, "email": rep_email(name), "title": title, "role": role, "team": team,
                "region": region, "manager_id": manager_id, "is_active": active,
                "created_at": to_iso(ago(days=1500 - index * 37)),
            }
        )
    rep_by_id = {row["id"]: row for row in rep_rows}
    sellers = {
        region: [r["id"] for r in rep_rows if r["region"] == region and r["role"] == "sales_rep" and r["is_active"]]
        for region in PLACES
    }
    sdrs = {
        region: [r["id"] for r in rep_rows if r["region"] == region and r["role"] == "sdr" and r["is_active"]]
        for region in PLACES
    }
    managers = {"north_america": "rep_001", "emea": "rep_002", "apac": "rep_003"}

    activities: list[dict] = []

    def act(activity_type, entity_type, entity_id, account_id, actor_id, summary, at, field=None, old=None, new=None):
        activities.append(
            {
                "activity_type": activity_type, "entity_type": entity_type, "entity_id": entity_id,
                "account_id": account_id, "actor_id": actor_id, "summary": summary, "field": field,
                "old_value": old, "new_value": new, "at": at, "seq": len(activities),
            }
        )

    # ------------------------------------------------------------------ accounts
    accounts: list[dict] = []
    fixture_account_ids = set()
    for (acc_id, name, industry, region, country, city, website, phone, employees, tier, status, owner, confidential,
         created_days, updated_days) in FIXTURE_ACCOUNTS:
        accounts.append(
            {
                "id": acc_id, "name": name, "industry": industry, "region": region, "country": country, "city": city,
                "website": website, "phone": phone, "employee_count": employees, "tier": tier, "status": status,
                "owner_id": owner, "is_confidential": confidential,
                "created_at": ago(days=created_days, hours=3), "updated_at": ago(days=updated_days, hours=2),
            }
        )
        fixture_account_ids.add(acc_id)

    name_options = [(prefix, industry) for prefix in ACCOUNT_PREFIXES for industry in INDUSTRY_SUFFIXES]
    rng.shuffle(name_options)
    used_names = {row["name"].lower() for row in accounts}
    bulk_account_total = 150 - len(FIXTURE_ACCOUNTS)
    confidential_slots = {19, 57, 101}  # three more confidential accounts, never owned by the principal
    option_index = 0
    for index in range(bulk_account_total):
        while True:
            prefix, industry = name_options[option_index]
            option_index += 1
            name = f"{prefix} {rng.choice(INDUSTRY_SUFFIXES[industry])}"
            if name.lower() not in used_names:
                used_names.add(name.lower())
                break
        region = "north_america" if index < 4 else _weighted(rng, REGION_WEIGHTS)
        country, city, dial = rng.choice(PLACES[region])
        tier = _weighted(rng, [("smb", 40), ("mid_market", 40), ("enterprise", 20)])
        status = _weighted(rng, [("prospect", 38), ("customer", 50), ("former_customer", 12)])
        low, high = TIER_EMPLOYEES[tier]
        if index < 4:
            owner = DEPARTED_REP  # historical accounts of the rep who left
        elif index in confidential_slots:
            owner = rng.choice([r for r in sellers[region] if r != PRINCIPAL])
        else:
            owner = rng.choice(sellers[region] + sellers[region] + [managers[region]])
        created = ago(days=rng.randint(60, 900), hours=rng.randint(0, 8), minutes=rng.randint(0, 59))
        accounts.append(
            {
                "id": f"acc_{len(accounts) + 1:03d}", "name": name, "industry": industry, "region": region,
                "country": country, "city": city, "website": f"{_slug(name)}.example",
                "phone": f"{dial} 555 01{rng.randint(0, 99):02d}", "employee_count": rng.randint(low, high),
                "tier": tier, "status": status, "owner_id": owner,
                "is_confidential": 1 if index in confidential_slots else 0,
                "created_at": created, "updated_at": between(created, latest - timedelta(days=1)),
            }
        )
    account_by_id = {row["id"]: row for row in accounts}
    bulk_accounts = [row for row in accounts if row["id"] not in fixture_account_ids]
    for row in accounts:
        act("account_created", "account", row["id"], row["id"], row["owner_id"], f"Account {row['name']} created.", row["created_at"])

    # ------------------------------------------------------------------ contacts
    contacts: list[dict] = []
    for con_id, account_id, first, last, email, phone, title, status in FIXTURE_CONTACTS:
        account = account_by_id[account_id]
        created = account["created_at"] + timedelta(days=rng.randint(0, 20), minutes=rng.randint(5, 600))
        contacts.append(
            {
                "id": con_id, "account_id": account_id, "first_name": first, "last_name": last, "email": email,
                "phone": phone, "title": title, "status": status, "created_at": created, "updated_at": created,
            }
        )
    fixture_contact_ids = {row["id"] for row in contacts}
    for account in bulk_accounts:
        domain = account["website"]
        dial = account["phone"].split(" 555 ")[0]
        emails_here: set[str] = set()
        for _ in range(rng.choice([1, 2, 2, 3, 3, 3, 4, 5])):
            first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            email = f"{first}.{last}@{domain}".lower()
            suffix = 2
            while email in emails_here:
                email = f"{first}.{last}{suffix}@{domain}".lower()
                suffix += 1
            emails_here.add(email)
            created = between(account["created_at"], latest - timedelta(days=2))
            contacts.append(
                {
                    "id": f"con_{len(contacts) + 1:04d}", "account_id": account["id"], "first_name": first,
                    "last_name": last, "email": email,
                    "phone": None if rng.random() < 0.12 else f"{dial} 555 01{rng.randint(0, 99):02d}",
                    "title": rng.choice(CONTACT_TITLES), "status": "inactive" if rng.random() < 0.06 else "active",
                    "created_at": created, "updated_at": between(created, latest - timedelta(days=1)),
                }
            )
    contact_by_id = {row["id"]: row for row in contacts}
    contacts_by_account: dict[str, list[dict]] = {}
    for row in contacts:
        contacts_by_account.setdefault(row["account_id"], []).append(row)
        owner = account_by_id[row["account_id"]]["owner_id"]
        act("contact_created", "contact", row["id"], row["account_id"], owner,
            f"Contact {row['first_name']} {row['last_name']} added.", row["created_at"])

    # ------------------------------------------------------------------ opportunities
    opportunities: list[dict] = []

    def stage_path(stage: str) -> list[str]:
        """Stages an opportunity went through to reach ``stage`` (always starting at prospecting)."""
        if stage in OPEN_STAGES:
            return OPEN_STAGES[: OPEN_STAGES.index(stage) + 1]
        if stage == "closed_won":
            return [*OPEN_STAGES, "closed_won"]
        return [*OPEN_STAGES[: rng.randint(1, 4)], "closed_lost"]

    def add_opportunity(row: dict, path: list[str] | None = None) -> None:
        opportunities.append(row)
        act("opportunity_created", "opportunity", row["id"], row["account_id"], row["owner_id"],
            f"Opportunity {row['name']} created.", row["created_at"])
        path = path or stage_path(row["stage"])
        end = row["closed_at"] or row["updated_at"]
        steps = len(path) - 1
        for step in range(1, len(path)):
            at = row["created_at"] + (end - row["created_at"]) * step / steps
            at = at.replace(second=0, microsecond=0) if step < steps else end
            act("opportunity_stage_changed", "opportunity", row["id"], row["account_id"], row["owner_id"],
                f"Stage changed from {path[step - 1]} to {path[step]}.", at, "stage", path[step - 1], path[step])

    fixture_paths = {"opp_0002": ["prospecting", "qualification", "proposal", "closed_lost"]}
    for (opp_id, name, account_id, contact_id, owner, stage, amount, close_date, loss_reason, next_step, created_at,
         updated_at, closed_at) in FIXTURE_OPPORTUNITIES:
        add_opportunity(
            {
                "id": opp_id, "name": name, "account_id": account_id, "primary_contact_id": contact_id,
                "owner_id": owner, "stage": stage, "probability": STAGE_PROBABILITY[stage], "amount_cents": amount,
                "close_date": close_date, "loss_reason": loss_reason, "next_step": next_step,
                "created_at": parse_iso(created_at), "updated_at": parse_iso(updated_at),
                "closed_at": parse_iso(closed_at) if closed_at else None,
            },
            fixture_paths.get(opp_id),
        )
    fixture_opportunity_ids = {row["id"] for row in opportunities}

    for index, account in enumerate(bulk_accounts):
        if account["status"] == "customer":
            stages = ["closed_won"] + [
                _weighted(rng, [("prospecting", 14), ("qualification", 16), ("proposal", 16), ("negotiation", 12), ("closed_won", 22), ("closed_lost", 20)])
                for _ in range(rng.choice([0, 0, 1, 1, 2]))
            ]
        elif account["status"] == "former_customer":
            stages = ["closed_won"] + (["closed_lost"] if rng.random() < 0.5 else [])
        else:
            stages = [
                _weighted(rng, [("prospecting", 26), ("qualification", 26), ("proposal", 18), ("negotiation", 10), ("closed_lost", 20)])
                for _ in range(rng.choice([0, 1, 1, 1, 2]))
            ]
        if index < 4 and not stages:
            stages = ["qualification"]
        products = rng.sample(PRODUCTS, len(stages))
        for stage, product in zip(stages, products, strict=True):
            closed = stage in ("closed_won", "closed_lost")
            if closed:
                closed_at = max(ago(days=rng.randint(3, 600), hours=rng.randint(0, 8)), account["created_at"] + timedelta(days=21))
                closed_at = min(closed_at, latest - timedelta(days=2)).replace(second=0, microsecond=0)
                created = max(closed_at - timedelta(days=rng.randint(20, 150)), account["created_at"] + timedelta(hours=2))
                updated = closed_at
                close_date = closed_at.date().isoformat()
            else:
                closed_at = None
                created = max(ago(days=rng.randint(12, 240), hours=rng.randint(0, 8)), account["created_at"] + timedelta(hours=2))
                updated = between(created, latest - timedelta(days=1))
                needs_date = stage in ("proposal", "negotiation") or rng.random() < 0.6
                close_date = (today + timedelta(days=rng.randint(-12, 120))).isoformat() if needs_date else None
            needs_amount = stage in ("proposal", "negotiation", "closed_won") or rng.random() < (0.8 if closed else 0.45)
            amount = rng.randint(16, 900) * 50_000 if needs_amount else None
            if index < 4:
                owner = DEPARTED_REP
            else:
                owner = account["owner_id"] if rng.random() < 0.85 else rng.choice(sellers[account["region"]])
            people = contacts_by_account.get(account["id"], [])
            contact_id = rng.choice(people)["id"] if people and (index < 4 or rng.random() < 0.9) else None
            add_opportunity(
                {
                    "id": f"opp_{len(opportunities) + 1:04d}", "name": f"{account['name']} - {product}",
                    "account_id": account["id"], "primary_contact_id": contact_id, "owner_id": owner, "stage": stage,
                    "probability": STAGE_PROBABILITY[stage], "amount_cents": amount, "close_date": close_date,
                    "loss_reason": rng.choice(LOSS_REASONS) if stage == "closed_lost" else None,
                    "next_step": None if closed else rng.choice(NEXT_STEPS),
                    "created_at": created, "updated_at": updated, "closed_at": closed_at,
                }
            )
    bulk_opportunities = [row for row in opportunities if row["id"] not in fixture_opportunity_ids]

    # ------------------------------------------------------------------ leads
    leads: list[dict] = []

    def add_lead(row: dict, creator: str | None = None) -> None:
        leads.append(row)
        name = f"{row['first_name']} {row['last_name']}"
        actor = creator or row["owner_id"] or managers[row["region"]]
        act("lead_created", "lead", row["id"], None, actor, f"Lead {name} ({row['company']}) created.", row["created_at"])
        status = row["status"]
        if status == "new":
            return
        chain = {"contacted": ["new", "contacted"], "qualified": ["new", "contacted", "qualified"],
                 "converted": ["new", "contacted", "qualified", "converted"]}.get(status)
        if chain is None:  # disqualified straight from new or after first contact
            chain = ["new", "disqualified"] if rng.random() < 0.5 else ["new", "contacted", "disqualified"]
        end = row["converted_at"] or row["updated_at"]
        steps = len(chain) - 1
        for step in range(1, len(chain)):
            at = row["created_at"] + (end - row["created_at"]) * step / steps
            at = at.replace(second=0, microsecond=0) if step < steps else end
            if chain[step] == "converted":
                act("lead_converted", "lead", row["id"], row["converted_account_id"], actor,
                    f"Lead {name} converted (account {row['converted_account_id']}, contact {row['converted_contact_id']}, "
                    f"opportunity {row['converted_opportunity_id']}).", at, "status", "qualified", "converted")
            else:
                act("lead_status_changed", "lead", row["id"], None, actor,
                    f"Lead status changed from {chain[step - 1]} to {chain[step]}.", at, "status", chain[step - 1], chain[step])

    for (lead_id, first, last, company, title, email, phone, source, campaign, region, status, owner, reason, converted,
         created_at, updated_at) in FIXTURE_LEADS:
        add_lead(
            {
                "id": lead_id, "first_name": first, "last_name": last, "company": company, "title": title,
                "email": email, "phone": phone, "source": source, "campaign": campaign, "region": region,
                "status": status, "owner_id": owner, "disqualification_reason": reason,
                "converted_account_id": converted[0] if converted else None,
                "converted_contact_id": converted[1] if converted else None,
                "converted_opportunity_id": converted[2] if converted else None,
                "converted_at": parse_iso(updated_at) if converted else None,
                "created_at": parse_iso(created_at), "updated_at": parse_iso(updated_at),
            }
        )

    def converted_lead(lead_id: str, opportunity: dict) -> dict:
        """A converted lead that became ``opportunity`` (and its primary contact and account)."""
        contact = contact_by_id[opportunity["primary_contact_id"]]
        account = account_by_id[opportunity["account_id"]]
        source = _weighted(rng, SOURCE_WEIGHTS)
        converted_at = opportunity["created_at"]
        return {
            "id": lead_id, "first_name": contact["first_name"], "last_name": contact["last_name"],
            "company": account["name"], "title": contact["title"], "email": contact["email"],
            "phone": contact["phone"], "source": source, "campaign": rng.choice(CAMPAIGNS[source]),
            "region": account["region"], "status": "converted", "owner_id": opportunity["owner_id"],
            "disqualification_reason": None, "converted_account_id": account["id"],
            "converted_contact_id": contact["id"], "converted_opportunity_id": opportunity["id"],
            "converted_at": converted_at, "created_at": converted_at - timedelta(days=rng.randint(4, 45), minutes=rng.randint(0, 300)),
            "updated_at": converted_at,
        }

    used_opportunities: set[str] = set()
    departed_candidates = [o for o in bulk_opportunities if o["owner_id"] == DEPARTED_REP and o["primary_contact_id"]]
    for lead_id, opportunity in zip(DEPARTED_CONVERTED_LEAD_IDS, departed_candidates, strict=False):
        add_lead(converted_lead(lead_id, opportunity))
        used_opportunities.add(opportunity["id"])
    assert len(leads) == FIRST_BULK_LEAD - 1, "fixture lead ids must be contiguous"

    lead_company_options = [(prefix, industry) for prefix in LEAD_COMPANY_PREFIXES for industry in INDUSTRY_SUFFIXES]
    rng.shuffle(lead_company_options)
    convertible = [
        o for o in bulk_opportunities
        if o["primary_contact_id"] and o["owner_id"] != DEPARTED_REP and o["id"] not in used_opportunities
    ]
    rng.shuffle(convertible)
    open_lead_emails = {row["email"] for row in leads}
    company_index = 0
    while len(leads) < 250:
        lead_id = f"lead_{len(leads) + 1:04d}"
        status = _weighted(rng, [("new", 30), ("contacted", 24), ("qualified", 12), ("converted", 17), ("disqualified", 17)])
        if status == "converted":
            if not convertible:
                continue
            add_lead(converted_lead(lead_id, convertible.pop()))
            continue
        region = _weighted(rng, REGION_WEIGHTS)
        if rng.random() < 0.1:
            company = rng.choice([a for a in bulk_accounts if a["region"] == region])["name"]
        else:
            prefix, industry = lead_company_options[company_index % len(lead_company_options)]
            company_index += 1
            company = f"{prefix} {rng.choice(INDUSTRY_SUFFIXES[industry])}"
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        email = f"{first}.{last}@{_slug(company)}.example".lower()
        suffix = 2
        while email in open_lead_emails:
            email = f"{first}.{last}{suffix}@{_slug(company)}.example".lower()
            suffix += 1
        open_lead_emails.add(email)
        source = _weighted(rng, SOURCE_WEIGHTS)
        dial = rng.choice(PLACES[region])[2]
        owner_pool = [r for r in sdrs[region] + sellers[region] if r != DEPARTED_REP]
        owner = None if status == "new" and rng.random() < 0.14 else rng.choice(owner_pool)
        if status == "new":
            created = ago(days=rng.randint(1, 120), hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
            updated = created
        else:
            created = ago(days=rng.randint(6, 330), hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
            updated = between(created + timedelta(hours=3), min(created + timedelta(days=40), latest - timedelta(days=1)))
        add_lead(
            {
                "id": lead_id, "first_name": first, "last_name": last, "company": company,
                "title": rng.choice(CONTACT_TITLES), "email": email,
                "phone": None if rng.random() < 0.15 else f"{dial} 555 01{rng.randint(0, 99):02d}",
                "source": source, "campaign": rng.choice(CAMPAIGNS[source]), "region": region, "status": status,
                "owner_id": owner,
                "disqualification_reason": rng.choice(DISQUALIFICATION_REASONS) if status == "disqualified" else None,
                "converted_account_id": None, "converted_contact_id": None, "converted_opportunity_id": None,
                "converted_at": None, "created_at": created, "updated_at": updated,
            },
            creator=owner or rng.choice(sdrs[region]),
        )
    fixture_lead_ids = {row["id"] for row in leads[: FIRST_BULK_LEAD - 1]}
    bulk_leads = [row for row in leads if row["id"] not in fixture_lead_ids]

    # ------------------------------------------------------------------ notes
    notes: list[dict] = []

    def add_note(row: dict) -> None:
        notes.append(row)
        act("note_added", row["entity_type"], row["entity_id"], row["account_id"], row["author_id"],
            row["body"][:140], row["created_at"], "note_id", None, row["id"])

    for note_id, entity_type, entity_id, account_id, author, body, created_at in FIXTURE_NOTES:
        add_note({"id": note_id, "entity_type": entity_type, "entity_id": entity_id, "account_id": account_id,
                  "author_id": author, "body": body, "created_at": parse_iso(created_at)})

    bulk_contacts = [row for row in contacts if row["id"] not in fixture_contact_ids]

    def pick_target(weights):
        """A random bulk record: (entity_type, row, account_id, owner_id)."""
        entity_type = _weighted(rng, weights)
        if entity_type == "account":
            row = rng.choice(bulk_accounts)
            return entity_type, row, row["id"], row["owner_id"]
        if entity_type == "contact":
            row = rng.choice(bulk_contacts)
            return entity_type, row, row["account_id"], account_by_id[row["account_id"]]["owner_id"]
        if entity_type == "opportunity":
            row = rng.choice(bulk_opportunities)
            return entity_type, row, row["account_id"], row["owner_id"]
        row = rng.choice(bulk_leads)
        return entity_type, row, None, row["owner_id"] or rng.choice(sdrs[row["region"]])

    for _ in range(330):
        entity_type, row, account_id, owner = pick_target([("account", 30), ("contact", 25), ("lead", 20), ("opportunity", 25)])
        add_note(
            {
                "id": f"note_{len(notes) + 1:04d}", "entity_type": entity_type, "entity_id": row["id"],
                "account_id": account_id, "author_id": owner, "body": rng.choice(NOTE_BODIES[entity_type]),
                "created_at": between(row["created_at"] + timedelta(minutes=10), latest),
            }
        )

    # ------------------------------------------------------------------ follow-up tasks
    tasks: list[dict] = []

    def add_task(row: dict) -> None:
        tasks.append(row)
        act("task_scheduled", row["entity_type"], row["entity_id"], row["account_id"], row["created_by"],
            f"Follow-up scheduled for {row['due_date']}: {row['subject']}", row["created_at"], "task_id", None, row["id"])
        if row["status"] == "completed":
            act("task_completed", row["entity_type"], row["entity_id"], row["account_id"], row["assignee_id"],
                f"Follow-up completed: {row['subject']}", row["completed_at"], "task_id", None, row["id"])

    for (task_id, subject, task_type, priority, status, due_date, entity_type, entity_id, account_id, assignee,
         created_by, outcome, created_at, completed_at) in FIXTURE_TASKS:
        add_task(
            {
                "id": task_id, "subject": subject, "task_type": task_type, "priority": priority, "status": status,
                "due_date": due_date, "entity_type": entity_type, "entity_id": entity_id, "account_id": account_id,
                "assignee_id": assignee, "created_by": created_by, "outcome": outcome,
                "created_at": parse_iso(created_at), "completed_at": parse_iso(completed_at) if completed_at else None,
            }
        )
    while len(tasks) < 235:
        entity_type, row, account_id, owner = pick_target([("account", 15), ("contact", 30), ("lead", 25), ("opportunity", 30)])
        closed_parent = entity_type == "opportunity" and row["closed_at"] is not None
        status = _weighted(rng, [("open", 0 if closed_parent else 46), ("completed", 44), ("cancelled", 10)])
        task_type = _weighted(rng, [("call", 40), ("email", 30), ("meeting", 15), ("todo", 15)])
        upper = row["closed_at"] if closed_parent else latest
        if status == "open":
            created = between(max(row["created_at"], ago(days=30)), latest)
            due = today + timedelta(days=rng.randint(-14, 35))
            completed_at = None
        else:
            created = between(row["created_at"], max(row["created_at"], upper - timedelta(days=3)))
            due_dt = between(created, min(created + timedelta(days=30), upper))
            due = due_dt.date()
            completed_at = min(due_dt + timedelta(hours=rng.randint(1, 30)), upper) if status == "completed" else None
        add_task(
            {
                "id": f"task_{len(tasks) + 1:04d}", "subject": rng.choice(TASK_SUBJECTS[task_type]),
                "task_type": task_type, "priority": _weighted(rng, [("low", 20), ("normal", 60), ("high", 20)]),
                "status": status, "due_date": due.isoformat(), "entity_type": entity_type, "entity_id": row["id"],
                "account_id": account_id, "assignee_id": owner,
                "created_by": owner if rng.random() < 0.9 else managers[rep_by_id[owner]["region"]],
                "outcome": rng.choice(TASK_OUTCOMES) if status == "completed" else None,
                "created_at": created, "completed_at": completed_at,
            }
        )

    # ------------------------------------------------------------------ logged interactions
    for activity_type, entity_type, entity_id, account_id, actor, summary, occurred_at in FIXTURE_INTERACTIONS:
        act(activity_type, entity_type, entity_id, account_id, actor, summary, parse_iso(occurred_at))
    for _ in range(430):
        entity_type, row, account_id, owner = pick_target([("account", 10), ("contact", 50), ("lead", 25), ("opportunity", 15)])
        activity_type = _weighted(rng, [("call", 40), ("email", 40), ("meeting", 20)])
        upper = row["closed_at"] if entity_type == "opportunity" and row["closed_at"] else latest
        act(activity_type, entity_type, row["id"], account_id, owner, rng.choice(INTERACTION_SUMMARIES[activity_type]),
            between(row["created_at"] + timedelta(minutes=30), upper))

    # ------------------------------------------------------------------ write everything
    def stamp(rows: list[dict], *columns: str) -> list[dict]:
        out = []
        for row in rows:
            copy = dict(row)
            for column in columns:
                if copy[column] is not None:
                    assert copy[column] < now, f"{copy.get('id')}: {column} must be before the frozen start time"
                    copy[column] = to_iso(copy[column])
            out.append(copy)
        return out

    db.insert_many("sales_reps", rep_rows)
    db.insert_many("accounts", stamp(accounts, "created_at", "updated_at"))
    db.insert_many("contacts", stamp(contacts, "created_at", "updated_at"))
    db.insert_many("opportunities", stamp(opportunities, "created_at", "updated_at", "closed_at"))
    db.insert_many("leads", stamp(leads, "converted_at", "created_at", "updated_at"))
    db.insert_many("notes", stamp(notes, "created_at"))
    db.insert_many("tasks", stamp(tasks, "created_at", "completed_at"))

    activities.sort(key=lambda row: (row["at"], row["seq"]))
    activity_rows = []
    for index, row in enumerate(activities, start=1):
        assert row["at"] < now, f"activity on {row['entity_id']} must be before the frozen start time"
        at = to_iso(row["at"])
        activity_rows.append(
            {
                "id": index, "activity_type": row["activity_type"], "entity_type": row["entity_type"],
                "entity_id": row["entity_id"], "account_id": row["account_id"], "actor_id": row["actor_id"],
                "summary": row["summary"], "field": row["field"], "old_value": row["old_value"],
                "new_value": row["new_value"], "occurred_at": at, "created_at": at,
            }
        )
    db.insert_many("activities", activity_rows)
