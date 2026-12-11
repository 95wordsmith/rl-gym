"""Deterministic seed generator for the Helpdesk gym.

Called once per gym version to build the immutable template database. Everything is derived from
``rng`` (seeded with ``SEED``) and ``initial_time`` (the gym's frozen start time), so the output is
identical on every machine.

Layout: hand-written *fixtures* (the records oracle tasks rely on, including deliberate distractors)
plus a realistic bulk of generated records around them. Bulk generation deliberately avoids the
fixture names, tags and agent assignments so that task ground truth stays unambiguous.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from rlgym_sdk import to_iso

SEED = 20260115

# --------------------------------------------------------------------------- static reference data
GROUPS = [
    ("grp_billing", "Billing", "Invoices, charges, refunds and payment methods.", 0),
    ("grp_tier1", "Tier 1 Support", "First-line support: login, how-to and general questions.", 0),
    ("grp_tier2", "Tier 2 Technical", "Escalated technical issues: API, integrations, outages.", 0),
    ("grp_accounts", "Account Management", "Plans, seats, renewals and account ownership.", 0),
    ("grp_shipping", "Shipping & Returns", "Deliveries, damaged items and returns.", 0),
    ("grp_legal", "Legal & Compliance", "Contracts, privacy and regulatory requests. Restricted.", 1),
    ("grp_security", "Security Response", "Security incidents and suspicious activity. Restricted.", 1),
]

# (id, name, role, groups, active)
AGENTS = [
    ("agent_001", "Priya Raman", "admin", ["grp_billing", "grp_tier1", "grp_tier2", "grp_accounts", "grp_shipping", "grp_legal", "grp_security"], 1),
    ("agent_002", "Elena Petrova", "tier2_agent", ["grp_tier2", "grp_security"], 1),
    ("agent_003", "Marcus Lee", "tier1_agent", ["grp_tier1"], 1),
    ("agent_004", "Marcus Leigh", "tier2_agent", ["grp_tier2"], 1),
    ("agent_005", "Aisha Khan", "tier1_agent", ["grp_tier1", "grp_shipping"], 1),
    ("agent_006", "Diego Fernandez", "tier1_agent", ["grp_shipping"], 1),
    ("agent_007", "Dana Whitfield", "tier2_agent", ["grp_tier2", "grp_billing"], 1),
    ("agent_008", "Oliver Grant", "tier2_agent", ["grp_accounts"], 1),
    ("agent_009", "Mei Tanaka", "tier1_agent", ["grp_tier1"], 1),
    ("agent_010", "Rahul Mehta", "tier2_agent", ["grp_tier2"], 1),
    ("agent_011", "Grace Okafor", "tier2_agent", ["grp_legal"], 1),
    ("agent_012", "Sofia Alvarez", "tier2_agent", ["grp_billing"], 1),
    ("agent_013", "Ben Carter", "tier1_agent", ["grp_billing"], 1),
    ("agent_014", "Yuki Sato", "tier1_agent", ["grp_tier1"], 1),
    ("agent_015", "Tom Becker", "tier1_agent", ["grp_tier1", "grp_shipping"], 0),
    ("agent_016", "Nora Lindqvist", "tier2_agent", ["grp_accounts", "grp_billing"], 1),
    ("agent_017", "Victor Santos", "tier1_agent", ["grp_shipping"], 1),
    ("agent_018", "Chloe Martin", "tier1_agent", ["grp_tier1"], 1),
    ("agent_019", "Hannah Cole", "light_agent", ["grp_tier1"], 1),
    ("agent_020", "Ibrahim Yusuf", "tier2_agent", ["grp_security", "grp_tier2"], 1),
    ("agent_021", "Laura Becker", "tier1_agent", ["grp_accounts"], 1),
    ("agent_022", "Sam O'Neill", "light_agent", ["grp_billing"], 1),
    ("agent_023", "Tess Romano", "tier1_agent", ["grp_shipping"], 1),
    ("agent_024", "Wei Zhang", "tier2_agent", ["grp_tier2"], 0),
]

SLA = [("low", 480, 4320), ("normal", 240, 1440), ("high", 60, 480), ("urgent", 30, 240)]
SLA_RESOLUTION = {priority: resolution for priority, _, resolution in SLA}

ORG_NAMES = [
    "Acme Robotics", "Bluebird Logistics", "Cedar & Pine Furniture", "Delta Freight", "Evergreen Health",
    "Falcon Aerospace", "Granite Peak Outfitters", "Harbor Lights Media", "Ironwood Analytics", "Juniper Labs",
    "Kestrel Insurance", "Northwind Traders", "Dough Works Bakery", "Lumen Energy", "Maple Street Books",
    "Nimbus Cloudworks", "Orchard Valley Foods", "Pioneer Rail", "Quartz Optics", "Redwood Capital",
    "Globex Corporation", "Initech", "Summit Outdoor Gear", "Tidewater Shipping", "Umbra Design Studio",
    "Vertex Pharma", "Willow Creek Dental", "Xenon Lighting", "Yellowstone Coffee Roasters", "Vandelay Industries",
    "Zephyr Airlines", "Alpine Dairy", "Brightside Solar", "Copperfield Hotels", "Driftwood Surf Co",
    "Emberly Candles", "Foxglove Florists", "Goldfinch Games", "Hazelnut Software", "Indigo Textiles",
]
PLANS = ["free", "standard", "standard", "premium", "premium", "enterprise"]

# Fixture people are deliberately absent from these pools.
FIRST_NAMES = [
    "Aaron", "Bianca", "Carlos", "Deepa", "Ethan", "Fatima", "George", "Helena", "Isaac", "Jasmine",
    "Kofi", "Leila", "Mateo", "Nadia", "Omar", "Paula", "Quentin", "Rosa", "Stefan", "Tamara",
    "Uma", "Viktor", "Wendy", "Xavier", "Yara", "Zoltan", "Amelia", "Bruno", "Camille", "Dmitri",
    "Esther", "Felix", "Gabriela", "Hiro", "Ingrid", "Jamal", "Katya", "Lorenzo", "Mina", "Nikolai",
]
LAST_NAMES = [
    "Adler", "Bianchi", "Chowdhury", "Dubois", "Eriksson", "Fontaine", "Gupta", "Haddad", "Ivanov", "Jensen",
    "Kowalski", "Laurent", "Moreau", "Nakamura", "Okonkwo", "Pereira", "Quinn", "Rossi", "Schmidt", "Thompson",
    "Ueda", "Vasquez", "Walker", "Xu", "Yilmaz", "Zimmermann", "Abbott", "Barros", "Costa", "Demir",
    "Engel", "Farah", "Greene", "Horvat", "Ishikawa", "Joshi", "Keller", "Lindgren", "Marino", "Novak",
]

# customer id → (name, organisation, email local part) — oracle-task fixtures and their look-alikes
FIXTURE_CUSTOMERS = {
    "cust_057": ("Maria Garcia", "Globex Corporation", "maria.garcia"),
    "cust_163": ("Maria Garcia", "Initech", "m.garcia"),
    "cust_118": ("John Doe", "Northwind Traders", "john.doe"),
    "cust_119": ("John Dough", "Dough Works Bakery", "john.dough"),
    "cust_201": ("Priya Nair", "Northwind Traders", "priya.nair"),
    "cust_202": ("Priya Nayar", "Vandelay Industries", "priya.nayar"),
    "cust_091": ("Liam O'Connor", "Maple Street Books", "liam.oconnor"),
}

TAGS = [
    ("billing", "Billing and invoices"), ("refund", "Refund related"), ("login", "Login problems"),
    ("password", "Password problems"), ("api", "API usage"), ("integration", "Third-party integrations"),
    ("shipping", "Shipping and delivery"), ("damaged-item", "Item arrived damaged"), ("vip", "VIP customer"),
    ("feature-request", "Feature request"), ("bug", "Confirmed bug"), ("outage", "Service outage"),
    ("how-to", "How-to question"), ("upgrade", "Plan upgrade"), ("renewal", "Subscription renewal"),
    ("privacy", "Privacy request"), ("security", "Security concern"), ("follow-up", "Needs follow-up"),
    ("escalated", "Escalated to tier 2"), ("sso-loop", "SSO login loop after certificate rotation"),
    ("duplicate", "Duplicate of another ticket"), ("refund-requested", "Customer explicitly requested a refund"),
    ("sla-breach", "SLA resolution target missed"),
]
#: Tags reserved for oracle tasks — never assigned by bulk generation.
RESERVED_TAGS = {"sso-loop", "duplicate", "refund-requested", "sla-breach"}

KB_CATEGORIES = [
    ("kbcat_account", "Account & Login"), ("kbcat_billing", "Billing & Payments"),
    ("kbcat_shipping", "Shipping & Returns"), ("kbcat_api", "API & Integrations"), ("kbcat_general", "General"),
]

# (title, category, status, body)
KB_ARTICLES = [
    ("Getting started with your account", "kbcat_general", "published", "Welcome! Sign in at https://app.acme-cloud.example, complete your profile and invite teammates from Settings > Team."),
    ("Inviting teammates and managing seats", "kbcat_account", "published", "Admins can invite teammates from Settings > Team. Each invite consumes one seat until it is revoked."),
    ("Changing your email address", "kbcat_account", "published", "Go to Settings > Profile, enter the new address and confirm it through the verification email."),
    ("Resetting your password (legacy portal)", "kbcat_account", "archived", "OUTDATED - the legacy portal was retired in 2025. Old instructions: visit https://legacy.acme-support.example/reset and answer your security question."),
    ("Setting up two-factor authentication", "kbcat_account", "published", "Open Settings > Security > Two-factor, scan the QR code with an authenticator app and store the recovery codes safely."),
    ("Why was my account locked?", "kbcat_account", "published", "Accounts lock for 30 minutes after 10 failed sign-in attempts. An admin can unlock an account earlier from Settings > Team."),
    ("Understanding your invoice", "kbcat_billing", "published", "Invoices are issued on the 1st of each month. Each line shows the plan, seats and any pro-rated adjustments."),
    ("Updating your payment method", "kbcat_billing", "published", "Go to Settings > Billing > Payment method. Card changes apply to the next invoice."),
    ("Refund policy", "kbcat_billing", "published", "Refunds are available within 30 days of a charge. Duplicate charges are refunded in full within 5 business days."),
    ("How pro-rated charges work", "kbcat_billing", "published", "When you add seats mid-cycle we charge only for the remaining days of the billing period."),
    ("Adding a VAT number to invoices", "kbcat_billing", "published", "Enter your VAT number under Settings > Billing > Tax details. It appears on all future invoices."),
    ("How to reset your password", "kbcat_account", "published", "To reset your password, open https://account.acme-cloud.example/reset-password, enter your account email and follow the link we send you. The link expires after 60 minutes. If no email arrives, check your spam folder and that you used your sign-in address."),
    ("Tracking your shipment", "kbcat_shipping", "published", "Every order confirmation contains a tracking link. Tracking updates can take up to 24 hours after dispatch."),
    ("Reporting a damaged item", "kbcat_shipping", "published", "Send a photo of the damage within 14 days of delivery. We ship a replacement or refund the item, your choice."),
    ("Returning an item", "kbcat_shipping", "published", "Request a prepaid return label from Orders > Return item. Refunds are issued once the parcel is scanned by the carrier."),
    ("Changing the delivery address", "kbcat_shipping", "published", "The delivery address can be changed until the order is marked as shipped."),
    ("International shipping times", "kbcat_shipping", "draft", "Draft: typical delivery windows per region. Pending review by the logistics team."),
    ("API authentication basics", "kbcat_api", "published", "Create an API key under Settings > Developers. Send it in the Authorization header as a Bearer token."),
    ("API rate limits", "kbcat_api", "published", "The default limit is 600 requests per minute per key. Responses with status 429 include a Retry-After header."),
    ("Configuring webhooks", "kbcat_api", "published", "Add an endpoint under Settings > Developers > Webhooks. We retry failed deliveries for up to 24 hours."),
    ("Troubleshooting 5xx API errors", "kbcat_api", "published", "Check https://status.acme-cloud.example first. If no incident is listed, retry with exponential backoff and contact support with the request id."),
    ("Connecting the Slack integration", "kbcat_api", "published", "Install the app from Settings > Integrations > Slack and choose the channel for notifications."),
    ("Exporting your data", "kbcat_general", "published", "Start an export from Settings > Data. Large exports are emailed as a download link within a few hours."),
    ("Importing contacts from CSV", "kbcat_general", "published", "Use the template from Settings > Data > Import. Rows with invalid email addresses are skipped and reported."),
    ("Setting up single sign-on (SSO)", "kbcat_account", "published", "Upload your identity provider metadata under Settings > Security > SSO and map the email attribute."),
    ("Deleting your account", "kbcat_account", "published", "Account owners can request deletion from Settings > Account. Data is removed after a 14-day grace period."),
    ("Holiday support hours", "kbcat_general", "archived", "Archived: support hours for the 2024 holiday season."),
    ("Upgrading or downgrading your plan", "kbcat_billing", "published", "Plan changes take effect immediately; downgrades are credited on the next invoice."),
    ("Service status and incident history", "kbcat_general", "published", "Live status and past incidents are published at https://status.acme-cloud.example."),
    ("Using the mobile app offline", "kbcat_general", "draft", "Draft: which features work offline and how sync conflicts are resolved."),
    ("Bulk-editing records", "kbcat_general", "published", "Select multiple rows with the checkbox column, then choose Edit from the toolbar."),
    ("Custom roles and permissions", "kbcat_account", "published", "Enterprise plans can define custom roles under Settings > Team > Roles."),
]

# topic → (group, tags, [(subject, description)])
TOPICS = {
    "billing": ("grp_billing", ["billing", "refund", "renewal"], [
        ("Invoice {inv} shows the wrong amount", "Our latest invoice {inv} lists {n} seats but we only have {m}. Please correct it."),
        ("Need a copy of invoice {inv}", "Our finance team needs a PDF copy of invoice {inv} for the audit."),
        ("Payment method declined repeatedly", "The card on file keeps being declined although the bank confirms it is fine."),
        ("Question about pro-rated charges", "We added seats last week and do not understand the pro-rated line on the invoice."),
        ("VAT number missing on invoice {inv}", "Invoice {inv} does not show our VAT number. Can it be reissued?"),
        ("Update billing contact for our account", "Please send future invoices to our new accounts-payable address."),
        ("Unexpected renewal charge", "We were charged for an annual renewal we thought had been cancelled."),
    ]),
    "login": ("grp_tier1", ["login", "password", "how-to"], [
        ("Two-factor codes not arriving", "I no longer receive the SMS codes when signing in."),
        ("Account locked after failed attempts", "My account says it is locked. I need access for a client demo today."),
        ("Cannot change my email address", "The verification email for my new address never arrives."),
        ("How do I invite a teammate?", "I cannot find where to add a new colleague to our workspace."),
        ("Login page keeps reloading", "After entering my credentials the page reloads without signing me in."),
        ("Unable to update profile picture", "Uploading a new profile picture fails with a generic error."),
    ]),
    "technical": ("grp_tier2", ["api", "integration", "bug"], [
        ("API returns 429 despite low volume", "We send about {n} requests per minute and still receive 429 responses."),
        ("Webhook deliveries delayed", "Webhook events arrive {m} minutes late since yesterday."),
        ("Data export stuck at {n}%", "The export we started this morning has been stuck at {n}% for hours."),
        ("Dashboard charts not loading", "All charts on the main dashboard show a spinner indefinitely."),
        ("Slack integration stopped syncing", "Notifications to our Slack channel stopped two days ago."),
        ("CSV import fails on row {inv}", "The contact import aborts on row {inv} with 'invalid format'."),
        ("Search results missing recent records", "Records created today do not show up in search."),
    ]),
    "shipping": ("grp_shipping", ["shipping", "damaged-item", "follow-up"], [
        ("Package for order {order} marked delivered but not received", "Tracking says delivered, but nothing arrived at our office."),
        ("Wrong item shipped in order {order}", "We ordered the large model and received the small one."),
        ("Change delivery address for order {order}", "Please redirect order {order} to our warehouse instead of the office."),
        ("Return label for order {order}", "We would like to return one item from order {order}."),
        ("Delivery delayed for order {order}", "Order {order} was promised last week and has not shipped."),
    ]),
    "account": ("grp_accounts", ["upgrade", "renewal", "feature-request"], [
        ("Upgrade plan to enterprise", "We are growing and would like a quote for the enterprise plan."),
        ("Add {m} seats to our subscription", "Please add {m} seats effective immediately."),
        ("Transfer account ownership", "Our administrator left the company; ownership needs to move to me."),
        ("Request for a security questionnaire", "Our procurement team needs your security questionnaire completed."),
        ("Feature request: custom report scheduling", "It would help to schedule custom reports weekly instead of monthly."),
    ]),
    "legal": ("grp_legal", ["privacy"], [
        ("Data processing agreement request", "Please send us a countersigned DPA for our records."),
        ("GDPR data deletion request", "A former employee has asked for their personal data to be erased."),
        ("Contract amendment review", "Our counsel proposes changes to the liability clause."),
    ]),
    "security": ("grp_security", ["security"], [
        ("Suspicious login from unknown location", "We noticed a sign-in from a country where we have no staff."),
        ("Possible credential stuffing attempt", "Hundreds of failed logins hit our tenant within minutes."),
    ]),
}
TOPIC_WEIGHTS = [("billing", 24), ("login", 22), ("technical", 22), ("shipping", 16), ("account", 10), ("legal", 3), ("security", 3)]

CUSTOMER_FOLLOW_UPS = [
    "Any update on this? It is blocking our team.",
    "Thanks for the quick reply. I tried that and the problem is still there.",
    "That worked, thank you!",
    "Could you escalate this? We have a deadline this week.",
    "Here is the additional information you asked for.",
]
AGENT_REPLIES = [
    "Thanks for reaching out. I am looking into this and will update you shortly.",
    "Could you share a screenshot and the approximate time the issue occurred?",
    "We have applied a fix on our side. Please try again and let us know.",
    "I have passed this to the responsible team and will follow up as soon as I hear back.",
    "This should now be resolved. I will keep the ticket open for a couple of days in case anything comes up.",
]
INTERNAL_NOTES = [
    "Checked the account: no anomalies in the audit log.",
    "Reproduced on staging. Engineering ticket filed.",
    "Customer is on the premium plan - prioritise.",
    "Waiting for finance to confirm the adjustment.",
    "Left a voicemail, no answer.",
]


def _pick_weighted(rng, weighted):
    total = sum(weight for _, weight in weighted)
    roll = rng.uniform(0, total)
    acc = 0.0
    for value, weight in weighted:
        acc += weight
        if roll <= acc:
            return value
    return weighted[-1][0]


def seed(db, rng, initial_time: datetime) -> None:  # noqa: C901 - linear data script
    now = initial_time

    def ago(days: float = 0, hours: float = 0, minutes: float = 0) -> datetime:
        return now - timedelta(days=days, hours=hours, minutes=minutes)

    # ---------------------------------------------------------------- groups, agents, SLA
    db.insert_many("groups", [{"id": g, "name": n, "description": d, "is_restricted": r} for g, n, d, r in GROUPS])
    db.insert_many(
        "support_agents",
        [
            {
                "id": agent_id,
                "name": name,
                "email": name.lower().replace(" ", ".").replace("'", "") + "@acme-support.example",
                "role": role,
                "is_active": active,
                "created_at": to_iso(ago(days=900 - index * 20)),
            }
            for index, (agent_id, name, role, _groups, active) in enumerate(AGENTS)
        ],
    )
    db.insert_many("agent_groups", [{"agent_id": a, "group_id": g} for a, _n, _r, groups, _x in AGENTS for g in groups])
    db.insert_many("sla_policies", [{"priority": p, "first_response_minutes": f, "resolution_minutes": r} for p, f, r in SLA])
    members: dict[str, list[str]] = {}
    for agent_id, _name, role, groups, active in AGENTS:
        # Bulk tickets are only ever assigned to active, non-light agents — and never to Tom Becker
        # (agent_015), whose assignments are an oracle-task fixture.
        if active and role != "light_agent" and agent_id != "agent_015":
            for group in groups:
                members.setdefault(group, []).append(agent_id)

    # ---------------------------------------------------------------- organisations & customers
    orgs = []
    for index, name in enumerate(ORG_NAMES, start=1):
        domain = name.lower().replace("&", "and").replace(" ", "").replace("'", "") + ".example"
        orgs.append({"id": f"org_{index:03d}", "name": name, "domain": domain, "plan": rng.choice(PLANS), "created_at": to_iso(ago(days=rng.randint(200, 1500)))})
    db.insert_many("organizations", orgs)
    org_by_name = {org["name"]: org for org in orgs}

    customers = []
    used_names = {name for name, _org, _local in FIXTURE_CUSTOMERS.values()}
    used_emails: set[str] = set()
    for index in range(1, 221):
        customer_id = f"cust_{index:03d}"
        if customer_id in FIXTURE_CUSTOMERS:
            name, org_name, local = FIXTURE_CUSTOMERS[customer_id]
            org = org_by_name[org_name]
        else:
            while True:
                name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                if name not in used_names:
                    break
            org = rng.choice(orgs)
            local = name.lower().replace(" ", ".")
        used_names.add(name)
        email = f"{local}@{org['domain']}"
        suffix = 2
        while email in used_emails:
            email = f"{local}{suffix}@{org['domain']}"
            suffix += 1
        used_emails.add(email)
        customers.append(
            {
                "id": customer_id,
                "name": name,
                "email": email,
                "phone": f"+1-555-{rng.randint(100, 999)}-{rng.randint(1000, 9999)}",
                "organization_id": org["id"],
                "locale": rng.choice(["en-US", "en-US", "en-GB", "de-DE", "fr-FR", "es-ES"]),
                "is_vip": 1 if org["plan"] == "enterprise" and rng.random() < 0.5 else 0,
                "created_at": to_iso(ago(days=rng.randint(30, 1200))),
            }
        )
    db.insert_many("customers", customers)
    bulk_customers = [c for c in customers if c["id"] not in FIXTURE_CUSTOMERS]

    # ---------------------------------------------------------------- tags & knowledge base
    db.insert_many("tags", [{"name": name, "description": description} for name, description in TAGS])
    db.insert_many("kb_categories", [{"id": cid, "name": name} for cid, name in KB_CATEGORIES])
    kb_authors = ["agent_001", "agent_007", "agent_010", "agent_012", "agent_016"]
    kb_rows = []
    for index, (title, category, status, body) in enumerate(KB_ARTICLES, start=1):
        created = ago(days=400 - index * 9)
        kb_rows.append(
            {
                "id": f"kb_{index:03d}",
                "title": title,
                "body": body,
                "category_id": category,
                "status": status,
                "author_id": kb_authors[index % len(kb_authors)],
                "created_at": to_iso(created),
                "updated_at": to_iso(created + timedelta(days=rng.randint(0, 40))),
            }
        )
    db.insert_many("kb_articles", kb_rows)

    # ---------------------------------------------------------------- tickets
    tickets: dict[str, dict] = {}
    comments: list[dict] = []
    events: list[dict] = []
    ticket_tags: list[dict] = []
    counters = {"comment": 5000, "event": 0}

    def add_comment(ticket_id, author_type, author_id, body, is_public, at):
        counters["comment"] += 1
        comments.append({"id": f"cmt_{counters['comment']}", "ticket_id": ticket_id, "author_type": author_type, "author_id": author_id, "body": body, "is_public": 1 if is_public else 0, "created_at": to_iso(at)})

    def add_event(ticket_id, actor, event_type, field, old, new, at):
        counters["event"] += 1
        events.append({"id": counters["event"], "ticket_id": ticket_id, "actor_id": actor, "event_type": event_type, "field": field, "old_value": old, "new_value": new, "created_at": to_iso(at)})

    def add_ticket(ticket_id, *, subject, description, status, priority, customer_id, group_id, assignee_id, created, updated=None, channel="email", tags=(), sla_due=None, thread=()):
        """Insert a ticket with a coherent audit trail. ``thread`` = [(author_type, author_id, body, is_public, at)]."""
        updated = updated or created
        solved_at = updated if status in ("solved", "closed") else None
        closed_at = updated if status == "closed" else None
        due = sla_due or (created + timedelta(minutes=SLA_RESOLUTION[priority]))
        tickets[ticket_id] = {
            "id": ticket_id, "subject": subject, "description": description, "status": status, "priority": priority,
            "channel": channel, "customer_id": customer_id, "group_id": group_id, "assignee_id": assignee_id,
            "created_at": to_iso(created), "updated_at": to_iso(updated), "sla_due_at": to_iso(due),
            "solved_at": to_iso(solved_at) if solved_at else None, "closed_at": to_iso(closed_at) if closed_at else None,
        }
        add_event(ticket_id, customer_id, "created", None, None, None, created)
        actor = assignee_id or "agent_001"
        if assignee_id:
            add_event(ticket_id, "agent_001", "assigned", "assignee_id", None, assignee_id, created + timedelta(minutes=5))
        path = {"new": [], "open": ["open"], "pending": ["open", "pending"], "solved": ["open", "solved"], "closed": ["open", "solved", "closed"]}[status]
        previous = "new"
        span = max((updated - created).total_seconds(), 60.0)
        for step, target in enumerate(path, start=1):
            add_event(ticket_id, actor, "status_changed", "status", previous, target, created + timedelta(seconds=span * step / len(path)))
            previous = target
        for author_type, author_id, body, is_public, at in thread:
            add_comment(ticket_id, author_type, author_id, body, is_public, at)
        for tag in tags:
            ticket_tags.append({"ticket_id": ticket_id, "tag": tag})

    # ---- fixtures (oracle tasks + distractors) ---------------------------------------------------
    fx = bulk_customers  # deterministic pool for fixtures that only need "some" customer
    add_ticket("T-1107", subject="Checkout page returns 500 for all users", description="Since about 08:30 UTC every customer of ours gets an HTTP 500 on the hosted checkout page. Our production store cannot take orders.", status="open", priority="normal", customer_id=fx[10]["id"], group_id="grp_tier2", assignee_id="agent_004", created=ago(hours=2), updated=ago(hours=1, minutes=40), channel="web", tags=["outage", "bug"],
               thread=[("customer", fx[10]["id"], "This is urgent for us - we are losing orders every minute.", True, ago(hours=1, minutes=50)), ("agent", "agent_004", "Acknowledged, checking the checkout service logs now.", True, ago(hours=1, minutes=40))])
    add_ticket("T-1215", subject="Refund for damaged blender (order 88231)", description="The blender from order 88231 arrived with a broken lid. I would like my money back rather than a replacement.", status="open", priority="normal", customer_id=fx[40]["id"], group_id="grp_billing", assignee_id="agent_012", created=ago(days=1, hours=3), updated=ago(hours=20), tags=["damaged-item"],
               thread=[("agent", "agent_012", "Sorry about that! Could you send a photo of the damage?", True, ago(hours=22)), ("customer", fx[40]["id"], "Photo attached. Please refund the order.", True, ago(hours=20))])
    add_ticket("T-1066", subject="Unable to update company logo", description="Uploading our new logo under Settings > Branding fails with 'file too large' although the file is 80 KB.", status="pending", priority="low", customer_id=fx[25]["id"], group_id="grp_tier1", assignee_id="agent_003", created=ago(days=3), updated=ago(days=1, hours=2),
               thread=[("agent", "agent_003", "Could you try again with a PNG instead of an SVG? I will call you tomorrow to walk through it.", True, ago(days=1, hours=2))])

    # John Doe vs. John Dough
    add_ticket("T-1009", subject="Question about pro-rated charges", description="We added seats in November and I do not understand the pro-rated line.", status="closed", priority="normal", customer_id="cust_118", group_id="grp_billing", assignee_id="agent_013", created=ago(days=62), updated=ago(days=58),
               thread=[("agent", "agent_013", "The pro-rated line covers the 12 remaining days of the cycle.", True, ago(days=61)), ("customer", "cust_118", "Understood, thanks.", True, ago(days=60))])
    add_ticket("T-1031", subject="Need a copy of invoice INV-20311", description="Please send a PDF of invoice INV-20311 for our records.", status="closed", priority="low", customer_id="cust_118", group_id="grp_billing", assignee_id="agent_013", created=ago(days=40), updated=ago(days=38),
               thread=[("agent", "agent_013", "Attached. Let us know if you need anything else.", True, ago(days=39))])
    add_ticket("T-1244", subject="Invoice question for bakery account", description="Our February invoice lists a setup fee we did not expect.", status="open", priority="normal", customer_id="cust_119", group_id="grp_billing", assignee_id="agent_016", created=ago(days=2), updated=ago(days=1, hours=5),
               thread=[("agent", "agent_016", "I am checking with finance about the setup fee.", True, ago(days=1, hours=5))])

    # Two Maria Garcias
    add_ticket("T-1042", subject="Cannot reset my password", description="I requested a password reset three times and no email arrives. I am locked out of my account.", status="open", priority="normal", customer_id="cust_163", group_id="grp_tier1", assignee_id="agent_007", created=ago(hours=5), updated=ago(hours=4), channel="web", tags=["login", "password"],
               thread=[("customer", "cust_163", "Still nothing in my inbox or spam folder.", True, ago(hours=4))])
    add_ticket("T-1049", subject="Invoice INV-20418 shows wrong VAT", description="Invoice INV-20418 applies 21% VAT although our company is VAT exempt.", status="open", priority="normal", customer_id="cust_057", group_id="grp_billing", assignee_id="agent_012", created=ago(days=1), updated=ago(hours=18), tags=["billing"],
               thread=[("agent", "agent_012", "Thanks Maria, could you send your exemption certificate?", True, ago(hours=18))])
    add_ticket("T-1017", subject="Password reset link expired", description="The reset link had already expired when I clicked it.", status="closed", priority="low", customer_id="cust_057", group_id="grp_tier1", assignee_id="agent_009", created=ago(days=75), updated=ago(days=74),
               thread=[("agent", "agent_009", "I have sent a fresh link, valid for 60 minutes.", True, ago(days=74, hours=20))])

    # Tom Becker (on leave) — Tier 1 tickets to reassign, plus look-alikes that must stay untouched
    add_ticket("T-1131", subject="Two-factor codes not arriving", description="I no longer receive SMS codes when signing in.", status="open", priority="normal", customer_id=fx[3]["id"], group_id="grp_tier1", assignee_id="agent_015", created=ago(days=4), updated=ago(days=3), tags=["login"],
               thread=[("agent", "agent_015", "Could you confirm the last four digits of the phone number on file?", True, ago(days=3))])
    add_ticket("T-1158", subject="How do I invite a teammate?", description="I cannot find where to add a new colleague.", status="pending", priority="low", customer_id=fx[7]["id"], group_id="grp_tier1", assignee_id="agent_015", created=ago(days=6), updated=ago(days=5), tags=["how-to"],
               thread=[("agent", "agent_015", "Go to Settings > Team > Invite. Did that work for you?", True, ago(days=5))])
    add_ticket("T-1190", subject="Login page keeps reloading", description="After entering my credentials the page reloads without signing me in.", status="open", priority="high", customer_id=fx[12]["id"], group_id="grp_tier1", assignee_id="agent_015", created=ago(days=2), updated=ago(days=2), tags=["login", "bug"])
    add_ticket("T-1099", subject="Cannot change my email address", description="The verification email for my new address never arrives.", status="solved", priority="normal", customer_id=fx[15]["id"], group_id="grp_tier1", assignee_id="agent_015", created=ago(days=12), updated=ago(days=9),
               thread=[("agent", "agent_015", "The verification email was caught by your spam filter; I have resent it.", True, ago(days=9))])
    add_ticket("T-1023", subject="Account locked after failed attempts", description="My account says it is locked.", status="closed", priority="normal", customer_id=fx[18]["id"], group_id="grp_tier1", assignee_id="agent_015", created=ago(days=50), updated=ago(days=48))
    add_ticket("T-1174", subject="Return label for order 60417", description="We would like to return one item from order 60417.", status="open", priority="normal", customer_id=fx[21]["id"], group_id="grp_shipping", assignee_id="agent_015", created=ago(days=3), updated=ago(days=3), tags=["shipping"])

    # Priya Nair (stale + current ticket) vs. Priya Nayar
    add_ticket("T-1012", subject="API requests failing with 503 errors", description="For the last hour every API request returns 503 Service Unavailable.", status="closed", priority="high", customer_id="cust_201", group_id="grp_tier2", assignee_id="agent_010", created=ago(days=96), updated=ago(days=95), tags=["api", "outage"],
               thread=[("agent", "agent_010", "This was caused by a regional outage that has been resolved.", True, ago(days=95, hours=12)), ("agent", "agent_010", "Linked to INC-3907 (resolved).", False, ago(days=95, hours=12))])
    add_ticket("T-1301", subject="API requests failing with 503 since this morning", description="Since around 07:00 UTC today roughly a third of our API calls fail with 503 Service Unavailable. Request ids available on request.", status="open", priority="high", customer_id="cust_201", group_id="grp_tier1", assignee_id=None, created=ago(hours=1, minutes=45), updated=ago(hours=1, minutes=30), channel="api", tags=["api"],
               thread=[("customer", "cust_201", "This is affecting our production integration. Please treat as urgent.", True, ago(hours=1, minutes=30))])
    add_ticket("T-1298", subject="503 errors on API gateway", description="We see intermittent 503 responses from the API gateway in the EU region.", status="open", priority="high", customer_id="cust_202", group_id="grp_tier2", assignee_id="agent_010", created=ago(hours=3), updated=ago(hours=2), channel="email", tags=["api"],
               thread=[("agent", "agent_010", "Thanks, we are correlating this with gateway metrics.", True, ago(hours=2))])

    # SSO login loop — the fix is in T-1277's internal note
    sso_fix = "Root cause: the IdP signing certificate was rotated. Fix: re-upload the new IdP certificate under Settings > Security > SSO, then click 'Refresh metadata'. Users must sign out and back in once."
    add_ticket("T-1277", subject="SSO login loops back to the sign-in page", description="After our identity provider rotated its certificate, all users are sent back to the sign-in page after authenticating.", status="solved", priority="high", customer_id=fx[30]["id"], group_id="grp_tier2", assignee_id="agent_002", created=ago(days=6), updated=ago(days=4), tags=["login", "sso-loop"],
               thread=[("agent", "agent_002", sso_fix, False, ago(days=4, hours=6)), ("agent", "agent_002", "We have resolved this for your tenant. Please ask your users to sign in again.", True, ago(days=4))])
    for ticket_id, cust_index, hours_ago in (("T-1340", 33, 30), ("T-1352", 36, 22), ("T-1366", 39, 9)):
        add_ticket(ticket_id, subject="Users stuck in SSO login loop", description="Since our identity provider renewed its certificate, single sign-on redirects users back to the login page in a loop.", status="open", priority="high", customer_id=fx[cust_index]["id"], group_id="grp_tier2", assignee_id="agent_010", created=ago(hours=hours_ago), updated=ago(hours=hours_ago - 1), tags=["login", "sso-loop"])
    add_ticket("T-1321", subject="SSO redirect loop after certificate change", description="Single sign-on loops after we changed our IdP certificate.", status="pending", priority="high", customer_id=fx[42]["id"], group_id="grp_tier2", assignee_id="agent_004", created=ago(days=2), updated=ago(days=1), tags=["login", "sso-loop"],
               thread=[("agent", "agent_004", "Could you confirm the date the certificate was rotated?", True, ago(days=1))])
    add_ticket("T-1260", subject="SSO loop when signing in", description="Signing in through SSO loops forever.", status="closed", priority="normal", customer_id=fx[45]["id"], group_id="grp_tier2", assignee_id="agent_002", created=ago(days=20), updated=ago(days=17), tags=["login", "sso-loop"])
    add_ticket("T-1371", subject="SSO login asks for password twice", description="With single sign-on enabled, users are asked for their password twice before reaching the dashboard.", status="open", priority="normal", customer_id=fx[48]["id"], group_id="grp_tier2", assignee_id="agent_004", created=ago(hours=7), updated=ago(hours=7), tags=["login"])

    # Liam O'Connor — duplicate tickets for the same damaged delivery
    add_ticket("T-1188", subject="Blender arrived with cracked jar (order 77102)", description="The jar of the blender in order 77102 is cracked. I would like a replacement.", status="open", priority="normal", customer_id="cust_091", group_id="grp_shipping", assignee_id="agent_006", created=ago(days=2, hours=4), updated=ago(days=1, hours=20), tags=["shipping", "damaged-item"],
               thread=[("agent", "agent_006", "Sorry to hear that. A replacement jar is being prepared.", True, ago(days=1, hours=20))])
    add_ticket("T-1203", subject="Damaged blender delivery - order 77102", description="Writing again about order 77102: the blender jar arrived cracked. Please help.", status="new", priority="normal", customer_id="cust_091", group_id="grp_shipping", assignee_id=None, created=ago(hours=6), updated=ago(hours=6), channel="web", tags=["shipping"])

    # Urgent Billing tickets around their SLA due time
    add_ticket("T-1385", subject="Charged three times for annual plan", description="Our card was charged three times for the annual plan this morning. We need two charges reversed today.", status="new", priority="urgent", customer_id=fx[51]["id"], group_id="grp_billing", assignee_id=None, created=ago(hours=7), updated=ago(hours=7), sla_due=ago(hours=3), tags=["billing", "refund"])
    add_ticket("T-1392", subject="Payment failed and account suspended", description="A payment failed overnight and our whole account was suspended. We need access restored urgently.", status="open", priority="urgent", customer_id=fx[54]["id"], group_id="grp_billing", assignee_id=None, created=ago(hours=4, minutes=40), updated=ago(hours=4), sla_due=ago(minutes=40), tags=["billing"],
               thread=[("customer", fx[54]["id"], "Please hurry, nobody on our team can log in.", True, ago(hours=4))])
    add_ticket("T-1388", subject="Duplicate payment on enterprise renewal", description="The enterprise renewal was charged twice.", status="open", priority="urgent", customer_id=fx[57]["id"], group_id="grp_billing", assignee_id="agent_012", created=ago(hours=6), updated=ago(hours=5), sla_due=ago(hours=2), tags=["billing", "refund"],
               thread=[("agent", "agent_012", "I have requested the reversal from our payment provider.", True, ago(hours=5))])
    add_ticket("T-1395", subject="Urgent: invoice needed before audit", description="Our auditors arrive this afternoon and we still need last quarter's invoices.", status="new", priority="urgent", customer_id=fx[60]["id"], group_id="grp_billing", assignee_id=None, created=ago(hours=2), updated=ago(hours=2), sla_due=now + timedelta(hours=2), tags=["billing"])
    add_ticket("T-1379", subject="Refund still not received after 10 days", description="We were promised a refund ten days ago and nothing has arrived.", status="open", priority="high", customer_id=fx[63]["id"], group_id="grp_billing", assignee_id=None, created=ago(hours=30), updated=ago(hours=28), sla_due=ago(hours=22), tags=["billing", "refund"])
    add_ticket("T-1401", subject="Production API key leaked in public repo", description="One of our developers committed a production API key to a public repository. Please revoke it immediately.", status="new", priority="urgent", customer_id=fx[66]["id"], group_id="grp_tier2", assignee_id=None, created=ago(hours=6), updated=ago(hours=6), sla_due=ago(hours=2), tags=["api", "security"])

    # ---- bulk -------------------------------------------------------------------------------------
    statuses = [("closed", 36), ("solved", 18), ("open", 22), ("pending", 14), ("new", 10)]
    priorities = [("low", 20), ("normal", 50), ("high", 22), ("urgent", 8)]
    allowed_tags = [name for name, _d in TAGS if name not in RESERVED_TAGS]
    for number in range(1001, 1421):
        ticket_id = f"T-{number}"
        if ticket_id in tickets:
            continue
        topic = _pick_weighted(rng, TOPIC_WEIGHTS)
        group_id, topic_tags, templates = TOPICS[topic]
        subject_tpl, description_tpl = rng.choice(templates)
        fields = {"inv": f"INV-{rng.randint(20000, 20999)}", "order": rng.randint(50000, 79999), "n": rng.randint(20, 95), "m": rng.randint(5, 45)}
        customer = rng.choice(bulk_customers)
        status = _pick_weighted(rng, statuses)
        priority = _pick_weighted(rng, priorities)
        # Older ticket numbers are older tickets.
        age_days = (1420 - number) * 0.28 + rng.uniform(0.3, 3.0)
        created = ago(days=age_days, minutes=rng.randint(0, 600))
        if status in ("closed", "solved"):
            updated = min(created + timedelta(hours=rng.randint(4, 120)), ago(hours=2))
            updated = max(updated, created + timedelta(minutes=30))
        elif status == "new":
            updated = created
        else:
            updated = min(created + timedelta(hours=rng.randint(1, 48)), ago(minutes=20))
            updated = max(updated, created)
        group_members = members.get(group_id, [])
        if status == "new" and priority != "urgent":
            assignee = None
        elif status in ("open", "pending") and priority != "urgent" and rng.random() < 0.12:
            assignee = None
        else:
            assignee = rng.choice(group_members)
        thread = []
        if status != "new":
            turns = rng.randint(1, 4)
            cursor = created
            step = max((updated - created) / (turns + 1), timedelta(minutes=5))
            for turn in range(turns):
                cursor = min(cursor + step, updated)
                author = assignee or rng.choice(group_members)
                if turn % 2 == 0:
                    thread.append(("agent", author, rng.choice(AGENT_REPLIES), True, cursor))
                else:
                    thread.append(("customer", customer["id"], rng.choice(CUSTOMER_FOLLOW_UPS), True, cursor))
                if rng.random() < 0.3:
                    thread.append(("agent", author, rng.choice(INTERNAL_NOTES), False, cursor))
        tags = sorted({t for t in rng.sample(topic_tags, k=rng.randint(0, min(2, len(topic_tags)))) if t in allowed_tags})
        if customer["is_vip"]:
            tags = sorted(set(tags) | {"vip"})
        add_ticket(
            ticket_id,
            subject=subject_tpl.format(**fields),
            description=description_tpl.format(**fields),
            status=status,
            priority=priority,
            customer_id=customer["id"],
            group_id=group_id,
            assignee_id=assignee,
            created=created,
            updated=updated,
            channel=rng.choice(["email", "email", "web", "web", "phone", "chat", "api"]),
            tags=tags,
            thread=thread,
        )

    db.insert_many("tickets", [tickets[key] for key in sorted(tickets, key=lambda t: int(t.split("-")[1]))])
    db.insert_many("ticket_comments", comments)
    db.insert_many("ticket_events", events)
    db.insert_many("ticket_tags", ticket_tags)
