"""Deterministic seed generator for the Project Management gym.

Called once per gym version to build the immutable template database. Everything is derived from
``rng`` (seeded with ``SEED``) and ``initial_time`` (the gym's frozen start time), so the output is
identical on every machine.

Layout: hand-written *fixtures* (the issues, people and sprints the oracle tasks rely on, including
deliberate distractors) plus a realistic bulk of generated issues around them. Bulk generation never
uses the reserved words, labels or the reserved assignee below, so task ground truth stays unambiguous.
The last block of ``seed`` re-checks every domain invariant and aborts the build if one is violated.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from rlgym_sdk import to_iso

SEED = 20260210
EMAIL_DOMAIN = "meridian-labs.example"

# --------------------------------------------------------------------------- people
TEAMS = [
    ("team_01", "Web Platform", "Engineers building the web storefront and internal web tools."),
    ("team_02", "Mobile", "iOS and Android engineers."),
    ("team_03", "Payments", "Payment processing, risk and provider integrations."),
    ("team_04", "Data", "Data engineering and analytics."),
    ("team_05", "Infrastructure", "Hosting, reliability, security and the public API platform."),
    ("team_06", "Design", "Product design, research and the design system."),
    ("team_07", "Quality Engineering", "Test automation and release quality."),
    ("team_08", "Product", "Product management and business stakeholders."),
]

# (id, name, title, team, organisation role, active)
USERS = [
    ("user_001", "Ingrid Solberg", "Head of Engineering Operations", "team_05", "admin", 1),
    ("user_002", "Marcus Oyelaran", "Director of Product", "team_08", "project_lead", 1),
    ("user_003", "Hannah Kim", "Customer Success Manager", "team_08", "stakeholder", 1),
    ("user_004", "Rafael Mendes", "Product Manager, Mobile", "team_08", "project_lead", 1),
    ("user_005", "Naomi Feldman", "Product Manager, Web", "team_08", "project_lead", 1),
    ("user_006", "Victor Chen", "Product Manager, Payments", "team_08", "project_lead", 1),
    ("user_007", "Sophie Laurent", "Business Analyst", "team_08", "stakeholder", 1),
    ("user_008", "Peter Novotny", "Finance Partner", "team_08", "stakeholder", 1),
    ("user_009", "Carla Jimenez", "Marketing Lead", "team_08", "stakeholder", 1),
    ("user_010", "Brandon Scott", "Product Manager", "team_08", "project_lead", 0),
    ("user_011", "Lena Fischer", "Engineering Manager, Web Platform", "team_01", "project_lead", 1),
    ("user_012", "Arjun Patel", "Senior Frontend Engineer", "team_01", "contributor", 1),
    ("user_013", "Mei Lin Wong", "Frontend Engineer", "team_01", "contributor", 1),
    ("user_014", "Daniel Novak", "Backend Engineer", "team_01", "contributor", 1),
    ("user_015", "Chiara Russo", "Full-Stack Engineer", "team_01", "contributor", 1),
    ("user_016", "Tomas Herrera", "Frontend Engineer", "team_01", "contributor", 1),
    ("user_017", "Yusuf Demir", "Backend Engineer", "team_01", "contributor", 1),
    ("user_018", "Emily Clarke", "Junior Frontend Engineer", "team_01", "contributor", 1),
    ("user_019", "Samira Haddad", "Engineering Manager, Mobile", "team_02", "project_lead", 1),
    ("user_020", "Kenji Watanabe", "iOS Engineer", "team_02", "contributor", 1),
    ("user_021", "Lucia Moretti", "Android Engineer", "team_02", "contributor", 1),
    ("user_022", "Felix Braun", "Mobile Engineer", "team_02", "contributor", 1),
    ("user_023", "Anjali Rao", "iOS Engineer", "team_02", "contributor", 1),
    ("user_024", "Oscar Lindholm", "Android Engineer", "team_02", "contributor", 1),
    ("user_025", "Grace Mbeki", "Engineering Manager, Payments", "team_03", "project_lead", 1),
    ("user_026", "Aisha Bello", "Senior Backend Engineer", "team_03", "contributor", 1),
    ("user_027", "Daniel Nowak", "Backend Engineer", "team_03", "contributor", 1),
    ("user_028", "Henrik Olsen", "Backend Engineer", "team_03", "contributor", 1),
    ("user_029", "Priya Menon", "Risk Engineer", "team_03", "contributor", 1),
    ("user_030", "Julian Castro", "Backend Engineer", "team_03", "contributor", 1),
    ("user_031", "Wei Zhao", "Data Engineering Lead", "team_04", "project_lead", 1),
    ("user_032", "Oliver Bennett", "Data Engineer", "team_04", "contributor", 1),
    ("user_033", "Fatima Al-Sayed", "Analytics Engineer", "team_04", "contributor", 1),
    ("user_034", "Mateus Costa", "Data Engineer", "team_04", "contributor", 1),
    ("user_035", "Nina Petrova", "Data Analyst", "team_04", "contributor", 1),
    ("user_036", "Robert Hughes", "Infrastructure Lead", "team_05", "project_lead", 1),
    ("user_037", "Sven Eriksson", "Site Reliability Engineer", "team_05", "contributor", 1),
    ("user_038", "Amara Okafor", "Platform Engineer", "team_05", "contributor", 1),
    ("user_039", "Diego Alvarez", "Security Engineer", "team_05", "contributor", 1),
    ("user_040", "Hyun-woo Park", "Site Reliability Engineer", "team_05", "contributor", 1),
    ("user_041", "Isabel Navarro", "Design Lead", "team_06", "project_lead", 1),
    ("user_042", "Tobias Keller", "Product Designer", "team_06", "contributor", 1),
    ("user_043", "Zoe Martin", "UX Researcher", "team_06", "contributor", 1),
    ("user_044", "Liam Doyle", "Product Designer", "team_06", "contributor", 1),
    ("user_045", "Marta Kowalska", "QA Lead", "team_07", "project_lead", 1),
    ("user_046", "Olivia Bennett", "QA Engineer", "team_07", "contributor", 1),
    ("user_047", "Ravi Iyer", "Test Automation Engineer", "team_07", "contributor", 1),
    ("user_048", "Elena Popescu", "QA Engineer", "team_07", "contributor", 1),
    ("user_049", "Greg Tanaka", "QA Engineer", "team_07", "contributor", 0),
    ("user_050", "Noor Rahman", "Technical Writer", "team_08", "contributor", 1),
    ("user_051", "Stefan Gruber", "Staff Engineer, API Platform", "team_05", "project_lead", 1),
    ("user_052", "Bianca Ferreira", "Support Liaison", "team_08", "stakeholder", 1),
]

#: Tomas Herrera's assignments are an oracle-task fixture: bulk generation never assigns him anything.
RESERVED_ASSIGNEE = "user_016"

# --------------------------------------------------------------------------- labels
LABELS = [
    ("frontend", "Browser-side code and user interface"),
    ("backend", "Services, APIs and data stores"),
    ("ios", "iOS app"),
    ("android", "Android app"),
    ("payments", "Payment flows and payment providers"),
    ("performance", "Speed and resource usage"),
    ("accessibility", "Accessibility (WCAG) work"),
    ("security", "Security-relevant change"),
    ("infrastructure", "Hosting, CI/CD and tooling"),
    ("analytics", "Tracking, reporting and data models"),
    ("ux", "Interaction and visual design"),
    ("documentation", "Docs and guides"),
    ("tech-debt", "Refactoring and clean-up"),
    ("customer-reported", "Reported by a customer or by the support team"),
    ("regression", "Worked before and was broken by a recent change"),
    ("needs-design", "Needs input from design before work can start"),
    ("good-first-issue", "Small and well-scoped"),
    ("flaky-test", "Intermittently failing automated test"),
    ("duplicate", "Duplicate of another issue"),
    ("escalated", "Escalated for management attention"),
]
#: Labels reserved for fixtures and oracle tasks — never assigned by bulk generation.
RESERVED_LABELS = ("flaky-test", "duplicate", "escalated")
#: Words that only fixtures may use in titles, descriptions and comments (task targets are found by them).
RESERVED_WORDS = ("stale", "coupon", "gift card", "flaky", "saved payment", "escalat", "cart total", "blocked")

# --------------------------------------------------------------------------- projects
# key, name, description, visibility, status, owning team, creator/lead, age in days, issue count, label pool, components
PROJECTS = [
    ("WEB", "Web Storefront", "Customer-facing web shop: catalogue, cart, checkout and account pages.", "public", "active", "team_01", "user_005", 620, 170,
     ["frontend", "backend", "performance", "accessibility", "ux", "customer-reported", "tech-debt", "regression"],
     ["the product page", "the category listing", "the search results page", "the cart drawer", "the checkout form", "the order confirmation page",
      "the account dashboard", "the address book", "the wishlist", "the returns form", "the store locator", "the newsletter banner",
      "the cookie consent dialog", "the product reviews widget", "the size guide", "the site header", "the footer links", "the order tracking page",
      "the login form", "the password reset flow", "the product filters", "the recommendations carousel", "the stock availability badge",
      "the price display", "the promo banner"]),
    ("MOB", "Mobile App", "Shopping apps for iOS and Android.", "public", "active", "team_02", "user_019", 560, 90,
     ["ios", "android", "performance", "accessibility", "ux", "customer-reported", "regression", "tech-debt"],
     ["the home feed", "the product screen", "the barcode scanner", "the cart screen", "the checkout flow", "the notification settings",
      "the onboarding carousel", "the login screen", "the biometric unlock", "the search screen", "the store finder map", "the wishlist tab",
      "the profile screen", "the offline cache", "the image gallery", "the app update prompt", "the tablet layout"]),
    ("PAY", "Payments Platform", "Payment processing, refunds, fraud checks and provider integrations.", "public", "active", "team_03", "user_025", 590, 76,
     ["backend", "payments", "security", "performance", "analytics", "tech-debt", "customer-reported"],
     ["the card authorisation service", "the refund worker", "the settlement report", "the fraud rules engine", "the chargeback queue",
      "the payout scheduler", "the provider failover logic", "the invoice generator", "the currency conversion table", "the payment webhooks",
      "the reconciliation job", "the tokenisation service", "the direct debit mandate flow", "the tax calculation module", "the payment retry queue"]),
    ("DWH", "Data Warehouse", "Pipelines, models and dashboards for analytics.", "public", "active", "team_04", "user_031", 480, 40,
     ["analytics", "backend", "performance", "documentation", "tech-debt"],
     ["the orders fact table", "the customer dimension", "the nightly load", "the revenue dashboard", "the marketing attribution model",
      "the inventory snapshot job", "the data quality checks", "the event ingestion pipeline", "the finance export", "the cohort report",
      "the product catalogue sync", "the anonymisation job"]),
    ("OPS", "Infrastructure & Operations", "Hosting, deployments, monitoring and on-call tooling.", "public", "active", "team_05", "user_036", 610, 40,
     ["infrastructure", "security", "performance", "documentation", "tech-debt"],
     ["the deployment pipeline", "the cluster ingress", "the log aggregation stack", "the on-call rotation tooling", "the database backup job",
      "the CDN configuration", "the secrets store", "the build cache", "the staging environment", "the alerting rules", "the cost dashboard",
      "the autoscaling policy"]),
    ("DSN", "Design System", "Shared UI components, design tokens and guidelines.", "public", "active", "team_06", "user_041", 400, 32,
     ["ux", "frontend", "accessibility", "documentation", "needs-design"],
     ["the button component", "the modal dialog", "the form field set", "the colour tokens", "the icon set", "the data table",
      "the toast notifications", "the navigation tabs", "the typography scale", "the date picker", "the empty-state illustrations"]),
    ("QA", "Test Automation", "End-to-end suites, test infrastructure and release checks.", "public", "active", "team_07", "user_045", 380, 36,
     ["infrastructure", "documentation", "performance", "tech-debt", "good-first-issue"],
     ["the browser test suite", "the visual diff suite", "the API contract tests", "the load-test scripts", "the test data factory",
      "the device farm setup", "the release checklist", "the smoke tests", "the accessibility audits", "the mobile UI tests",
      "the test report dashboard"]),
    ("API", "Developer API", "Public REST API, SDKs and developer documentation.", "public", "active", "team_05", "user_051", 330, 36,
     ["backend", "documentation", "security", "performance", "good-first-issue"],
     ["the orders endpoint", "the products endpoint", "the authentication flow", "the rate limiter", "the webhook dispatcher", "the Python SDK",
      "the JavaScript SDK", "the API reference pages", "the sandbox environment", "the pagination helpers", "the error catalogue",
      "the developer portal"]),
    ("ATLAS", "Atlas Admin Console", "Internal back-office console for support and operations staff.", "public", "active", "team_01", "user_002", 250, 24,
     ["frontend", "backend", "ux", "security", "tech-debt"],
     ["the customer lookup", "the refund approval screen", "the order editor", "the role management page", "the audit trail viewer",
      "the bulk import tool", "the support macros", "the stock adjustment form", "the report scheduler"]),
    ("SEC", "Security Hardening", "Penetration-test findings and hardening work. Restricted to the security working group.", "private", "active", "team_05", "user_036", 200, 16,
     ["security", "infrastructure", "backend"],
     ["the admin login", "the password policy", "the session handling", "the dependency scanner", "the firewall rules", "the access review process",
      "the secrets rotation job", "the TLS configuration"]),
    ("FALCON", "Project Falcon", "Confidential marketplace launch. Restricted to the launch team.", "private", "active", "team_08", "user_002", 120, 12,
     ["frontend", "backend", "payments", "ux"],
     ["the seller onboarding flow", "the marketplace listing page", "the commission calculator", "the seller dashboard", "the dispute workflow",
      "the payout statements"]),
    ("LEGACY", "Legacy Storefront", "The retired first-generation storefront. Archived and kept for reference only.", "public", "archived", "team_01", "user_005", 1100, 28,
     ["frontend", "backend", "tech-debt", "performance"],
     ["the legacy product page", "the legacy cart", "the legacy checkout", "the legacy account area", "the legacy admin panel", "the legacy search",
      "the legacy email templates", "the legacy image server"]),
]

# project key → [(user id, project role)]; the first lead is the project creator.
MEMBERSHIPS = {
    "WEB": [("user_005", "lead"), ("user_011", "lead"), ("user_012", "member"), ("user_013", "member"), ("user_014", "member"), ("user_015", "member"),
            ("user_016", "member"), ("user_017", "member"), ("user_018", "member"), ("user_042", "member"), ("user_048", "member"),
            ("user_003", "viewer"), ("user_007", "viewer"), ("user_009", "viewer")],
    "MOB": [("user_019", "lead"), ("user_004", "lead"), ("user_020", "member"), ("user_021", "member"), ("user_022", "member"), ("user_023", "member"),
            ("user_024", "member"), ("user_011", "member"), ("user_043", "member"), ("user_047", "member"), ("user_003", "viewer"), ("user_052", "viewer")],
    "PAY": [("user_025", "lead"), ("user_006", "lead"), ("user_026", "member"), ("user_027", "member"), ("user_028", "member"), ("user_029", "member"),
            ("user_030", "member"), ("user_011", "member"), ("user_017", "member"), ("user_008", "viewer"), ("user_007", "viewer")],
    "DWH": [("user_031", "lead"), ("user_032", "member"), ("user_033", "member"), ("user_034", "member"), ("user_035", "member"), ("user_029", "member"),
            ("user_011", "viewer"), ("user_008", "viewer"), ("user_002", "viewer")],
    "OPS": [("user_036", "lead"), ("user_037", "member"), ("user_038", "member"), ("user_039", "member"), ("user_040", "member"), ("user_051", "member"),
            ("user_019", "viewer")],
    "DSN": [("user_041", "lead"), ("user_042", "member"), ("user_043", "member"), ("user_044", "member"), ("user_016", "member"), ("user_013", "member"),
            ("user_023", "member"), ("user_005", "viewer")],
    "QA": [("user_045", "lead"), ("user_046", "member"), ("user_047", "member"), ("user_048", "member"), ("user_049", "member"), ("user_018", "member"),
           ("user_019", "viewer"), ("user_025", "viewer")],
    "API": [("user_051", "lead"), ("user_027", "member"), ("user_028", "member"), ("user_011", "member"), ("user_017", "member"), ("user_050", "member"),
            ("user_038", "member"), ("user_006", "viewer")],
    "ATLAS": [("user_002", "lead"), ("user_015", "member"), ("user_018", "member"), ("user_030", "member"), ("user_044", "member"), ("user_048", "member"),
              ("user_052", "viewer"), ("user_003", "viewer")],
    "SEC": [("user_036", "lead"), ("user_039", "member"), ("user_037", "member"), ("user_026", "member"), ("user_025", "viewer")],
    "FALCON": [("user_002", "lead"), ("user_004", "member"), ("user_012", "member"), ("user_020", "member"), ("user_041", "member"), ("user_009", "viewer")],
    "LEGACY": [("user_005", "lead"), ("user_011", "member"), ("user_012", "member"), ("user_014", "member"), ("user_017", "member"), ("user_010", "member")],
}

# project key → [(name, goal, state, start offset, end offset)] in chronological order; offsets are days relative to
# the initial date (2026-02-10). Sprint ids are assigned alphabetically by project key, then chronologically.
SPRINTS = {
    "API": [("API Sprint 7", "Cursor pagination on every list endpoint.", "closed", -29, -18),
            ("API Sprint 8", "Webhook retries and signature checks.", "closed", -15, -4),
            ("API Sprint 9", "SDK parity for the orders endpoints.", "active", -1, 10),
            ("API Sprint 10", "Developer portal search.", "planned", 13, 24)],
    "ATLAS": [("Atlas Sprint 8", "Refund approvals in one screen.", "closed", -22, -11),
              ("Atlas Sprint 9", "Role management clean-up.", "active", -8, 3),
              ("Atlas Sprint 10", "Bulk import validation.", "planned", 6, 17)],
    "DSN": [("Design Sprint 20", "Form components, part one.", "closed", -29, -18),
            ("Design Sprint 21", "Form components, part two.", "closed", -15, -4),
            ("Design Sprint 22", "Dark theme tokens.", "active", -1, 10),
            ("Design Sprint 23", "Data table redesign.", "planned", 13, 24)],
    "DWH": [("Data Sprint 5", "Orders model rebuild.", "closed", -15, -4),
            ("Data Sprint 6", "Finance export automation.", "active", -1, 10),
            ("Data Sprint 7", "Attribution model, version two.", "planned", 13, 24)],
    "FALCON": [("Falcon Sprint 1", "Seller onboarding skeleton.", "closed", -22, -11),
               ("Falcon Sprint 2", "Listings and commission rules.", "active", -8, 3),
               ("Falcon Sprint 3", "Dispute handling.", "planned", 6, 17)],
    "LEGACY": [("Legacy Sprint 22", "Decommissioning, phase one.", "closed", -470, -459),
               ("Legacy Sprint 23", "Decommissioning, phase two.", "closed", -456, -445),
               ("Legacy Sprint 24", "Final data export and shutdown.", "closed", -442, -431)],
    "MOB": [("App Sprint 40", "Holiday release hardening.", "closed", -43, -32),
            ("App Sprint 41", "Search screen rewrite.", "closed", -29, -18),
            ("App Sprint 42", "Checkout polish.", "closed", -15, -4),
            ("App Sprint 43", "Faster checkout and notification fixes.", "active", -1, 10),
            ("App Sprint 44", "Tablet layout.", "planned", 13, 24)],
    "OPS": [("Ops Iteration 30", "Backup restore drills.", "closed", -22, -11),
            ("Ops Iteration 31", "Alert noise reduction.", "active", -8, 3),
            ("Ops Iteration 32", "Build cache migration.", "planned", 6, 17)],
    "PAY": [("Payments Sprint 11", "Provider failover.", "closed", -36, -25),
            ("Payments Sprint 12", "Refund automation.", "closed", -22, -11),
            ("Payments Sprint 13", "Authorisation reliability.", "active", -8, 3),
            ("Payments Sprint 14", "Settlement report rework.", "planned", 6, 17)],
    "QA": [("QA Sprint 14", "Contract tests for the public API.", "closed", -22, -11),
           ("QA Sprint 15", "Stabilise the nightly run.", "active", -8, 3),
           ("QA Sprint 16", "Device farm upgrade.", "planned", 6, 17)],
    "SEC": [("Hardening Sprint 3", "Session handling findings.", "closed", -15, -4),
            ("Hardening Sprint 4", "Admin login findings.", "active", -1, 10),
            ("Hardening Sprint 5", "Dependency upgrades.", "planned", 13, 24)],
    # The sprint numbering of the storefront restarts every January, so last year's "Storefront Sprint 3" is a
    # deliberate look-alike of the sprint that is active now.
    "WEB": [("Storefront Sprint 3", "Checkout groundwork for the 2025 redesign.", "closed", -372, -361),
            ("Storefront Sprint 1", "Account pages clean-up.", "closed", -36, -25),
            ("Storefront Sprint 2", "Search and filters.", "closed", -22, -11),
            ("Storefront Sprint 3", "Express checkout and payment options.", "active", -8, 3),
            ("Storefront Sprint 4", "Product comparison and order history.", "planned", 6, 17)],
}

# --------------------------------------------------------------------------- bulk vocabulary
BUG_TITLES = [
    "{c} shows an error after a timeout", "{c} breaks when the session expires", "{c} is slow on the first load",
    "{c} ignores the selected language", "{c} loses its state on refresh", "Wrong rounding in {c}",
    "{c} fails for accounts with more than 500 records", "Layout of {c} breaks at narrow widths", "{c} sends duplicate requests",
    "Intermittent 500 error in {c}", "{c} does not handle empty results", "Typo and unclear wording in {c}",
    "{c} shows outdated data after an edit", "Keyboard focus gets lost in {c}",
]
TASK_TITLES = [
    "Add monitoring for {c}", "Write integration tests for {c}", "Refactor {c} to use the shared client",
    "Document {c} for the on-call handbook", "Remove deprecated flags from {c}", "Upgrade dependencies of {c}",
    "Add audit logging to {c}", "Improve error messages in {c}", "Measure and reduce the load time of {c}",
    "Clean up feature toggles in {c}", "Add a health check for {c}", "Review the access rules of {c}",
]
STORY_TITLES = [
    "{c}: support multiple currencies", "{c}: add bulk actions", "Redesign {c} for accessibility", "{c}: remember user preferences",
    "{c}: add export to CSV", "Self-service settings for {c}", "{c}: work with a slow connection", "{c}: show recently used items",
    "{c}: add an activity history", "Guided first-use tour for {c}",
]
SUBTASK_TITLES = [
    "Design mock-ups", "API changes", "UI implementation", "Automated tests", "Documentation update", "Feature flag rollout",
    "Analytics events", "Accessibility pass", "Data migration", "Copy review",
]
BUG_DESCRIPTIONS = [
    "Reproducible on the current release. Steps: open {c}, repeat the action twice and watch the result.",
    "Happens roughly once in {n} attempts. The logs show a timeout from the upstream service.",
    "First seen after release {rel}. No workaround is known yet.",
    "Only affects accounts created before the last data migration.",
    "Reported through the support desk; {n} cases so far this month.",
]
TASK_DESCRIPTIONS = [
    "Follow-up from the last retrospective. Scope: {c} only.",
    "Part of the quarterly maintenance budget. Done when the checklist in the team handbook is complete.",
    "Needed before release {rel}. Keep the change behind a feature flag.",
    "Agreed in the architecture review; see the decision record for details.",
]
STORY_DESCRIPTIONS = [
    "As a customer I want this in {c} so that I can finish what I came for without contacting support.",
    "As an operator I want this in {c} so that routine work takes fewer manual steps.",
    "Requested by several large accounts. Acceptance criteria are listed in the product brief for {c}.",
    "Outcome of the latest user research round on {c}.",
]
SUBTASK_DESCRIPTIONS = ["Part of the parent issue; see the parent for context.", "Scope agreed in refinement.", ""]
COMMENTS = [
    "Started looking into this; I will post findings by tomorrow.",
    "Root cause found: a missing null check in the response mapper.",
    "Pull request is up and waiting for review.",
    "Reviewed and approved. Nice and small change.",
    "Deployed to staging, please verify.",
    "Verified on staging, looks good to me.",
    "Could we split this into smaller pieces? It touches three modules.",
    "Adding the design link here for reference.",
    "Synced with the product owner: the scope is unchanged.",
    "This needs a database migration, so it has to go out in a maintenance window.",
    "Moved the remaining edge case into a follow-up issue.",
    "Can someone from QA take a look before we merge?",
    "Estimate is about three days including tests.",
    "Pairing on this tomorrow morning.",
    "Updated the acceptance criteria after today's refinement.",
    "The fix is behind a feature flag until we have monitored it for a day.",
    "Tests are green on the main branch again.",
    "Still need feedback from the design team on the empty state.",
    "Reproduced locally with the anonymised production snapshot.",
    "I cannot reproduce this on the latest build. Can you share the exact steps?",
    "Merged. It will go out with the next release train.",
    "Added a note to the release checklist.",
    "Picked this up in today's stand-up; no surprises so far.",
    "The first approach did not work out, trying the simpler one now.",
]
STAKEHOLDER_COMMENTS = [
    "Any update on this? The sales team is asking.",
    "Thanks, this will help the support team a lot.",
    "Could you let me know once this is live? I would like to inform the affected accounts.",
    "Sharing for context: two enterprise accounts mentioned this in their last review call.",
]
BUG_FILES = [("screenshot-{n}.png", "image/png"), ("console-log-{n}.txt", "text/plain"), ("network-trace-{n}.har", "application/json"),
             ("screen-recording-{n}.mp4", "video/mp4")]
STORY_FILES = [("mockups-v{n}.pdf", "application/pdf"), ("user-flow-{n}.png", "image/png"), ("requirements-{n}.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")]
TASK_FILES = [("runbook-draft-{n}.md", "text/markdown"), ("benchmark-results-{n}.csv", "text/csv"), ("checklist-{n}.pdf", "application/pdf")]

# --------------------------------------------------------------------------- fixtures
# project key → issue number → spec. Keys: type, title, description, status, priority, reporter, assignee, parent (number),
# sprint ("active" / "planned" / index into the project's sprint list / None), due (day offset from the initial date),
# labels, blocked_reason, comments [(author, body)], files [(filename, content type, size, uploader)], done_after (days).
FIXTURES: dict[str, dict[int, dict]] = {
    "WEB": {
        58: dict(type="story", title="Gift card purchase flow", status="done", priority="medium", reporter="user_005", assignee="user_012", labels=["frontend", "payments"],
                 description="Customers can buy a digital gift card on the product page and have it sent to the recipient by email.", done_after=24,
                 comments=[("user_005", "Launched for the holiday season. Redemption at checkout is tracked as a separate story.")]),
        59: dict(type="subtask", parent=58, title="Design the gift card purchase form", status="done", priority="medium", reporter="user_005", assignee="user_042"),
        60: dict(type="subtask", parent=58, title="Send the gift card by email after purchase", status="done", priority="medium", reporter="user_005", assignee="user_014"),
        73: dict(type="bug", title="Flaky checkout end-to-end test on Safari", status="done", priority="medium", reporter="user_048", assignee="user_048", labels=["flaky-test"],
                 description="The checkout end-to-end test failed about one run in five on Safari because the payment frame loaded late.", done_after=6,
                 comments=[("user_048", "Fixed by waiting for the payment frame before filling in the card form. 200 green runs in a row.")]),
        92: dict(type="task", title="Lazy-load the product gallery images", status="done", priority="medium", reporter="user_005", assignee="user_016", labels=["frontend", "performance"],
                 description="Load gallery images only when they scroll into view.", done_after=8),
        97: dict(type="bug", title="Cart total stays stale after removing a coupon", status="todo", priority="high", reporter="user_048", assignee=None, labels=["frontend", "customer-reported"],
                 description="After a coupon is removed in the cart, the order total keeps showing the discounted amount until the page is reloaded.",
                 comments=[("user_013", "Reproduced on Chrome and Firefox. The cart summary does not re-fetch the totals when the list of applied codes changes."),
                           ("user_003", "Two more customers reported this on the support line this week.")],
                 files=[("cart-total-after-coupon-removal.mp4", "video/mp4", 4812330, "user_048")]),
        104: dict(type="story", title="Saved payment methods", status="in_review", priority="high", reporter="user_005", assignee="user_015", sprint="active", labels=["frontend", "payments"],
                  description="Returning customers can save a card during checkout on the web storefront and reuse it with one click.",
                  comments=[("user_015", "All three subtasks are merged. Waiting for the final product review before we close the story.")]),
        105: dict(type="subtask", parent=104, title="Card vault API client", status="done", priority="high", reporter="user_015", assignee="user_014"),
        106: dict(type="subtask", parent=104, title="Saved cards list in the account settings", status="done", priority="high", reporter="user_015", assignee="user_013"),
        107: dict(type="subtask", parent=104, title="One-click pay button at checkout", status="done", priority="high", reporter="user_015", assignee="user_015"),
        110: dict(type="bug", title="Wishlist heart icon misaligned on small screens", status="done", priority="low", reporter="user_048", assignee="user_016", labels=["frontend"],
                  description="On screens narrower than 360 px the heart icon overlaps the product title.", done_after=4),
        125: dict(type="task", title="Upgrade the payment SDK to version 5", status="blocked", priority="critical", reporter="user_011", assignee="user_014", labels=["backend", "payments"],
                  description="Version 4 of the payment SDK reaches end of support in April.", blocked_reason="Waiting for the vendor's security review of SDK 5.", due=45),
        127: dict(type="task", title="Add skeleton loaders to the category pages", status="todo", priority="medium", reporter="user_005", assignee="user_016", labels=["frontend", "ux"],
                  description="Show placeholder tiles while the product list is loading."),
        128: dict(type="bug", title="Newsletter signup form loses focus after a validation error", status="blocked", priority="medium", reporter="user_048", assignee="user_018", sprint="active",
                  labels=["frontend", "accessibility"], description="Screen-reader users are thrown back to the top of the page when the e-mail address is invalid.",
                  blocked_reason="Waiting for the final error texts from marketing."),
        131: dict(type="bug", title="Cart total not refreshed when a coupon is removed", status="done", priority="medium", reporter="user_018", assignee="user_013", labels=["frontend", "duplicate"],
                  description="Removing a coupon leaves the old, stale cart total on the screen.", done_after=1,
                  comments=[("user_013", "This is the same problem as WEB-97. Closing this one as a duplicate; the fix is tracked there.")]),
        133: dict(type="task", title="Renew the staging checkout certificate", status="in_progress", priority="high", reporter="user_011", assignee="user_017", sprint="active", labels=["infrastructure"],
                  description="The certificate of the staging checkout host expires at the end of the month.",
                  comments=[("user_017", "No longer blocked: the certificate request was approved this morning, the rollout is in progress.")]),
        134: dict(type="bug", title="Apply coupon button does nothing on the checkout page", status="in_progress", priority="medium", reporter="user_048", assignee="user_013", sprint="active",
                  labels=["frontend"], description="Clicking the button on the last checkout step neither applies the coupon nor shows an error."),
        136: dict(type="bug", title="Checkout address autocomplete fails for UK postcodes", status="blocked", priority="high", reporter="user_048", assignee="user_012", sprint="active",
                  labels=["frontend", "customer-reported"], description="The address lookup returns no suggestions for postcodes that contain a space.",
                  blocked_reason="The quota of the address lookup provider is exhausted; waiting for the upgraded plan.",
                  comments=[("user_012", "The fix itself is ready, but I cannot test it until the provider quota is raised.")]),
        138: dict(type="task", title="Rework the product image zoom for touch devices", status="in_progress", priority="medium", reporter="user_005", assignee="user_016", sprint="active",
                  labels=["frontend", "ux"], description="Pinch-to-zoom should replace the hover zoom on touch screens."),
        141: dict(type="task", title="Rotate the storefront TLS certificates before they expire", status="blocked", priority="critical", reporter="user_011", assignee="user_017", sprint="active",
                  labels=["security", "infrastructure"], description="The production certificates expire on 20 February.", due=2,
                  blocked_reason="Waiting for the new certificate bundle from the security team."),
        142: dict(type="task", title="Add an Apple Pay button to the express checkout", status="in_progress", priority="medium", reporter="user_005", assignee="user_011", sprint="active",
                  labels=["frontend", "payments"], description="Show the Apple Pay button next to the existing express payment options on supported devices.",
                  comments=[("user_005", "Design is signed off; the button sits to the left of the existing options.")]),
        144: dict(type="bug", title="Search suggestions overlap the header on tablets", status="in_review", priority="medium", reporter="user_048", assignee="user_016", sprint="active",
                  labels=["frontend"], description="On tablets in portrait mode the suggestion list covers the site header."),
        146: dict(type="bug", title="Flaky end-to-end tests in the checkout suite", status="todo", priority="high", reporter="user_011", assignee=None, sprint="active", labels=["flaky-test"],
                  description="Three tests of the checkout end-to-end suite fail intermittently on the main branch and hold up merges.",
                  comments=[("user_012", "Seen again twice today. It is always one of the three payment step tests.")]),
        149: dict(type="story", title="Guest checkout with express payment", status="blocked", priority="high", reporter="user_005", assignee="user_015", sprint="active",
                  labels=["frontend", "payments"], description="Customers without an account can pay with an express payment option in two steps.",
                  blocked_reason="The legal review of the guest data retention notice is pending."),
        150: dict(type="story", title="Gift card redemption at checkout", status="todo", priority="medium", reporter="user_005", assignee=None, sprint="active", labels=["frontend", "payments"],
                  description="Customers can pay part or all of an order with a gift card code at checkout on the web storefront.",
                  comments=[("user_005", "Needs to be broken down into subtasks before work starts.")]),
        152: dict(type="task", title="Remove jQuery from the old account pages", status="blocked", priority="medium", reporter="user_011", assignee="user_016", labels=["frontend", "tech-debt"],
                  description="The account pages are the last place that still loads jQuery.",
                  blocked_reason="Depends on the account page redesign, which has not been scheduled yet."),
        154: dict(type="story", title="Product comparison table", status="in_progress", priority="medium", reporter="user_005", assignee="user_012", sprint="active", labels=["frontend", "ux"],
                  description="Customers can compare up to four products side by side."),
        155: dict(type="subtask", parent=154, title="Comparison table layout and styling", status="in_progress", priority="medium", reporter="user_012", assignee="user_016"),
        156: dict(type="subtask", parent=154, title="Attribute data endpoint", status="done", priority="medium", reporter="user_012", assignee="user_014"),
        157: dict(type="subtask", parent=154, title="Add-to-comparison button on the product cards", status="todo", priority="medium", reporter="user_012", assignee=None),
        158: dict(type="bug", title="Order history export times out for large accounts", status="blocked", priority="high", reporter="user_048", assignee="user_017", sprint="planned",
                  labels=["backend", "performance"], description="Exports with more than 5,000 orders run into the 30-second gateway timeout.",
                  blocked_reason="Needs the reporting read replica that arrives with the infrastructure work of the next sprint."),
    },
    "MOB": {
        23: dict(type="bug", title="Coupon code field rejects lowercase codes", status="done", priority="medium", reporter="user_047", assignee="user_021", labels=["android"],
                 description="Codes typed in lowercase were rejected as invalid on Android.", done_after=5),
        52: dict(type="story", title="Saved payment methods", status="in_progress", priority="high", reporter="user_004", assignee="user_020", sprint="active", labels=["ios", "android", "payments"],
                 description="App users can store a card after checkout in the mobile app and pay with it in one tap.",
                 comments=[("user_020", "Three of five subtasks are done. The pay button is in review and the delete flow is being finished.")]),
        53: dict(type="subtask", parent=52, title="Card vault SDK integration", status="done", priority="high", reporter="user_020", assignee="user_020"),
        54: dict(type="subtask", parent=52, title="Saved cards screen (iOS)", status="done", priority="high", reporter="user_020", assignee="user_023"),
        55: dict(type="subtask", parent=52, title="Saved cards screen (Android)", status="done", priority="high", reporter="user_020", assignee="user_021"),
        56: dict(type="subtask", parent=52, title="One-tap pay button", status="in_review", priority="high", reporter="user_020", assignee="user_022"),
        57: dict(type="subtask", parent=52, title="Delete a saved card", status="in_progress", priority="high", reporter="user_020", assignee="user_024"),
        61: dict(type="bug", title="Cart total stays stale after removing a coupon (iOS)", status="todo", priority="high", reporter="user_047", assignee=None, labels=["ios"],
                 description="On iOS the cart total keeps the discount after the coupon is removed until the app is restarted."),
        70: dict(type="story", title="Gift card redemption in the app", status="todo", priority="medium", reporter="user_004", assignee=None, sprint="planned", labels=["ios", "android", "payments"],
                 description="App users can pay with a gift card code in the mobile checkout."),
        78: dict(type="bug", title="Push notification deep links open the wrong screen", status="todo", priority="high", reporter="user_047", assignee=None, sprint="active", labels=["ios", "android"],
                 description="Tapping an order-shipped notification opens the home feed instead of the order.",
                 comments=[("user_052", "Support has received eleven complaints about this since the last release.")]),
        83: dict(type="bug", title="App crashes when the camera permission is denied", status="blocked", priority="critical", reporter="user_047", assignee="user_023", sprint="active", labels=["ios"],
                 description="Denying the camera permission in the barcode scanner crashes the app on iOS 18.",
                 blocked_reason="Waiting for the fix in the vendor's scanner SDK."),
    },
    "PAY": {
        67: dict(type="bug", title="Customers are charged twice when 3-D Secure times out", status="in_progress", priority="high", reporter="user_029", assignee="user_026", sprint="active",
                 labels=["backend", "payments", "customer-reported"],
                 description="When the 3-D Secure challenge times out and the customer retries, both authorisations are captured. Fourteen double charges were refunded by hand last week.",
                 comments=[("user_026", "The retry path creates a second payment intent instead of reusing the first one. Working on an idempotency key."),
                           ("user_008", "Finance had to refund another six double charges yesterday.")]),
    },
    "QA": {
        29: dict(type="task", title="Flaky checkout end-to-end tests in the nightly run", status="in_progress", priority="medium", reporter="user_045", assignee="user_046", sprint="active",
                 labels=["flaky-test"], description="Track and quarantine the checkout tests that fail intermittently in the nightly run of the QA pipeline."),
    },
    "DSN": {
        21: dict(type="task", title="Button component: add a loading state", status="in_progress", priority="medium", reporter="user_041", assignee="user_016", sprint="active", labels=["frontend", "ux"],
                 description="Buttons need a spinner state for actions that take longer than a second."),
        27: dict(type="task", title="Document the spacing tokens", status="todo", priority="low", reporter="user_041", assignee="user_016", labels=["documentation"],
                 description="Add usage examples for the spacing scale to the guidelines."),
    },
    "DWH": {
        35: dict(type="task", title="Backfill the orders fact table for 2024", status="todo", priority="medium", reporter="user_031", assignee=None, sprint="active", labels=["analytics"],
                 description="The 2024 partitions were loaded with the old currency logic and have to be rebuilt."),
    },
    "OPS": {
        36: dict(type="task", title="Tune the alert thresholds of the checkout latency monitor", status="in_progress", priority="medium", reporter="user_036", assignee="user_037", sprint="active",
                 labels=["infrastructure"], description="The monitor pages the on-call engineer for short spikes that resolve on their own."),
    },
    "API": {
        30: dict(type="story", title="Webhooks for order status changes", status="todo", priority="medium", reporter="user_051", assignee=None, sprint="active", labels=["backend"],
                 description="Integrators can subscribe to order status changes instead of polling the orders endpoint."),
    },
    "SEC": {
        12: dict(type="bug", title="Session cookie is missing the Secure flag on the admin subdomain", status="in_progress", priority="high", reporter="user_039", assignee="user_039", sprint="active",
                 labels=["security"], description="Finding 7 of the January penetration test."),
    },
    "LEGACY": {
        9: dict(type="story", title="Saved payment methods (legacy checkout)", status="done", priority="medium", reporter="user_005", assignee="user_014", labels=["backend"],
                description="First version of stored cards in the retired storefront.", done_after=30),
        17: dict(type="story", title="Gift card redemption at checkout", status="done", priority="medium", reporter="user_005", assignee="user_012", labels=["frontend"],
                 description="Gift card payments in the retired storefront. Superseded by the new web storefront.", done_after=21),
    },
}

STATUS_PATHS = {
    "todo": [],
    "in_progress": ["in_progress"],
    "in_review": ["in_progress", "in_review"],
    "blocked": ["in_progress", "blocked"],
    "done": ["in_progress", "in_review", "done"],
}


def _pick_weighted(rng, weighted):
    total = sum(weight for _, weight in weighted)
    roll = rng.uniform(0, total)
    acc = 0.0
    for value, weight in weighted:
        acc += weight
        if roll <= acc:
            return value
    return weighted[-1][0]


def _email(name: str) -> str:
    return name.lower().replace(" ", ".").replace("'", "") + "@" + EMAIL_DOMAIN


def seed(db, rng, initial_time: datetime) -> None:  # noqa: C901 - linear data script
    now = initial_time
    today = now.date()
    latest = now - timedelta(minutes=5)  # nothing in the seed happens later than this

    def ago(days: float = 0, hours: float = 0, minutes: float = 0) -> datetime:
        return now - timedelta(days=days, hours=hours, minutes=minutes)

    def clamp(moment: datetime) -> datetime:
        return min(moment, latest)

    def day(offset: int) -> str:
        return (today + timedelta(days=offset)).isoformat()

    # ---------------------------------------------------------------- teams, users, labels
    db.insert_many("teams", [{"id": t, "name": n, "description": d} for t, n, d in TEAMS])
    db.insert_many(
        "users",
        [
            {"id": uid, "name": name, "email": _email(name), "title": title, "team_id": team, "role": role, "is_active": active,
             "created_at": to_iso(ago(days=2200 - index * 15, hours=index % 7))}
            for index, (uid, name, title, team, role, active) in enumerate(USERS)
        ],
    )
    db.insert_many("labels", [{"name": name, "description": description} for name, description in LABELS])
    user_role = {uid: role for uid, _n, _t, _team, role, _a in USERS}
    user_active = {uid: bool(active) for uid, _n, _t, _team, _r, active in USERS}

    # ---------------------------------------------------------------- projects, memberships, sprints
    project_created: dict[str, datetime] = {}
    project_rows = []
    for key, name, description, visibility, status, team, lead, age, _count, _labels, _components in PROJECTS:
        project_created[key] = ago(days=age, hours=2)
        project_rows.append({"key": key, "name": name, "description": description, "visibility": visibility, "status": status, "team_id": team,
                             "created_by": lead, "created_at": to_iso(project_created[key])})
    db.insert_many("projects", project_rows)

    membership_rows = []
    for key, entries in MEMBERSHIPS.items():
        creator = entries[0][0]
        for index, (uid, role) in enumerate(entries):
            added = project_created[key] + timedelta(days=0 if index == 0 else min(3 + index * 4, 60), minutes=index * 7)
            membership_rows.append({"project_key": key, "user_id": uid, "role": role, "added_by": creator, "added_at": to_iso(clamp(added))})
    db.insert_many("project_memberships", membership_rows)

    sprint_rows = []
    sprints: dict[str, list[dict]] = {}
    counter = 0
    for key in sorted(SPRINTS):
        sprints[key] = []
        for name, goal, state, start, end in SPRINTS[key]:
            counter += 1
            start_day, end_day = today + timedelta(days=start), today + timedelta(days=end)
            started = datetime(start_day.year, start_day.month, start_day.day, 9, 0, tzinfo=now.tzinfo) if state != "planned" else None
            completed = datetime(end_day.year, end_day.month, end_day.day, 16, 0, tzinfo=now.tzinfo) if state == "closed" else None
            created = datetime(start_day.year, start_day.month, start_day.day, 10, 0, tzinfo=now.tzinfo) - timedelta(days=21)
            row = {"id": f"sprint_{counter:03d}", "project_key": key, "name": name, "goal": goal, "state": state,
                   "start_date": start_day.isoformat(), "end_date": end_day.isoformat(),
                   "started_at": to_iso(started) if started else None, "completed_at": to_iso(completed) if completed else None,
                   "created_at": to_iso(clamp(created))}
            sprint_rows.append(row)
            sprints[key].append(row)
    db.insert_many("sprints", sprint_rows)

    def sprint_of(key: str, state: str) -> dict | None:
        return next((s for s in sprints[key] if s["state"] == state), None)

    # ---------------------------------------------------------------- creation schedule (drawn before any bulk data)
    # Issue numbers follow creation order. The first half of a project's issues is spread over its early history, the
    # second half over the recent months, so that the last sprints have realistic contents.
    schedule: dict[str, dict[int, datetime]] = {}
    for key, _n, _d, _v, status, _t, _l, age, count, _labels, _components in PROJECTS:
        ages = []
        for number in range(1, count + 1):
            fraction = (number - 0.5) / count
            if status == "archived":  # the archived project went quiet long ago
                base, spacing = age - (age - 425.0) * fraction, (age - 425.0) / count
            else:
                recent = min(150.0, 0.45 * age)
                if fraction <= 0.5:
                    base, spacing = age - (age - recent) * fraction / 0.5, (age - recent) / (0.5 * count)
                else:
                    base, spacing = recent * (1.0 - fraction) / 0.5, recent / (0.5 * count)
            ages.append(max(0.12, base + rng.uniform(-0.35, 0.35) * spacing))
        ages.sort(reverse=True)
        schedule[key] = {number: ago(days=ages[number - 1]) for number in range(1, count + 1)}

    # ---------------------------------------------------------------- issue builders
    issues: dict[str, dict] = {}
    issue_labels: list[dict] = []
    comments: list[dict] = []
    attachments: list[dict] = []
    activity: list[dict] = []

    def log(key: str, issue_key: str, actor: str, action: str, field, old, new, at: datetime) -> None:
        activity.append({"project_key": key, "issue_key": issue_key, "actor_id": actor, "action": action, "field": field,
                         "old_value": old, "new_value": new, "created_at": to_iso(at), "_seq": len(activity)})

    def add_issue(key, number, *, itype, title, description, status, priority, reporter, assignee, created, parent=None, sprint=None,
                  due=None, labels=(), blocked_reason=None, completed=None, changed=None, thread=(), files=()):
        """Insert one issue with a coherent history. ``thread`` = [(author, body, at)], ``files`` = [(name, type, size, uploader, at)]."""
        issue_key = f"{key}-{number}"
        end = completed if status == "done" else (changed or created)
        end = clamp(max(end, created))
        last = created
        log(key, issue_key, reporter, "created", None, None, None, created)
        if assignee:
            at = clamp(min(created + timedelta(minutes=4 + number % 50), end))
            log(key, issue_key, reporter, "assigned", "assignee_id", None, assignee, at)
            last = max(last, at)
        path = STATUS_PATHS[status]
        previous = "todo"
        span = (end - created).total_seconds()
        for step, target in enumerate(path, start=1):
            at = clamp(created + timedelta(seconds=span * step / len(path)))
            log(key, issue_key, assignee or reporter, "status_changed", "status", previous, target, at)
            previous = target
            last = max(last, at)
        for author, body, at in thread:
            at = clamp(at)
            comments.append({"issue_key": issue_key, "author_id": author, "body": body, "created_at": to_iso(at), "_seq": len(comments)})
            last = max(last, at)
        for filename, content_type, size, uploader, at in files:
            attachments.append({"issue_key": issue_key, "filename": filename, "content_type": content_type, "size_bytes": size,
                                "uploaded_by": uploader, "created_at": to_iso(clamp(at)), "_seq": len(attachments)})
        for label in labels:
            issue_labels.append({"issue_key": issue_key, "label": label})
        issues[issue_key] = {
            "key": issue_key, "project_key": key, "number": number, "issue_type": itype, "title": title, "description": description,
            "status": status, "priority": priority, "reporter_id": reporter, "assignee_id": assignee,
            "parent_key": f"{key}-{parent}" if parent else None, "sprint_id": sprint["id"] if sprint else None, "due_date": due,
            "blocked_reason": blocked_reason if status == "blocked" else None,
            "created_at": to_iso(created), "updated_at": to_iso(last), "completed_at": to_iso(end) if status == "done" else None,
        }
        return issues[issue_key]

    def spread(start: datetime, end: datetime, count: int) -> list[datetime]:
        """``count`` moments strictly inside ``start``…``end``, in order."""
        span = max((end - start).total_seconds(), 120.0)
        return [start + timedelta(seconds=span * (index + 1) / (count + 1)) for index in range(count)]

    # ---------------------------------------------------------------- fixtures (oracle tasks + distractors)
    for key, specs in FIXTURES.items():
        times = schedule[key]
        done_at: dict[int, datetime] = {}
        # Completion times first: a done parent is completed after each of its subtasks.
        for number in sorted(specs):
            spec = specs[number]
            if spec["status"] == "done" and spec["type"] != "subtask":
                children = [n for n, s in specs.items() if s.get("parent") == number]
                completed = times[number] + timedelta(days=spec.get("done_after", 9))
                for child in children:
                    completed = max(completed, times[child] + timedelta(days=4))
                done_at[number] = clamp(completed)
        for number in sorted(specs):
            spec = specs[number]
            if spec["status"] == "done" and spec["type"] == "subtask":
                done_at[number] = clamp(min(times[number] + timedelta(days=2), ago(days=1)))
        for number in sorted(specs):
            spec = specs[number]
            created = times[number]
            status = spec["status"]
            completed = done_at.get(number)
            changed = None
            if status not in ("done", "todo"):
                changed = clamp(created + (latest - created) * 0.7)
            window_end = completed if status == "done" else ago(hours=3)
            moments = spread(created, max(window_end, created + timedelta(minutes=30)), len(spec.get("comments", ())) + len(spec.get("files", ())))
            file_specs = spec.get("files", ())
            thread = [(author, body, moments[len(file_specs) + index]) for index, (author, body) in enumerate(spec.get("comments", ()))]
            files = [(name, ctype, size, uploader, moments[index]) for index, (name, ctype, size, uploader) in enumerate(file_specs)]
            slot = spec.get("sprint")
            sprint = sprint_of(key, slot) if isinstance(slot, str) else (sprints[key][slot] if isinstance(slot, int) else None)
            add_issue(
                key, number, itype=spec["type"], title=spec["title"], description=spec.get("description", ""), status=status,
                priority=spec["priority"], reporter=spec["reporter"], assignee=spec.get("assignee"), created=created, parent=spec.get("parent"),
                sprint=sprint, due=day(spec["due"]) if spec.get("due") is not None else None, labels=spec.get("labels", ()),
                blocked_reason=spec.get("blocked_reason"), completed=completed, changed=changed, thread=thread, files=files,
            )

    # ---------------------------------------------------------------- bulk
    release_counter = [40]
    for key, _name, _desc, _vis, project_status, _team, _lead, _age, count, label_pool, components in PROJECTS:
        times = schedule[key]
        fixture_numbers = set(FIXTURES.get(key, {}))
        taken = set(fixture_numbers)
        entries = MEMBERSHIPS[key]
        workers = [uid for uid, role in entries if role == "member" and uid != RESERVED_ASSIGNEE]
        active_workers = [uid for uid in workers if user_active[uid]]
        leads = [uid for uid, role in entries if role == "lead"]
        reporters = [uid for uid, role in entries if role in ("member", "lead") and user_active[uid] and uid != RESERVED_ASSIGNEE]
        commenters = [uid for uid, _role in entries if user_active[uid] and uid != RESERVED_ASSIGNEE]
        viewers = [uid for uid, role in entries if role == "viewer"]
        pool = [label for label in label_pool if label not in RESERVED_LABELS]
        active_sprint, planned_sprint = sprint_of(key, "active"), sprint_of(key, "planned")
        used_titles = {spec["title"] for spec in FIXTURES.get(key, {}).values()}
        allow_blocked = key != "WEB"  # every blocked storefront issue is a hand-written fixture

        def pick_title(templates, component):
            for _ in range(40):
                title = rng.choice(templates).format(c=component)
                title = title[0].upper() + title[1:]
                if title not in used_titles:
                    used_titles.add(title)
                    return title
                component = rng.choice(components)
            raise ValueError(f"ran out of distinct titles for {key}")

        def pick_assignee(open_issue: bool) -> str:
            candidates = active_workers if open_issue else workers
            if leads and rng.random() < 0.12:
                return rng.choice(leads)
            return rng.choice(candidates)

        def make_thread(created, end, how_many, assignee, reporter):
            thread = []
            for at in spread(created, end, how_many):
                if viewers and rng.random() < 0.1:
                    thread.append((rng.choice(viewers), rng.choice(STAKEHOLDER_COMMENTS), at))
                else:
                    author = assignee if assignee and rng.random() < 0.5 else rng.choice(commenters)
                    thread.append((author if user_active.get(author) else reporter, rng.choice(COMMENTS), at))
            return thread

        number = 0
        while number < count:
            number += 1
            if number in taken:
                continue
            taken.add(number)
            created = times[number]
            current = project_status == "active" and (number - 0.5) / count > 0.66
            if not current:
                status = "done"
            else:
                weights = [("done", 18), ("todo", 40), ("in_progress", 22), ("in_review", 10)] + ([("blocked", 10)] if allow_blocked else [])
                status = _pick_weighted(rng, weights)
            itype = _pick_weighted(rng, [("story", 22), ("task", 42), ("bug", 36)])
            priority = _pick_weighted(rng, [("low", 20), ("medium", 45), ("high", 27), ("critical", 8)])
            component = rng.choice(components)
            templates = {"story": STORY_TITLES, "task": TASK_TITLES, "bug": BUG_TITLES}[itype]
            title = pick_title(templates, component)
            release_counter[0] += 1
            fields = {"c": component, "n": rng.randint(3, 40), "rel": f"{2025 + release_counter[0] % 2}.{rng.randint(1, 12)}"}
            description = rng.choice({"story": STORY_DESCRIPTIONS, "task": TASK_DESCRIPTIONS, "bug": BUG_DESCRIPTIONS}[itype]).format(**fields)
            reporter = rng.choice(reporters)

            # Subtasks take the next free numbers after their parent.
            child_numbers: list[int] = []
            if rng.random() < {"story": 0.35, "task": 0.08, "bug": 0.0}[itype]:
                free = [n for n in range(number + 1, min(number + 7, count + 1)) if n not in taken]
                child_numbers = free[: _pick_weighted(rng, [(2, 45), (3, 40), (4, 15)])]

            completed = changed = None
            sprint = None
            if status == "done":
                earliest = created + timedelta(hours=2)
                if child_numbers:
                    needed = times[child_numbers[-1]] + timedelta(days=rng.uniform(1.0, 6.0))
                    if needed > ago(hours=3):
                        child_numbers = []  # these subtasks could not be finished before the frozen present
                    else:
                        earliest = max(earliest, needed)
                # Most finished work was planned into a sprint and completed inside that sprint's window.
                windows = []
                for candidate in sprints[key]:
                    if candidate["state"] == "planned" or (candidate["state"] == "active" and not current):
                        continue
                    opens = datetime.fromisoformat(candidate["start_date"] + "T09:00:00+00:00")
                    closes = min(datetime.fromisoformat(candidate["end_date"] + "T16:00:00+00:00"), ago(hours=3))
                    low = max(earliest, opens)
                    if low < closes and opens - created <= timedelta(days=120):
                        # Recently finished work mostly belongs to the sprint that is running now.
                        windows += [(candidate, low, closes)] * (3 if candidate["state"] == "active" else 1)
                if windows and rng.random() < 0.85:
                    sprint, low, closes = rng.choice(windows)
                    completed = low + (closes - low) * rng.random()
                else:
                    completed = max(created + timedelta(days=rng.uniform(1.0, 24.0)), earliest)
                    if completed > ago(hours=3):
                        if created > ago(hours=30):
                            status, completed = "todo", None  # created too recently to be finished already
                        else:
                            completed = earliest + (ago(hours=3) - earliest) * rng.uniform(0.3, 0.95)
            if status == "todo" and rng.random() < 0.45:
                assignee = None
            else:
                assignee = pick_assignee(status != "done")
            if status not in ("done", "todo"):
                changed = clamp(created + (latest - created) * rng.uniform(0.3, 0.95))

            if status != "done" and active_sprint is not None:
                roll = rng.random()
                if status in ("in_progress", "in_review"):
                    sprint = active_sprint if roll < 0.8 else None
                elif status == "todo":
                    sprint = active_sprint if roll < 0.4 else (planned_sprint if roll < 0.65 else None)
                else:  # blocked
                    sprint = active_sprint if roll < 0.5 else (planned_sprint if roll < 0.6 else None)

            due = None
            if rng.random() < (0.25 if status == "done" else 0.38):
                due = (created.date() + timedelta(days=rng.randint(5, 45))).isoformat()
            labels = rng.sample(pool, k=min(len(pool), _pick_weighted(rng, [(0, 38), (1, 44), (2, 18)])))
            blocked_reason = None
            if status == "blocked":
                blocked_reason = rng.choice([
                    "Waiting for a decision from the product owner.", "Depends on a fix in an upstream library.",
                    "Waiting for access to the production data sample.", "On hold until the vendor contract is signed.",
                ])
            end = completed if status == "done" else ago(hours=2)
            how_many = _pick_weighted(rng, [(0, 12), (1, 27), (2, 31), (3, 19), (4, 8), (5, 3)])
            thread = make_thread(created, max(end, created + timedelta(minutes=20)), how_many, assignee, reporter)
            files = []
            if rng.random() < 0.17:
                for _ in range(1 if rng.random() < 0.8 else 2):
                    name, ctype = rng.choice({"story": STORY_FILES, "task": TASK_FILES, "bug": BUG_FILES}[itype])
                    at = created + (max(end, created + timedelta(minutes=20)) - created) * rng.uniform(0.02, 0.6)
                    files.append((name.format(n=rng.randint(1, 9)), ctype, rng.randint(12_000, 6_500_000), rng.choice([reporter, assignee or reporter]), at))
            add_issue(key, number, itype=itype, title=title, description=description, status=status, priority=priority, reporter=reporter,
                      assignee=assignee, created=created, sprint=sprint, due=due, labels=sorted(labels), blocked_reason=blocked_reason,
                      completed=completed, changed=changed, thread=thread, files=files)

            # ---- subtasks, consistent with the parent's status
            sub_titles = rng.sample(SUBTASK_TITLES, k=len(child_numbers))
            sub_statuses = []
            for _ in child_numbers:
                if status == "done":
                    sub_statuses.append("done")
                elif status == "todo":
                    sub_statuses.append("todo")
                elif status == "in_progress":
                    sub_statuses.append(_pick_weighted(rng, [("done", 40), ("in_progress", 30), ("todo", 30)]))
                elif status == "in_review":
                    sub_statuses.append(_pick_weighted(rng, [("done", 70), ("in_review", 30)]))
                else:
                    sub_statuses.append(_pick_weighted(rng, [("done", 35), ("todo", 45), ("in_progress", 20)]))
            if status == "in_progress" and sub_statuses and all(s == "done" for s in sub_statuses):
                sub_statuses[-1] = "in_progress"
            for child, sub_title, sub_status in zip(child_numbers, sub_titles, sub_statuses):
                taken.add(child)
                sub_created = times[child]
                if sub_status == "todo" and rng.random() < 0.4:
                    sub_assignee = None
                elif assignee and assignee in workers and (sub_status == "done" or user_active[assignee]) and rng.random() < 0.5:
                    sub_assignee = assignee
                else:
                    sub_assignee = rng.choice(active_workers if sub_status != "done" else workers)
                sub_completed = sub_changed = None
                if sub_status == "done":
                    limit = completed if status == "done" else ago(hours=4)
                    limit = max(limit, sub_created + timedelta(minutes=30))
                    sub_completed = clamp(sub_created + (limit - sub_created) * rng.uniform(0.4, 0.95))
                elif sub_status != "todo":
                    sub_changed = clamp(sub_created + (latest - sub_created) * rng.uniform(0.3, 0.95))
                sub_end = sub_completed if sub_status == "done" else ago(hours=2)
                sub_thread = make_thread(sub_created, max(sub_end, sub_created + timedelta(minutes=20)), _pick_weighted(rng, [(0, 60), (1, 30), (2, 10)]), sub_assignee, reporter)
                add_issue(key, child, itype="subtask", title=sub_title, description=rng.choice(SUBTASK_DESCRIPTIONS), status=sub_status, priority=priority,
                          reporter=assignee or reporter, assignee=sub_assignee, created=sub_created, parent=number, completed=sub_completed,
                          changed=sub_changed, thread=sub_thread)

    # ---------------------------------------------------------------- write everything
    ordered = sorted(issues.values(), key=lambda row: (row["project_key"], row["number"]))
    db.insert_many("issues", ordered)
    db.insert_many("issue_labels", sorted(issue_labels, key=lambda row: (row["issue_key"], row["label"])))
    comments.sort(key=lambda row: (row["created_at"], row["_seq"]))
    db.insert_many("comments", [{"id": f"cmt_{1000 + index}", "issue_key": row["issue_key"], "author_id": row["author_id"], "body": row["body"],
                                 "created_at": row["created_at"]} for index, row in enumerate(comments, start=1)])
    attachments.sort(key=lambda row: (row["created_at"], row["_seq"]))
    db.insert_many("attachments", [{"id": f"att_{index:04d}", "issue_key": row["issue_key"], "filename": row["filename"], "content_type": row["content_type"],
                                    "size_bytes": row["size_bytes"], "uploaded_by": row["uploaded_by"], "created_at": row["created_at"]}
                                   for index, row in enumerate(attachments, start=1)])
    activity.sort(key=lambda row: (row["created_at"], row["_seq"]))
    db.insert_many("activity_log", [{"id": index, "project_key": row["project_key"], "issue_key": row["issue_key"], "actor_id": row["actor_id"],
                                     "action": row["action"], "field": row["field"], "old_value": row["old_value"], "new_value": row["new_value"],
                                     "created_at": row["created_at"]} for index, row in enumerate(activity, start=1)])

    # ---------------------------------------------------------------- invariants (abort the build when the data is inconsistent)
    start = to_iso(now)
    problems: list[str] = []
    member_role = {(key, uid): role for key, entries in MEMBERSHIPS.items() for uid, role in entries}
    sprint_by_id = {row["id"]: row for row in sprint_rows}
    for issue in ordered:
        key, issue_key = issue["project_key"], issue["key"]
        if issue["created_at"] >= start or issue["updated_at"] >= start or (issue["completed_at"] or "") >= start:
            problems.append(f"{issue_key}: timestamp not before the initial time")
        if issue["assignee_id"] and member_role.get((key, issue["assignee_id"])) not in ("member", "lead"):
            problems.append(f"{issue_key}: assignee {issue['assignee_id']} is not a member/lead of {key}")
        if issue["assignee_id"] and issue["status"] != "done" and not user_active[issue["assignee_id"]]:
            problems.append(f"{issue_key}: open issue assigned to an inactive user")
        if issue["due_date"] and issue["due_date"] < issue["created_at"][:10]:
            problems.append(f"{issue_key}: due date before creation")
        if issue["parent_key"]:
            parent = issues[issue["parent_key"]]
            if parent["parent_key"]:
                problems.append(f"{issue_key}: nested subtask")
            if parent["status"] == "done" and issue["status"] != "done":
                problems.append(f"{issue_key}: open subtask of a done parent")
            if parent["status"] == "done" and issue["completed_at"] > parent["completed_at"]:
                problems.append(f"{issue_key}: completed after its parent")
            if issue["created_at"] < parent["created_at"]:
                problems.append(f"{issue_key}: created before its parent")
        if issue["sprint_id"]:
            sprint = sprint_by_id[issue["sprint_id"]]
            if sprint["project_key"] != key:
                problems.append(f"{issue_key}: sprint of another project")
            if sprint["state"] == "closed" and issue["status"] != "done":
                problems.append(f"{issue_key}: open issue in a closed sprint")
            if sprint["state"] == "planned" and issue["status"] == "done":
                problems.append(f"{issue_key}: done issue in a planned sprint")
        fixture = FIXTURES.get(key, {}).get(issue["number"])
        if fixture is None:
            text = f"{issue['title']} {issue['description']}".lower()
            if any(word in text for word in RESERVED_WORDS):
                problems.append(f"{issue_key}: bulk issue uses a reserved word")
            if issue["assignee_id"] == RESERVED_ASSIGNEE or issue["reporter_id"] == RESERVED_ASSIGNEE:
                problems.append(f"{issue_key}: bulk issue involves the reserved assignee")
            if key == "WEB" and issue["status"] == "blocked":
                problems.append(f"{issue_key}: bulk issue is blocked in WEB")
    numbers_by_project: dict[str, list[dict]] = {}
    for issue in ordered:
        numbers_by_project.setdefault(issue["project_key"], []).append(issue)
    for key, rows in numbers_by_project.items():
        if [row["number"] for row in rows] != list(range(1, len(rows) + 1)):
            problems.append(f"{key}: issue numbers are not contiguous")
        if any(a["created_at"] > b["created_at"] for a, b in zip(rows, rows[1:])):
            problems.append(f"{key}: creation times do not follow the issue numbers")
    fixture_comment_bodies = {body for specs in FIXTURES.values() for spec in specs.values() for _a, body in spec.get("comments", ())}
    for row in comments:
        if row["created_at"] >= start:
            problems.append(f"comment on {row['issue_key']}: not before the initial time")
        if (issues[row["issue_key"]]["project_key"], row["author_id"]) not in member_role:
            problems.append(f"comment on {row['issue_key']}: author {row['author_id']} is not a project member")
        if row["body"] not in fixture_comment_bodies and any(word in row["body"].lower() for word in RESERVED_WORDS):
            problems.append(f"comment on {row['issue_key']}: bulk comment uses a reserved word")
    for row in issue_labels:
        fixture = FIXTURES.get(issues[row["issue_key"]]["project_key"], {}).get(issues[row["issue_key"]]["number"])
        if row["label"] in RESERVED_LABELS and fixture is None:
            problems.append(f"{row['issue_key']}: bulk issue carries the reserved label {row['label']}")
    for key in sprints:
        if sum(1 for s in sprints[key] if s["state"] == "active") > 1:
            problems.append(f"{key}: more than one active sprint")
    for (key, uid), role in member_role.items():
        if role == "lead" and user_role[uid] not in ("project_lead", "admin"):
            problems.append(f"{key}: lead {uid} does not hold the project_lead role")
    for row in project_rows + sprint_rows:
        text = " ".join(str(row.get(field, "")) for field in ("name", "description", "goal")).lower()
        if any(word in text for word in ("regression", "escalat")):
            problems.append(f"{row.get('key') or row.get('id')}: project/sprint text uses a word reserved for task prompts")
    if problems:
        raise ValueError("seed invariants violated: " + "; ".join(problems[:20]))
