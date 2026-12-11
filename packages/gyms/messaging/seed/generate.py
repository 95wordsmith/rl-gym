"""Deterministic seed generator for the Messaging & Collaboration gym.

Called once per gym version to build the immutable template database. Everything is derived from
``rng`` (seeded with ``SEED``) and ``initial_time`` (the gym's frozen start time), so the output is
identical on every machine.

Layout: hand-written *fixtures* (the people, channels, threads and direct messages that oracle tasks
rely on, including deliberate look-alikes) plus a realistic bulk of generated chatter around them.
Bulk text never contains the fixture keywords listed in ``RESERVED_WORDS`` (the build fails if it
does), so task ground truth stays unambiguous.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from rlgym_sdk import parse_iso, to_iso

SEED = 20260210

L, F = "ws_larkspur", "ws_fjord"
WORKSPACES = [
    (L, "Larkspur Labs", "Company workspace of Larkspur Labs: engineering, product and go-to-market teams.", "2023-05-01 08:00"),
    (F, "Fjord Freight Rollout", "Shared workspace for the Fjord Freight rollout: Larkspur's delivery team and Fjord Freight staff.", "2025-04-07 08:00"),
]

# (number, name, title, team, role, workspaces) - "LF" means member of both workspaces.
PEOPLE = [
    (1, "Victor Hale", "Chief Technology Officer", "Leadership", "admin", "LF"),
    (2, "Lucia Marin", "VP of Engineering", "Leadership", "admin", "L"),
    (3, "Omar Farouk", "IT Systems Administrator", "IT", "admin", "LF"),
    (4, "Henrik Solberg", "VP of Product", "Leadership", "member", "L"),
    (5, "Beatrix Lang", "Chief of Staff", "Leadership", "member", "L"),
    (6, "Anders Holm", "Head of Sales", "Sales", "member", "L"),
    (7, "Yasmin Qureshi", "Head of Marketing", "Marketing", "member", "L"),
    (8, "Gideon Marsh", "Head of Customer Support", "Customer Support", "member", "L"),
    (9, "Ines Carvalho", "Head of People", "People Ops", "member", "L"),
    (10, "Tobias Renner", "Finance Director", "Finance", "member", "L"),
    (11, "Mei-Ling Zhou", "Director of Data", "Data Engineering", "member", "L"),
    (12, "Kofi Mensah", "Solutions Engineer", "Sales", "member", "LF"),
    (13, "Hannah Whitlock", "Customer Success Manager", "Customer Support", "member", "LF"),
    (14, "Mara Ellison", "Technical Program Manager", "Platform Engineering", "member", "LF"),
    (15, "Dmitri Volkov", "Principal Engineer", "Platform Engineering", "member", "L"),
    (16, "Aiko Tanaka", "Senior Backend Engineer", "Platform Engineering", "member", "L"),
    (17, "Felix Brandt", "Backend Engineer", "Platform Engineering", "member", "L"),
    (18, "Nadia Rahman", "Backend Engineer", "Platform Engineering", "member", "L"),
    (19, "Julian Okafor", "Engineering Manager", "Infrastructure", "member", "L"),
    (20, "Rafael Costa", "Engineering Manager", "Platform Engineering", "member", "LF"),
    (21, "Sarah Chen", "Staff Engineer", "Platform Engineering", "member", "LF"),
    (22, "Wendy Aldana", "Site Reliability Engineer", "Infrastructure", "member", "L"),
    (23, "Lena Fischer", "Senior Backend Engineer", "Platform Engineering", "member", "L"),
    (24, "Mateo Reyes", "Integration Engineer", "Platform Engineering", "member", "LF"),
    (25, "Sunita Rao", "Site Reliability Engineer", "Infrastructure", "member", "L"),
    (26, "Daniel Novak", "Senior Site Reliability Engineer", "Infrastructure", "member", "L"),
    (27, "Pavel Dvorak", "Network Engineer", "Infrastructure", "member", "L"),
    (28, "Greta Lindholm", "Security Engineer", "Infrastructure", "member", "L"),
    (29, "Chris Olsen", "Backend Engineer", "Platform Engineering", "member", "L"),
    (30, "Amara Diallo", "Engineering Manager", "Mobile", "member", "L"),
    (31, "Jonas Becker", "iOS Engineer", "Mobile", "member", "L"),
    (32, "Ibrahim Haddad", "Release Manager", "Release Engineering", "member", "L"),
    (33, "Rosa Jimenez", "Android Engineer", "Mobile", "member", "L"),
    (34, "Theo Marchetti", "Frontend Engineer", "Web Frontend", "member", "L"),
    (35, "Layla Hassan", "Senior Frontend Engineer", "Web Frontend", "member", "L"),
    (36, "Imani Okoye", "Data Engineer", "Data Engineering", "member", "L"),
    (37, "Viktor Sandberg", "Analytics Engineer", "Data Engineering", "member", "L"),
    (38, "Priya Natarajan", "Senior Product Manager", "Product", "member", "LF"),
    (39, "Elliot Graves", "Product Manager", "Product", "member", "L"),
    (40, "Camille Dubois", "Design Lead", "Design", "member", "L"),
    (41, "Bruno Tavares", "Product Designer", "Design", "member", "L"),
    (42, "Signe Lund", "UX Researcher", "Design", "member", "L"),
    (43, "Oksana Melnyk", "QA Lead", "QA", "member", "L"),
    (44, "Marcus Bell", "Support Team Lead", "Customer Support", "member", "LF"),
    (45, "Farah Siddiqui", "Support Engineer", "Customer Support", "member", "LF"),
    (46, "Quentin Leroy", "QA Engineer", "QA", "member", "L"),
    (47, "Sara Chen", "Content Marketing Lead", "Marketing", "member", "L"),
    (48, "Dalia Mansour", "Product Marketing Manager", "Marketing", "member", "L"),
    (49, "Emre Yildiz", "Account Executive", "Sales", "member", "L"),
    (50, "Tessa Vaughn", "Account Executive", "Sales", "member", "LF"),
    (51, "Hugo Lambert", "Sales Development Representative", "Sales", "member", "L"),
    (52, "Zainab Bello", "Recruiter", "People Ops", "member", "L"),
    (53, "Arjun Mehta", "Financial Analyst", "Finance", "member", "L"),
    (54, "Nikolai Petrov", "IT Support Specialist", "IT", "member", "L"),
    (55, "Chris Olson", "Backend Engineer", "Platform Engineering", "member", "L"),
    (56, "Maya Goldberg", "Release Engineer", "Release Engineering", "member", "L"),
    (57, "Stellan Berg", "Build Engineer", "Release Engineering", "member", "L"),
    (58, "Paloma Ortega", "Technical Writer", "Product", "member", "L"),
    (59, "Noor Abbasi", "Contract QA Engineer", "QA", "guest", "L"),
    (60, "Tomasz Wrona", "Contract Technical Writer", "Product", "guest", "L"),
    (61, "Ingrid Halvorsen", "Chief Operating Officer", "Operations", "member", "F"),
    (62, "Leif Andersen", "Head of IT", "IT", "admin", "F"),
    (63, "Astrid Nygaard", "Program Manager", "Operations", "member", "F"),
    (64, "Magnus Dahl", "Dispatch Operations Manager", "Dispatch", "member", "F"),
    (65, "Sofie Brekke", "Dispatch Supervisor", "Dispatch", "member", "F"),
    (66, "Erik Johansen", "Warehouse Systems Analyst", "Warehouse", "member", "F"),
    (67, "Kari Sorensen", "Training Coordinator", "People & Training", "member", "F"),
    (68, "Daniel Nowak", "IT Infrastructure Lead", "IT", "member", "F"),
    (69, "Petra Lindgren", "Integration Developer", "IT", "member", "F"),
    (70, "Olav Kristiansen", "Database Administrator", "IT", "member", "F"),
    (71, "Marit Solheim", "Finance Controller", "Finance", "member", "F"),
    (72, "Bjorn Eriksen", "Fleet Manager", "Fleet", "member", "F"),
    (73, "Liv Haugen", "Customer Service Lead", "Customer Service", "member", "F"),
    (74, "Rune Pettersen", "Customer Service Agent", "Customer Service", "member", "F"),
    (75, "Tuva Berge", "Dispatch Coordinator", "Dispatch", "member", "F"),
    (76, "Sindre Moen", "Warehouse Supervisor", "Warehouse", "member", "F"),
    (77, "Elin Strand", "Business Analyst", "Operations", "member", "F"),
    (78, "Gareth Pryce", "External Logistics Consultant", "Operations", "guest", "F"),
    (79, "Deploy Bot", "Deployment notifications", "Infrastructure", "member", "L"),
    (80, "PagerBot", "Alerting notifications", "Infrastructure", "member", "L"),
]
BOTS = {79, 80}
DEACTIVATED = {55: "2025-11-27 17:00"}  # Chris Olson left the company; his memberships were never cleaned up.
COMPANY = {59: ("Brightline QA", "brightline-qa.example"), 60: ("Wrona Writing", "wrona-writing.example"), 78: ("Pryce Advisory", "pryce-advisory.example")}
CREATED = {59: "2025-09-01 09:00", 60: "2025-10-06 09:00", 79: "2024-01-15 12:00", 80: "2024-01-15 12:05"}
STATUS = {14: "Heads-down on the Atlas program", 21: "Reviewing design docs", 26: "On call this week", 32: "Release week prep", 47: "Writing", 63: "In workshops most of the day"}
TIMEZONES = ["Europe/Berlin", "Europe/London", "America/New_York", "Europe/Lisbon", "America/Toronto"]

ENG = ("Platform Engineering", "Infrastructure", "Mobile", "Release Engineering", "Web Frontend", "Data Engineering", "QA")

# number, workspace, name, private, declared creation date, archived at, admins (first one created it),
# message category, bulk top-level messages, topic, purpose
CHANNELS = [
    (1, L, "general", 0, "2023-05-02", None, [1, 3], "general", 60, "Company-wide chatter and day-to-day questions", "Default channel for everyone at Larkspur Labs."),
    (2, L, "announcements", 0, "2023-05-02", None, [2, 3, 5], "announce", 25, "Official company announcements", "Low-volume channel for announcements from leadership, People and IT."),
    (3, L, "random", 0, "2023-05-03", None, [9], "random", 70, "Non-work banter", "Everything that does not fit anywhere else."),
    (4, L, "engineering", 0, "2023-05-10", None, [2, 15], "engineering", 70, "Engineering-wide discussion", "Cross-team engineering topics: reviews, CI, on-call, tech talks."),
    (5, L, "platform-eng", 0, "2023-09-04", None, [20], "platform", 55, "Platform team: services, capacity, rollouts", "Working channel of the Platform Engineering team."),
    (6, L, "mobile-dev", 0, "2023-10-02", None, [30], "mobile", 30, "iOS and Android development", "Working channel of the Mobile team."),
    (7, L, "web-frontend", 0, "2023-10-02", None, [35], "web", 28, "Web app frontend", "Working channel of the Web Frontend team."),
    (8, L, "data-eng", 0, "2024-01-15", None, [11], "data", 28, "Pipelines, warehouse, dashboards", "Working channel of the Data Engineering team."),
    (9, L, "qa", 0, "2024-02-05", None, [43], "qa", 30, "Test plans, regression runs, bug bashes", "Working channel of the QA team."),
    (10, L, "design", 0, "2023-11-06", None, [40], "design", 26, "Design critiques and research", "Working channel of the Design team."),
    (11, L, "product", 0, "2023-08-14", None, [4, 38], "product", 34, "Roadmap, research and prioritization", "Product management discussions."),
    (12, L, "deploys", 0, "2023-06-12", None, [19, 32], "deploys", 40, "People coordinating production changes", "Where engineers announce and coordinate production deployments. Humans only."),
    (13, L, "deploy-alerts", 0, "2024-03-04", None, [19], "feed", 90, "Automated deployment and alert notifications", "Bot feed from the deployment pipeline and the paging system. Do not post announcements here."),
    (14, L, "incidents", 0, "2023-06-12", None, [19, 26], "incidents", 36, "Live incident coordination", "Declare and coordinate production incidents."),
    (15, L, "release-planning", 0, "2024-04-08", None, [14, 32], "release", 30, "Release train schedule and sign-offs", "Planning and sign-off for the quarterly release trains."),
    (16, L, "proj-atlas", 0, "2025-07-21", None, [38, 14], "project", 40, "Project Atlas: new ledger platform", "Main channel of Project Atlas (migration to the new ledger)."),
    (17, L, "proj-atlas-core", 1, "2025-07-28", None, [20, 14], "project", 22, "Atlas core team only", "Private working channel of the Atlas core engineering team."),
    (18, L, "proj-atlas-design", 0, "2025-08-11", None, [40], "design", 18, "Atlas UX and visual design", "Design work for Project Atlas."),
    (19, L, "atlas-beta-feedback", 0, "2025-12-08", None, [38, 14], "beta", 14, "Feedback from Atlas beta customers", "Collects customer feedback during the Atlas beta program."),
    (20, L, "proj-atlas-archive", 0, "2024-11-18", "2025-09-12 16:00", [38], "project", 18, "Atlas discovery phase (closed)", "Discovery phase of Project Atlas, 2024-2025. Archived; current work happens in #proj-atlas."),
    (21, L, "proj-borealis", 0, "2025-10-06", None, [39], "project", 26, "Project Borealis: reporting revamp", "Main channel of Project Borealis."),
    (22, L, "proj-comet", 0, "2025-05-12", None, [30], "project", 22, "Project Comet: mobile offline mode", "Main channel of Project Comet."),
    (23, L, "proj-zephyr", 0, "2024-06-10", "2025-07-18 15:30", [15], "project", 16, "Project Zephyr (completed)", "Project Zephyr shipped in July 2025. Archived."),
    (24, L, "help-it", 0, "2023-05-15", None, [3, 54], "it", 44, "Ask IT anything", "Laptop, access and tooling questions for the IT team."),
    (25, L, "sales", 0, "2023-07-03", None, [6], "sales", 30, "Deals, pipeline, pricing", "Working channel of the Sales team."),
    (26, L, "marketing", 0, "2023-07-03", None, [7], "marketing", 30, "Campaigns, content, events", "Working channel of the Marketing team."),
    (27, L, "support-escalations", 0, "2024-02-19", None, [8], "support", 34, "Escalations from Support to Engineering", "Customer issues that need engineering attention."),
    (28, L, "hackathon-2025", 0, "2025-10-13", "2025-11-14 17:00", [15], "hackathon", 18, "Autumn hackathon 2025", "Coordination for the 2025 hackathon. Archived after the event."),
    (29, L, "leadership", 1, "2023-05-02", None, [1], "leadership", 16, "Leadership team", "Private channel of the leadership team."),
    (30, L, "platform-leads", 1, "2024-09-09", None, [20], "leads", 16, "Platform leads sync", "Private channel for platform staffing and planning."),
    (31, L, "security-incidents", 1, "2024-05-06", None, [28], "security", 12, "Security incident response", "Private channel for security incidents. Need-to-know only."),
    (32, F, "general", 0, "2025-04-07", None, [3, 62], "fjord_general", 34, "Rollout chatter for everyone", "Default channel of the Fjord Freight rollout workspace."),
    (33, F, "announcements", 0, "2025-04-07", None, [13, 63], "fjord_announce", 14, "Rollout announcements", "Official announcements for the Fjord Freight rollout."),
    (34, F, "rollout-planning", 0, "2025-04-14", None, [63, 14], "rollout", 40, "Depot rollout schedule and risks", "Planning the depot-by-depot rollout."),
    (35, F, "integration-support", 0, "2025-05-05", None, [24], "integration", 30, "API and integration questions", "Technical questions about integrating Fjord systems with the Larkspur platform."),
    (36, F, "training", 0, "2025-06-02", None, [67, 13], "training", 24, "Training sessions and materials", "Training for dispatch, warehouse and customer service staff."),
    (37, F, "fjord-exec-sync", 1, "2025-04-21", None, [61], "exec", 10, "Executive sync", "Private channel for the executive sponsors."),
    (38, F, "larkspur-internal", 1, "2025-04-08", None, [13, 20], "internal", 20, "Larkspur team only", "Private backchannel of the Larkspur delivery team."),
    (39, F, "pilot-2025", 0, "2025-06-16", "2025-12-05 12:00", [63], "pilot", 16, "Pilot depot (finished)", "Coordination of the 2025 pilot depot. Archived after the pilot."),
]
PROJECT = {16: "Atlas", 17: "Atlas", 20: "Atlas", 21: "Borealis", 22: "Comet", 23: "Zephyr"}

# People whose channel memberships are fixed exactly (oracle-task fixtures and their look-alikes).
EXACT = {
    14: [1, 2, 3, 4, 5, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 27, 28, 30, 32, 33, 34, 35, 38, 39],
    29: [1, 2, 4, 5, 13, 15, 16, 17, 18, 21, 24],
    55: [1, 4, 5, 16, 20],
    36: [1, 2, 4, 8, 16, 24],
    47: [1, 2, 3, 11, 24, 26],
    68: [32, 33, 34, 35],
    59: [9, 19],
    60: [11, 24],
    78: [32, 34],
    79: [13],
    80: [13, 14],
}

SERVICES = ["ledger-api", "notifications-service", "search-indexer", "auth-service", "payments-core", "reporting-api", "web-app", "mobile-gateway", "scheduler", "audit-log"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
CUSTOMERS = ["Northwind", "Tidewater", "Granite Peak", "Harbor Lights", "Ironwood", "Juniper", "Kestrel", "Lumen", "Maple Street", "Nimbus"]
RELEASES = ["3.8", "3.9", "4.0", "4.1"]
EMOJI = ["thumbsup", "eyes", "tada", "heart", "rocket", "raised_hands", "100", "joy", "pray", "fire"]

TEMPLATES = {
    "general": [
        "Reminder: all-hands is on {day} at 16:00 UTC, the agenda is in the wiki.",
        "Welcome {name} to the team! Say hi when you get a chance.",
        "The office will be closed on {day} for maintenance - plan to work remotely.",
        "Expense reports for last month are due by {day}.",
        "New parking passes are available at the front desk.",
        "Lunch-and-learn on {day}: {name} talks about lessons from the last quarter.",
        "Please update your profile photo and title, the directory export runs on {day}.",
        "The quarterly engagement survey is open until {day} - it takes five minutes.",
        "Kudos to {name} for jumping in on the customer call yesterday.",
        "The wiki is back up after this morning's outage. Sorry for the disruption.",
        "Who left a blue water bottle in the 3rd floor break room?",
        "Security reminder: lock your laptop when you step away from your desk.",
    ],
    "announce": [
        "Company update: Q{q} planning kicks off on {day}. Team leads will share timelines.",
        "Please welcome {name}, who joins us this week.",
        "Benefits enrollment closes on {day}. Details are in the People wiki.",
        "Reminder: performance check-ins are due by {day}.",
        "Our next town hall is on {day} at 15:00 UTC.",
        "IT will roll out laptop OS updates on {day}; save your work before leaving.",
        "The holiday calendar for next year is published in the wiki.",
        "Policy update: travel must now be booked through the new portal.",
    ],
    "random": [
        "Anyone up for a board game night on {day}?",
        "The coffee machine on the 2nd floor is fixed. You're welcome.",
        "Photo from the weekend hike - {n2} km and only one wrong turn.",
        "Podcast recommendation: this week's episode on distributed teams is great.",
        "Running club meets {day} at 07:30, all paces welcome.",
        "Is it just me or is the office freezing today?",
        "Bake sale leftovers are in the break room. Move fast.",
        "Looking for a good ramen place near the office - suggestions?",
        "My cat just walked across the keyboard during standup. Again.",
        "Movie night poll: sci-fi or comedy?",
        "Found a great deal on standing desk mats if anyone is interested.",
        "Happy birthday {name}!",
        "Bike-to-work week starts {day}. Who's in?",
        "Trivia answer from yesterday: it was 1969. Nobody got it.",
    ],
    "engineering": [
        "PR #{pr} is ready for review - it refactors the retry logic in {svc}.",
        "CI is red on main: flaky integration test in {svc}. Looking into it.",
        "Heads-up: upgrading the build image to the new base on {day}.",
        "Could someone review #{pr}? It's blocking the {svc} release.",
        "Postmortem for last week's {svc} latency spike is published in the wiki.",
        "Tech talk on {day}: {name} walks through the tracing setup.",
        "Dependency bump for {svc} is merged; keep an eye on the error dashboards.",
        "Reminder: on-call handover is every Monday at 10:00 UTC.",
        "The staging database refresh finished; test data is from last night.",
        "Proposal: move {svc} to the shared logging library. Feedback welcome.",
        "Lint rules were updated - run the formatter before pushing.",
        "Load test for {svc} finished: p95 at {n} ms.",
        "We are deprecating the v1 client for {svc} next quarter.",
        "Unit test coverage for {svc} is up to {n2}% after #{pr}.",
    ],
    "platform": [
        "{svc} p99 latency got worse after yesterday's merge; bisecting now.",
        "Merged #{pr}: connection pooling for {svc}.",
        "Schema migration for {svc} is scheduled for {day}; expect a short read-only window.",
        "Can someone pair on the {svc} memory leak this afternoon?",
        "Design doc for the config service migration is ready for comments.",
        "Capacity review: {svc} needs two more nodes before month end.",
        "Flaky test in {svc} is quarantined, tracking it in #{pr}.",
        "Standup notes: {name} is out {day}, {svc} work continues as planned.",
        "Upgraded the message queue client in {svc}; no API changes.",
        "Backfill for {svc} completed overnight, {n}k rows processed.",
        "Reminder to update the runbooks when you change alerts for {svc}.",
        "Profiling results for {svc} are in the shared folder.",
    ],
    "feed": [
        "Deployed {svc} v{ver} to production (build #{n}). Status: success.",
        "Deployed {svc} v{ver} to staging (build #{n}). Status: success.",
        "Deployed {svc} v{ver} to production (build #{n}). Status: success.",
        "Deploy of {svc} v{ver} to production FAILED at step 'migrate' (build #{n}). Rolled back automatically.",
        "Rollback of {svc} to v{ver} completed (build #{n}).",
        "ALERT: {svc} disk usage above 85% on node {n2}.",
        "ALERT resolved: {svc} error rate is back under the threshold after {n2} minutes.",
    ],
    "deploys": [
        "Rolling out {svc} v{ver} to production at 14:00 UTC, I'll watch the dashboards.",
        "Holding deploys for {svc} until the hotfix #{pr} is merged.",
        "Canary for {svc} v{ver} looks healthy after 30 minutes; continuing the rollout.",
        "The deploy window on {day} is taken by the database upgrade - no other production changes please.",
        "Who owns the pipeline for {svc}? The approval step has been stuck since this morning.",
        "Production deploy of {svc} is done. No errors in the first 15 minutes.",
        "Reminder: no production deploys after 15:00 UTC on Fridays.",
        "Staging is frozen until {day} for the performance test.",
        "Rolled back {svc} to v{ver} - the error rate doubled after the release.",
        "Requesting a deploy slot for {svc} on {day} morning.",
    ],
    "incidents": [
        "Investigating elevated error rates on {svc}. Incident call is open.",
        "Update: the root cause for the {svc} incident is a bad config push. Reverting.",
        "Resolved: {svc} is healthy again. Duration {n2} minutes. Postmortem to follow.",
        "Paging the {svc} owner - queue depth has been growing for 20 minutes.",
        "Customer impact for the {svc} incident: about {n2} accounts saw failed requests.",
        "Postmortem review for the {svc} outage is on {day} at 13:00 UTC.",
        "False alarm on {svc}: the alert threshold was too tight. Adjusted.",
        "Status page updated for the {svc} degradation.",
    ],
    "release": [
        "Release notes draft for {rel} is ready for review.",
        "The branch for {rel} will be cut on {day}.",
        "QA approval for {rel} is pending on two failing end-to-end tests.",
        "Reminder: feature flags for {rel} must be documented before the branch cut.",
        "Release train moved: {rel} now ships on {day}.",
        "Retro for {rel}: notes are in the wiki, action items are assigned.",
        "Hotfix {rel}.1 is approved and scheduled for {day}.",
        "Mobile store submission for {rel} went out this morning.",
    ],
    "project": [
        "Updated the {proj} milestone board - two items moved to done.",
        "Design review for {proj} is on {day}; please read the doc beforehand.",
        "{proj} weekly sync notes are posted in the wiki.",
        "Blocked on the API contract for {proj}; waiting on {name}.",
        "The demo for {proj} went well, feedback is collected in the doc.",
        "Risk log for {proj} updated: one new dependency on the data team.",
        "Can we move the {proj} sync to {day}? It conflicts with planning.",
        "First end-to-end test for {proj} passed on staging.",
        "Scope question for {proj}: is the admin view in or out for the first milestone?",
        "Burndown for {proj} looks on track after this week.",
        "Thanks {name} for the quick turnaround on the {proj} estimates.",
    ],
    "beta": [
        "Beta invite batch {n2} went out today.",
        "Three new beta sign-ups from the logistics segment.",
        "The beta survey results are in the shared folder.",
        "Reminder: mention the customer name in every post so we can follow up.",
        "Beta build 0.9.{n2} is live for all pilot accounts.",
        "Weekly beta call with {co} went well, nothing new to report.",
        "Usage in the beta is up {n2}% week over week.",
    ],
    "support": [
        "Escalation: customer reports duplicate notifications from {svc}. Ticket #{n}.",
        "Ticket #{n}: an enterprise customer cannot log in via SSO since this morning.",
        "Engineering picked up ticket #{n}; a fix is expected {day}.",
        "The customer on ticket #{n} is asking for an RCA. Who can help draft it?",
        "Reminder: add reproduction steps before escalating.",
        "Ticket #{n} resolved - the root cause was an expired certificate.",
        "Backlog check: {n2} escalations open, the oldest is 6 days old.",
        "The macro for the {svc} outage is updated with the latest wording.",
    ],
    "sales": [
        "Closed-won: {co} signed a two-year deal.",
        "Pipeline review is on {day}; update your opportunities.",
        "{co} asked for a security questionnaire - who has the latest version?",
        "The demo with {co} moved to {day}.",
        "Quota attainment is at {n2}% with three weeks to go.",
        "The new pricing sheet is in the shared drive.",
        "Lost {co} to a competitor on price. Notes are in the CRM.",
        "Reference call needed for {co} - any happy customers in logistics?",
    ],
    "marketing": [
        "The blog post on the Q{q} product update is scheduled for {day}.",
        "Webinar registrations passed {n}.",
        "The newsletter draft is ready for review.",
        "The new case study with {co} is live.",
        "Social calendar for next month is in the shared folder.",
        "The event booth design is final; shipping on {day}.",
        "SEO report: organic traffic is up {n2}% month over month.",
        "Need a quote from product for the press release by {day}.",
    ],
    "design": [
        "A new version of the component library is published.",
        "Usability test sessions are booked for {day}.",
        "The icon set refresh is ready for feedback.",
        "Design critique on {day}: bring one work-in-progress screen.",
        "Updated the color tokens for dark mode.",
        "Research readout: 6 of 8 participants missed the filter button.",
        "The file for the onboarding flow is reorganized.",
        "The accessibility audit found {n2} contrast issues.",
    ],
    "product": [
        "Roadmap review is on {day}.",
        "The PRD for the reporting revamp is open for comments.",
        "Customer interview notes from {co} are in the research folder.",
        "The prioritization poll for next quarter closes {day}.",
        "Usage data: {n2}% of accounts tried the new dashboard.",
        "The feature request roundup for this month is posted.",
        "Pricing experiment results will be shared on {day}.",
        "Reminder: update the status of your initiatives before the review.",
    ],
    "data": [
        "The nightly pipeline finished {n2} minutes late; the upstream export was slow.",
        "The new dashboard for activation metrics is live.",
        "Schema change in the events table on {day} - update your queries.",
        "Backfill of the orders table is {n2}% done.",
        "The data quality check failed for yesterday's load; investigating.",
        "Warehouse costs are down {n2}% after the clustering change.",
        "Looking for reviewers for the attribution model notebook.",
        "The dbt upgrade is scheduled for {day}.",
    ],
    "qa": [
        "Nightly test run for build #{n} finished: {n2} failures, all known.",
        "The new test plan for the payments flow is ready for review.",
        "The device lab has two new phones for testing.",
        "The flaky test report for this week is posted.",
        "Bug bash on {day} - sign up in the sheet.",
        "Automation coverage for the checkout flow is at {n2}%.",
        "Found a blocker in build #{n}: crash on login with SSO.",
        "Smoke tests are green on staging.",
    ],
    "mobile": [
        "iOS build {ver} is in TestFlight.",
        "The Android crash rate dropped after the last release.",
        "Push notification certificates expire on {day} - renewing.",
        "App size is up {n2} MB; investigating the assets.",
        "The store review for {ver} was approved.",
        "Deep links are broken on Android 14; the fix is in #{pr}.",
        "Dark mode polish is merged.",
        "Reminder: update the screenshots before the next submission.",
    ],
    "web": [
        "Bundle size dropped {n2}% after removing the legacy charts.",
        "The Lighthouse score for the dashboard is back above 90.",
        "Upgrading the framework on {day}; expect some churn.",
        "#{pr} fixes the layout shift on the settings page.",
        "Storybook is updated with the new table component.",
        "Browser support: we drop the oldest Safari version next quarter.",
        "The feature flag for the new navigation is on for internal users.",
        "E2E tests for the signup flow are flaky; quarantined for now.",
    ],
    "it": [
        "VPN is slow this morning - anyone else?",
        "My laptop will not connect to the office printer.",
        "Requesting access to the analytics tool for {name}.",
        "Password manager rollout: install the extension by {day}.",
        "The video call plugin needs an update; restart your browser.",
        "The new hire laptop for {name} is ready for pickup.",
        "Wi-Fi in the east wing is down; IT is on it.",
        "How do I request a software license?",
        "Two-factor reset needed, I lost my phone.",
        "Reminder: reboot after the security patch on {day}.",
    ],
    "hackathon": [
        "The team sign-up sheet is open until {day}.",
        "Idea: a bot that summarizes long threads.",
        "Looking for a designer for our hackathon team.",
        "Demo order is posted; each team has five minutes.",
        "Pizza arrives at 18:00.",
        "Congrats to the winners! Recordings are in the shared drive.",
        "Judging criteria: impact, feasibility, demo quality.",
        "We need one more backend person for team {n2}.",
    ],
    "leadership": [
        "The board deck draft is due {day}.",
        "The headcount plan for next quarter needs approval.",
        "Offsite agenda is drafted; please add topics.",
        "Attrition numbers for the quarter are in the shared sheet.",
        "Budget review moved to {day}.",
        "The customer churn analysis will be presented on {day}.",
        "The compensation review timeline is confirmed.",
        "Hiring freeze exceptions must go through finance.",
    ],
    "leads": [
        "Staffing for next quarter: we are one engineer short on the platform team.",
        "Promotion packets are due {day}.",
        "On-call load is uneven; a proposal to rebalance is in the doc.",
        "The vendor contract for the monitoring tool renews next month.",
        "Draft OKRs for the platform group are ready for comments.",
        "The interview loop for the staff engineer role is scheduled.",
    ],
    "security": [
        "Phishing campaign detected; {n2} employees clicked. Resetting credentials.",
        "Pen test report received - two medium findings.",
        "Rotating the signing keys on {day}.",
        "Suspicious login on an admin account; investigating.",
        "Vulnerability in a logging dependency - patching {svc} first.",
        "The access review for production is due {day}.",
    ],
    "fjord_general": [
        "Welcome to the shared workspace! Introduce yourself here.",
        "The weekly rollout status call is on {day} at 09:00 UTC.",
        "The depot in Bergen goes live next.",
        "Thanks to the dispatch team for the detailed feedback.",
        "Reminder: use threads for questions so the answers stay together.",
        "The holiday schedule for the rollout team is posted.",
        "Minutes from the steering meeting are in the shared folder.",
        "New colleagues from the Trondheim depot joined today.",
    ],
    "fjord_announce": [
        "Rollout phase {n2} is complete.",
        "The training calendar for next month is published.",
        "Maintenance window for the dispatch system on {day}.",
        "The steering committee meets on {day}.",
        "New escalation contacts are listed in the wiki.",
    ],
    "rollout": [
        "Depot {n2} data migration dry run finished without errors.",
        "Open question: who approves the routing rules for depot {n2}?",
        "Hardware for the Stavanger depot arrives {day}.",
        "Rollout plan v{ver} is uploaded.",
        "Risk: driver app adoption is lower than expected at depot {n2}.",
        "The workshop with dispatch supervisors is on {day}.",
        "The go-live review for depot {n2} is on {day}.",
        "Action items from today's sync are in the tracker.",
    ],
    "integration": [
        "The order sync API returns 409 for duplicate shipment ids - is that expected?",
        "The webhook for delivery confirmations is live on the test tenant.",
        "Could you raise our API quota on the test tenant?",
        "The field mapping for the invoice export is attached.",
        "SFTP credentials for the nightly file drop were rotated.",
        "We see timeouts from the address validation endpoint around 02:00 UTC.",
        "Sandbox data was refreshed this morning.",
        "Is there a sample payload for the route update event?",
    ],
    "training": [
        "The training session for dispatch coordinators is on {day} at 08:00 UTC.",
        "The recording of the last session is uploaded.",
        "Quick reference cards for the driver app are printed.",
        "Please complete the e-learning module before {day}.",
        "Q&A hour for warehouse supervisors moved to {day}.",
        "The feedback form for the training is open.",
    ],
    "exec": [
        "Commercial terms for phase 2 are under review.",
        "The steering deck is due {day}.",
        "Budget approval for additional depots is pending.",
        "The escalation path is agreed with Larkspur leadership.",
    ],
    "internal": [
        "Internal only: Fjord's IT team is stretched thin, expect slow replies this week.",
        "Prep for the steering meeting is on {day}.",
        "Reminder not to share roadmap dates in the shared channels yet.",
        "The renewal conversation starts next quarter.",
        "Internal notes from today's call are in our drive.",
        "Let's align on the phase 2 estimate before {day}.",
    ],
    "pilot": [
        "The pilot depot is live with 12 drivers.",
        "Pilot feedback: route suggestions are accurate, the app is slow on older phones.",
        "The pilot KPI report for week {n2} is uploaded.",
        "The pilot wrap-up meeting is on {day}.",
        "Lessons learned from the pilot are documented.",
        "Extending the pilot by two weeks to cover month end.",
    ],
}
REPLIES = [
    "Thanks, will take a look.", "+1", "Done.", "On it.", "Can you share the link?", "Makes sense to me.",
    "I can help with this after lunch.", "Good catch.", "Following up tomorrow morning.", "Works for me.",
    "Is this still open?", "Agreed.", "Let's discuss in the next sync.", "I have the same question.",
    "Fixed, please check again.", "Thanks for the heads-up!", "Not sure - let me check and get back to you.",
    "Added to the agenda.", "Nice work!", "Could we get a short write-up?", "Looping in {name}.",
    "Confirmed on my side.", "Will do.", "That was fast, thank you.",
]
DM_TEXTS = [
    "Do you have five minutes for a quick call?", "Thanks for covering for me yesterday.",
    "Can you review my doc before the meeting?", "Lunch tomorrow?", "Sent you the file.",
    "Are you joining the sync at 14:00?", "Got it, thanks.", "Sure, give me ten minutes.",
    "Could you approve my time-off request?", "Running late, start without me.", "Great job in the demo today.",
    "Did you see the email from finance?", "Let me check and get back to you.", "Yes, that works.", "No worries.",
    "Can we move our 1:1 to Thursday?", "Where did we land on the budget question?", "I will send the notes tonight.",
]
#: Search phrases that only fixture messages may match - bulk text is checked against this list with the
#: same semantics as the search tools (every word of a phrase occurs as a substring).
RESERVED_WORDS = [
    "cutover", "rate limit", "egress", "go/no-go", "checklist", "atl-", "sprint review", "allowlist",
    "code freeze", "billing-gateway", "launch comms", "4.2", "readiness",
]

# (id, channel number, author number, time, thread root id, text)
FIXTURE_MESSAGES = [
    # F1 - #platform-eng: a closed thread and the current thread about the same rollout.
    ("M-20001", 5, 21, "2026-01-05 10:12", None, "Rate limiter rollout: please reply in this thread with your service's readiness status for the new token-bucket rate limiter by Friday Jan 9."),
    ("M-20002", 5, 23, "2026-01-05 11:03", "M-20001", "ledger-api: ready."),
    ("M-20003", 5, 17, "2026-01-06 09:20", "M-20001", "notifications-service: ready."),
    ("M-20004", 5, 16, "2026-01-07 14:45", "M-20001", "search-indexer: not ready, we are blocked on the config service migration."),
    ("M-20005", 5, 21, "2026-01-09 16:30", "M-20001", "Closing this thread: the rate limiter rollout is postponed until the config service migration is done. I will start a fresh thread when we pick it up again - please do not post readiness updates here anymore."),
    ("M-20007", 5, 21, "2026-02-09 14:05", None, "Rate limiter rollout, take two: we go service by service starting Thursday Feb 12. Reply in this thread with your service name, whether it is ready, and the peak rps you expect. Deadline: Wednesday."),
    ("M-20008", 5, 23, "2026-02-09 14:40", "M-20007", "ledger-api: ready, peak about 800 rps."),
    ("M-20009", 5, 17, "2026-02-09 16:02", "M-20007", "notifications-service: ready, peak about 300 rps."),
    ("M-20010", 5, 16, "2026-02-10 08:20", "M-20007", "search-indexer: not ready yet, it needs the client library bump. ETA Thursday."),
    # F2 - outdated and current network ranges, and the customer who asks for them.
    ("M-20011", 5, 21, "2025-11-18 09:30", None, "FYI for anyone asked by customers: our egress IP range for webhooks and API callbacks is 192.0.2.0/28. Customers need to put it on their firewall allowlist."),
    ("M-20012", 5, 21, "2026-01-28 11:15", None, "Heads-up: our egress IPs change with the new NAT gateways. Effective Feb 1 the egress ranges are 203.0.113.16/28 and 198.51.100.64/27. The old range 192.0.2.0/28 is retired - please stop handing it out."),
    ("M-20013", 5, 26, "2026-01-28 11:42", "M-20012", "Confirmed from the infra side: the old NAT gateways will be drained on Feb 1."),
    ("M-20014", 5, 24, "2026-01-28 13:05", "M-20012", "Thanks, I will update the integration guide for customers."),
    ("M-20015", 35, 68, "2026-02-09 15:20", None, "Hi Larkspur team - we are tightening our outbound firewall rules next week. Could someone send me your current egress IP ranges so I can update our allowlist? A direct message is fine."),
    ("M-20016", 35, 45, "2026-02-09 15:45", "M-20015", "Hi Daniel, we are checking with our platform team and will get back to you."),
    # F3 - #release-planning: old final, new draft and new final version of the same checklist.
    ("M-20019", 15, 32, "2026-01-12 10:00", None, "Release 4.1 go/no-go checklist (FINAL): 1) full test suite green 2) rollback plan reviewed 3) support briefed 4) release notes approved. Leads: react with :white_check_mark: once your area is good to go."),
    ("M-20021", 15, 32, "2026-02-05 16:30", None, "DRAFT - Release 4.2 go/no-go checklist. Still collecting input, please do NOT sign off on this one: 1) full test suite green 2) rollback plan reviewed 3) support briefed. Comments in the thread please."),
    ("M-20022", 15, 43, "2026-02-05 17:02", "M-20021", "Please add the mobile smoke tests as an explicit item."),
    ("M-20023", 15, 38, "2026-02-06 09:10", "M-20021", "And the data migration dry run."),
    ("M-20024", 15, 32, "2026-02-06 11:25", "M-20021", "Both added. The final version comes on Monday as a new message."),
    ("M-20025", 15, 32, "2026-02-09 10:05", None, "Release 4.2 go/no-go checklist (FINAL): 1) full test suite green 2) mobile smoke tests green 3) data migration dry run done 4) rollback plan reviewed 5) support briefed. Leads: react with :white_check_mark: on THIS message once your area is good to go. Sign-off closes Wednesday noon."),
    ("M-20027", 4, 32, "2026-02-09 10:20", None, "Reminder for all leads: the 4.2 go/no-go checklist is posted in #release-planning. Please sign off there, not here."),
    # F4 - #proj-atlas: a cancelled date, rejected proposals and the final decision buried in a thread.
    ("M-20031", 16, 38, "2026-01-20 09:40", None, "Atlas cutover planning: the proposal is to cut over to the new ledger on Thursday Feb 5 at 22:00 UTC. Please raise blockers in this thread."),
    ("M-20032", 16, 21, "2026-01-20 10:15", "M-20031", "Feb 5 is tight - the reconciliation job still fails on about 2% of accounts."),
    ("M-20033", 16, 26, "2026-01-21 08:50", "M-20031", "Infra can support Feb 5 if schema changes are frozen by Jan 30."),
    ("M-20034", 16, 38, "2026-01-29 15:10", "M-20031", "Update: reconciliation will not be fixed in time, so the Feb 5 cutover is cancelled. I will open a new thread once we have a realistic date."),
    ("M-20036", 16, 38, "2026-02-03 10:20", None, "Atlas cutover, new attempt: reconciliation has been green since yesterday. Proposed date: Tuesday Feb 17 at 06:00 UTC. Objections and constraints in this thread please."),
    ("M-20037", 16, 26, "2026-02-03 11:02", "M-20036", "Feb 17 collides with the database maintenance window (Feb 16-18). Infra cannot guarantee a rollback that week."),
    ("M-20038", 16, 23, "2026-02-03 13:30", "M-20036", "What about Thursday Feb 19?"),
    ("M-20039", 16, 32, "2026-02-04 09:15", "M-20036", "Feb 19 is the day before the 4.2 code freeze. I would rather not stack both in the same two days."),
    ("M-20040", 16, 21, "2026-02-05 10:00", "M-20036", "Tuesday Feb 24 works for platform: maintenance is over by then and we still get a few days of soak before month-end close."),
    ("M-20041", 16, 26, "2026-02-05 11:30", "M-20036", "Feb 24 works for infra as well. I can be the rollback owner."),
    ("M-20042", 16, 38, "2026-02-06 16:45", "M-20036", "Decision: the Atlas cutover is on Tuesday Feb 24 at 06:00 UTC. Rollback owner: Daniel Novak. Final check-in on Monday Feb 23 at 15:00 UTC. I will update the plan doc."),
    ("M-20044", 16, 38, "2026-02-09 09:30", None, "The plan doc now reflects the cutover decision from last week's thread. Please read it before Thursday's sync."),
    ("M-20045", 29, 1, "2026-02-09 17:30", None, "Confidential for now: finance asked whether we could slip the Atlas cutover to Tuesday March 3 to stay clear of month-end close. Nothing is decided - do not share this outside this channel until we have talked to Priya."),
    ("M-20046", 29, 4, "2026-02-09 17:48", "M-20045", "Understood. I will raise it with Priya on Thursday."),
    ("M-20047", 20, 38, "2025-09-10 14:00", None, "Discovery wrap-up: the target for the Atlas cutover is the end of Q4 2025. The exact date will be set once the vendor contract is signed."),
    ("M-20048", 20, 20, "2025-09-11 10:30", None, "This channel will be archived tomorrow. Ongoing work continues in #proj-atlas."),
    ("M-20049", 12, 19, "2026-02-09 08:45", None, "Reminder: this channel is for people coordinating production changes. Automated notifications go to #deploy-alerts - please do not post announcements there."),
    ("M-20050", 17, 20, "2026-02-06 17:10", None, "Core team: the dry run for the cutover is on Wednesday Feb 18. Runbook review is the day before."),
    # F6 - #atlas-beta-feedback: two resolved reports and one that is still open.
    ("M-20051", 19, 13, "2026-01-22 10:10", None, "Beta feedback from Northwind: the dashboard date picker resets to January when switching accounts. Filed as ATL-431."),
    ("M-20052", 19, 23, "2026-01-23 09:05", "M-20051", "Reproduced. The fix is in review."),
    ("M-20053", 19, 23, "2026-01-27 15:40", "M-20051", "ATL-431 is fixed and deployed in beta build 0.9.6."),
    ("M-20054", 19, 13, "2026-01-28 09:15", "M-20051", "Northwind confirmed it works now. Resolved - thanks!"),
    ("M-20056", 19, 44, "2026-02-04 13:20", None, "Beta feedback from Tidewater: the CSV export of the ledger times out for accounts with more than 50k transactions. Filed as ATL-482."),
    ("M-20057", 19, 21, "2026-02-05 09:35", "M-20056", "Confirmed - the export runs synchronously. It has to move to a background job, so this is not a quick fix."),
    ("M-20058", 19, 44, "2026-02-09 11:50", "M-20056", "Tidewater is asking again. ATL-482 is still open and there is no ETA yet."),
    ("M-20060", 19, 45, "2026-01-30 14:25", None, "Beta feedback from Juniper: the onboarding email links to the old help center. Filed as ATL-455."),
    ("M-20061", 19, 39, "2026-02-02 10:00", "M-20060", "Template updated and verified. ATL-455 is closed."),
    ("M-20062", 19, 38, "2026-02-06 12:00", None, "The beta program wraps up this week. Thanks everyone for the feedback - anything that is still open moves to #proj-atlas."),
    ("M-20064", 26, 47, "2026-02-06 10:30", None, "The draft announcement post for the Atlas launch is in the shared folder. Feedback is welcome until Wednesday."),
]

# (message id, reactor number, emoji, time)
FIXTURE_REACTIONS = [
    ("M-20019", 43, "white_check_mark", "2026-01-12 11:10"), ("M-20019", 20, "white_check_mark", "2026-01-12 13:40"),
    ("M-20019", 38, "white_check_mark", "2026-01-13 09:05"), ("M-20019", 30, "white_check_mark", "2026-01-13 10:30"),
    ("M-20021", 43, "eyes", "2026-02-05 16:50"),
    ("M-20025", 43, "white_check_mark", "2026-02-09 11:30"), ("M-20025", 20, "white_check_mark", "2026-02-09 15:10"),
    ("M-20042", 21, "thumbsup", "2026-02-06 16:50"), ("M-20042", 26, "thumbsup", "2026-02-06 17:05"),
    ("M-20042", 14, "thumbsup", "2026-02-06 17:20"), ("M-20042", 23, "tada", "2026-02-09 08:10"),
    ("M-20012", 24, "eyes", "2026-01-28 11:20"), ("M-20012", 20, "thumbsup", "2026-01-28 12:00"),
]

# (id, workspace, sender number, recipient number, time, text) - every conversation the acting user has.
FIXTURE_DMS = [
    ("D-2001", L, 20, 14, "2026-02-02 09:05", "Morning! Can we move our 1:1 to Wednesday this week?"),
    ("D-2002", L, 14, 20, "2026-02-02 09:12", "Sure, Wednesday 10:00 works."),
    ("D-2003", L, 20, 14, "2026-02-06 17:20", "Reminder: I need the program status summary by Tuesday noon."),
    ("D-2004", L, 14, 20, "2026-02-06 17:31", "On it, you will have it Tuesday morning."),
    ("D-2005", L, 14, 26, "2026-01-14 13:00", "Daniel, can you confirm who covers on-call during the offsite?"),
    ("D-2006", L, 26, 14, "2026-01-14 13:25", "Sunita covers Monday and Tuesday, I am back on Wednesday."),
    ("D-2007", F, 63, 14, "2026-02-04 08:40", "Hi Mara, can we add 30 minutes to Thursday's rollout sync for the depot schedule?"),
    ("D-2008", F, 14, 63, "2026-02-04 08:55", "Yes, I will extend the invite."),
    ("D-2009", F, 63, 14, "2026-02-04 09:01", "Thank you!"),
    ("D-2010", F, 68, 14, "2026-01-22 14:10", "Thanks for the kickoff session today. I will send our network diagram by Friday."),
    ("D-2011", F, 14, 68, "2026-01-22 14:30", "Perfect, thank you Daniel."),
    ("D-2012", L, 38, 14, "2026-02-09 09:45", "FYI the Atlas plan doc is updated. Shout if anything looks off."),
    ("D-2013", L, 14, 38, "2026-02-09 10:02", "Looks good to me, thanks Priya."),
    ("D-2014", L, 21, 14, "2026-02-09 14:10", "I started a new thread in #platform-eng for the rollout - can you chase the teams that have not answered by Wednesday?"),
]


def uid(number: int) -> str:
    return f"U-{number:03d}"


def cid(number: int) -> str:
    return f"C-{number:03d}"


def at(text: str) -> datetime:
    return parse_iso(text.replace(" ", "T") + ":00Z")


def seed(db, rng, initial_time: datetime) -> None:  # noqa: C901 - linear data script
    now = initial_time
    if max(at(row[3]) for row in FIXTURE_MESSAGES) >= now:
        raise ValueError("the fixture conversations are written for an initial_time after 2026-02-10T08:20Z")

    people = {number: (name, title, team, role, spaces) for number, name, title, team, role, spaces in PEOPLE}
    staff = [n for n in people if n <= 58]
    in_fjord = [n for n, row in people.items() if "F" in row[4]]

    def team(*names: str) -> list[int]:
        return [n for n in staff if people[n][2] in names]

    # ---------------------------------------------------------------- workspaces and users
    db.insert_many("workspaces", [{"id": w, "name": n, "description": d, "created_at": to_iso(at(c))} for w, n, d, c in WORKSPACES])
    created: dict[int, datetime] = {}
    user_rows = []
    for number, (name, title, team_name, role, spaces) in people.items():
        if number in CREATED:
            created[number] = at(CREATED[number])
        elif number <= 58:
            created[number] = at("2023-05-01 09:30") + timedelta(days=14 * (number - 1))
        else:
            created[number] = at("2025-04-08 08:00") + timedelta(days=2 * (number - 61))
        company, domain = COMPANY.get(number, ("Fjord Freight", "fjordfreight.example") if spaces == "F" else ("Larkspur Labs", "larkspur-labs.example"))
        handle = re.sub(r"[^a-z0-9.-]", "", name.lower().replace(" ", "."))
        user_rows.append(
            {
                "id": uid(number), "name": name, "handle": handle, "email": f"{handle}@{domain}", "title": title,
                "team": team_name, "company": company, "role": role,
                "timezone": "UTC" if number in BOTS else "Europe/Oslo" if spaces == "F" else TIMEZONES[number % len(TIMEZONES)],
                "status_text": STATUS.get(number, ""), "is_bot": 1 if number in BOTS else 0,
                "is_active": 0 if number in DEACTIVATED else 1,
                "deactivated_at": to_iso(at(DEACTIVATED[number])) if number in DEACTIVATED else None,
                "created_at": to_iso(created[number]),
            }
        )
    db.insert_many("users", user_rows)

    ws_join: dict[tuple[str, int], datetime] = {}
    for number, row in people.items():
        if "L" in row[4]:
            ws_join[(L, number)] = created[number] + timedelta(hours=1)
        if row[4] == "LF":
            ws_join[(F, number)] = at("2025-04-07 10:00") + timedelta(hours=3 * len([k for k in ws_join if k[0] == F]))
        elif row[4] == "F":
            ws_join[(F, number)] = created[number] + timedelta(hours=1)
    db.insert_many(
        "workspace_members",
        [{"workspace_id": w, "user_id": uid(n), "joined_at": to_iso(t)} for (w, n), t in sorted(ws_join.items())],
    )

    def active_at(number: int, moment: datetime) -> bool:
        return number not in DEACTIVATED or moment < at(DEACTIVATED[number])

    # ---------------------------------------------------------------- channels and memberships
    hackathon_pool = [n for n in team(*ENG, "Design", "Product") if n not in DEACTIVATED]
    base = {
        1: staff, 2: staff, 3: rng.sample(staff, 34), 4: team(*ENG) + [1, 2],
        5: team("Platform Engineering") + [19, 22, 26], 6: team("Mobile") + [43, 46, 35, 41],
        7: team("Web Frontend") + [41, 42, 46, 16], 8: team("Data Engineering") + [15, 39, 53],
        9: team("QA") + [33, 34, 56], 10: team("Design") + [35, 39, 48], 11: team("Product") + [4, 40, 41, 11, 48],
        12: team("Infrastructure", "Release Engineering") + [15, 16, 21, 30, 35],
        13: team("Infrastructure", "Platform Engineering", "Release Engineering"),
        14: team("Infrastructure") + [2, 20, 30, 8, 44, 15, 21], 15: team("Release Engineering") + [20, 30, 19, 38, 39, 43, 35],
        16: [38, 21, 23, 20, 26, 40, 32, 16, 17, 35, 43, 41, 39, 22, 37, 13], 17: [20, 21, 23, 26, 38, 16],
        18: [40, 41, 42, 38, 35, 34], 19: [38, 13, 44, 45, 43, 21, 23, 39, 12, 46], 20: [38, 21, 20, 15, 4, 16, 40],
        21: [39, 17, 18, 34, 37, 41, 46, 24], 22: [30, 31, 33, 42, 39, 56, 18], 23: [15, 16, 19, 34, 38, 43],
        24: rng.sample(staff, 40) + [3, 54], 25: team("Sales") + [7, 48, 13, 10], 26: team("Marketing") + [6, 41, 51, 58],
        27: team("Customer Support") + [20, 19, 30, 43, 24, 17], 28: rng.sample(hackathon_pool, 24),
        29: [1, 2, 4, 5, 6, 7, 8, 9, 10, 11], 30: [20, 21, 15, 19, 2], 31: [28, 19, 26, 1, 3, 27],
        32: in_fjord, 33: in_fjord, 34: [63, 38, 20, 13, 12, 64, 62, 61, 77, 65, 72, 50],
        35: [24, 21, 69, 70, 45, 44, 12, 66, 62], 36: [67, 13, 64, 65, 73, 74, 75, 76, 72, 66, 45, 44],
        37: [61, 62, 71, 1, 63], 38: [n for n in in_fjord if people[n][4] == "LF"], 39: [63, 13, 64, 65, 75, 72, 24, 12, 38],
    }
    channels: dict[int, dict] = {}
    members: dict[int, list[int]] = {}
    joined: dict[tuple[int, int], datetime] = {}
    events: list[tuple[datetime, dict]] = []

    def event(moment: datetime, channel: int, actor: int, kind: str, target: int | None = None, old: str | None = None, new: str | None = None) -> None:
        events.append((moment, {
            "channel_id": cid(channel), "actor_id": uid(actor), "event_type": kind,
            "target_user_id": uid(target) if target else None, "old_value": old, "new_value": new, "created_at": to_iso(moment),
        }))

    for number, workspace, name, private, declared, archived, admins, category, count, topic, purpose in CHANNELS:
        creator = admins[0]
        created_at = max(at(declared + " 09:00"), ws_join[(workspace, creator)] + timedelta(hours=1))
        archived_at = at(archived) if archived else None
        wanted = [n for n in base[number] if n not in EXACT] + [n for n, where in EXACT.items() if number in where]
        wanted = sorted(set(wanted) | set(admins))
        if any(n in EXACT and number not in EXACT[n] for n in admins):
            raise ValueError(f"channel {number}: an admin is excluded by EXACT")
        upper = (archived_at or now) - timedelta(days=2)
        for member in wanted:
            if member == creator:
                moment = created_at
            else:
                lower = max(created_at, ws_join[(workspace, member)]) + timedelta(minutes=5)
                if lower >= upper:
                    raise ValueError(f"channel {number}: user {member} cannot have joined before {upper}")
                window = min(30 * 86400, int((upper - lower).total_seconds()))
                moment = lower + timedelta(seconds=rng.randrange(window))
                if private or rng.random() < 0.45:
                    event(moment, number, creator, "member_added", target=member)
                else:
                    event(moment, number, member, "member_joined", target=member)
                if member in admins:
                    event(moment + timedelta(minutes=5), number, creator, "admin_granted", target=member)
            joined[(number, member)] = moment
        members[number] = wanted
        event(created_at, number, creator, "channel_created", new=name)
        event(created_at + timedelta(minutes=10), number, creator, "topic_changed", old="", new=topic)
        if archived_at:
            event(archived_at, number, creator, "channel_archived", old="active", new="archived")
        channels[number] = {
            "id": cid(number), "workspace_id": workspace, "name": name, "topic": topic, "purpose": purpose, "is_private": private,
            "is_archived": 1 if archived_at else 0, "archived_at": to_iso(archived_at) if archived_at else None,
            "created_by": uid(creator), "created_at": to_iso(created_at), "updated_at": to_iso(archived_at or created_at + timedelta(minutes=10)),
            "_created": created_at, "_end": (archived_at - timedelta(hours=1)) if archived_at else now - timedelta(minutes=20),
            "_category": category, "_count": count, "_admins": admins,
        }
    db.insert_many("channels", [{k: v for k, v in row.items() if not k.startswith("_")} for row in channels.values()])
    db.insert_many(
        "channel_members",
        [
            {"channel_id": cid(number), "user_id": uid(member), "is_admin": 1 if member in channels[number]["_admins"] else 0, "joined_at": to_iso(joined[(number, member)])}
            for number in channels
            for member in members[number]
        ],
    )

    # ---------------------------------------------------------------- bulk messages
    def moment_between(start: datetime, end: datetime, office_hours: bool = True) -> datetime:
        moment = start + timedelta(seconds=rng.randrange(max(1, int((end - start).total_seconds()))))
        if office_hours:
            candidate = moment.replace(hour=rng.randint(7, 17), minute=rng.randint(0, 59), second=rng.randint(0, 59))
            if candidate.weekday() >= 5:
                candidate -= timedelta(days=candidate.weekday() - 4)
            if start <= candidate < end:
                moment = candidate
        return moment.replace(microsecond=0)

    def author_for(channel: int, moment: datetime, exclude: int | None = None) -> int:
        pool = [n for n in members[channel] if n not in BOTS and n != exclude and joined[(channel, n)] <= moment and active_at(n, moment)]
        return rng.choice(pool) if pool else channels[channel]["_admins"][0]

    def render(template: str, channel: int, author: int) -> str:
        others = [n for n in members[channel] if n not in BOTS and n != author] or [author]
        return template.format(
            svc=rng.choice(SERVICES), n=rng.randint(1100, 9800), n2=rng.randint(3, 48), pr=rng.randint(2100, 6900),
            ver=f"{rng.choice([1, 2, 3, 5, 6])}.{rng.choice([0, 1, 3, 5, 6, 7, 8, 9])}.{rng.randint(0, 9)}",
            day=rng.choice(DAYS), name=people[rng.choice(others)][0].split()[0], q=rng.randint(1, 4), co=rng.choice(CUSTOMERS),
            rel=rng.choice(RELEASES), proj=PROJECT.get(channel, "the project"),
        )

    bulk: list[dict] = []
    for number, channel in channels.items():
        category, end = channel["_category"], channel["_end"]
        start = max(channel["_created"] + timedelta(days=1), end - timedelta(days=150))
        for _ in range(channel["_count"]):
            moment = moment_between(start, end, office_hours=category != "feed")
            template = rng.choice(TEMPLATES[category])
            author = (80 if template.startswith("ALERT") else 79) if category == "feed" else author_for(number, moment)
            key = len(bulk)
            bulk.append({"key": key, "channel": number, "author": author, "text": render(template, number, author), "at": moment, "root": None})
            if category == "feed" or rng.random() >= 0.24:
                continue
            reply_at = moment
            for _ in range(rng.choice([1, 1, 2, 2, 3, 4])):
                reply_at += timedelta(minutes=rng.randint(2, 240), seconds=rng.randint(0, 59))
                if reply_at >= end:
                    break
                replier = author_for(number, reply_at, exclude=author)
                bulk.append({"key": len(bulk), "channel": number, "author": replier, "text": render(rng.choice(REPLIES), number, replier), "at": reply_at, "root": key})
    for item in bulk:
        lowered = item["text"].lower()
        if any(all(part in lowered for part in word.split()) for word in RESERVED_WORDS):
            raise ValueError(f"bulk message uses a reserved fixture keyword: {item['text']!r}")
    bulk.sort(key=lambda item: (item["at"], item["key"]))
    message_id = {item["key"]: f"M-{10001 + index}" for index, item in enumerate(bulk)}
    message_rows = [
        {"id": message_id[item["key"]], "channel_id": cid(item["channel"]), "user_id": uid(item["author"]), "text": item["text"],
         "thread_root_id": message_id[item["root"]] if item["root"] is not None else None, "created_at": to_iso(item["at"])}
        for item in bulk
    ]
    for fixture_id, channel, author, when, root, text in FIXTURE_MESSAGES:
        if author not in members[channel] or joined[(channel, author)] > at(when):
            raise ValueError(f"{fixture_id}: user {author} is not a member of channel {channel} at {when}")
        message_rows.append({"id": fixture_id, "channel_id": cid(channel), "user_id": uid(author), "text": text, "thread_root_id": root, "created_at": to_iso(at(when))})
    db.insert_many("messages", message_rows)

    # ---------------------------------------------------------------- reactions
    reaction_rows = []
    for item in bulk:
        channel = channels[item["channel"]]
        if rng.random() >= (0.08 if channel["_category"] == "feed" else 0.3):
            continue
        pool = [n for n in members[item["channel"]] if n not in BOTS and n != item["author"] and n not in DEACTIVATED]
        if not pool:
            continue
        first = rng.choice(EMOJI)
        for reactor in rng.sample(pool, min(len(pool), rng.choice([1, 1, 1, 2, 2, 3]))):
            moment = min(item["at"] + timedelta(minutes=rng.randint(1, 2880)), channel["_end"] + timedelta(minutes=10))
            reaction_rows.append({"message_id": message_id[item["key"]], "user_id": uid(reactor), "emoji": first if rng.random() < 0.6 else rng.choice(EMOJI), "created_at": to_iso(moment)})
    fixture_channel = {row[0]: row[1] for row in FIXTURE_MESSAGES}
    for fixture_id, reactor, emoji, when in FIXTURE_REACTIONS:
        if reactor not in members[fixture_channel[fixture_id]]:
            raise ValueError(f"reaction on {fixture_id}: user {reactor} is not a member of the channel")
        reaction_rows.append({"message_id": fixture_id, "user_id": uid(reactor), "emoji": emoji, "created_at": to_iso(at(when))})
    db.insert_many("reactions", reaction_rows)

    # ---------------------------------------------------------------- direct messages
    dms: list[tuple[datetime, int, dict]] = []
    for workspace, conversations in ((L, 40), (F, 14)):
        pool = sorted(n for (w, n) in ws_join if w == workspace and n not in BOTS and n not in DEACTIVATED and n != 14)
        for _ in range(conversations):
            first, second = rng.sample(pool, 2)
            moment = moment_between(now - timedelta(days=120), now - timedelta(hours=2))
            for turn in range(rng.choice([1, 2, 2, 3, 3, 4, 5])):
                sender, recipient = (first, second) if turn % 2 == 0 else (second, first)
                dms.append((moment, len(dms), {"workspace_id": workspace, "sender_id": uid(sender), "recipient_id": uid(recipient), "text": rng.choice(DM_TEXTS), "created_at": to_iso(moment)}))
                moment += timedelta(minutes=rng.randint(1, 90), seconds=rng.randint(0, 59))
                if moment >= now - timedelta(minutes=30):
                    break
    dms.sort(key=lambda item: (item[0], item[1]))
    dm_rows = [{"id": f"D-{1001 + index}", **row} for index, (_, _, row) in enumerate(dms)]
    for fixture_id, workspace, sender, recipient, when, text in FIXTURE_DMS:
        if (workspace, sender) not in ws_join or (workspace, recipient) not in ws_join:
            raise ValueError(f"{fixture_id}: both people must belong to {workspace}")
        dm_rows.append({"id": fixture_id, "workspace_id": workspace, "sender_id": uid(sender), "recipient_id": uid(recipient), "text": text, "created_at": to_iso(at(when))})
    db.insert_many("direct_messages", dm_rows)

    # ---------------------------------------------------------------- audit trail
    events.sort(key=lambda item: (item[0], item[1]["channel_id"], item[1]["event_type"], item[1]["target_user_id"] or ""))
    db.insert_many("channel_events", [{"id": index + 1, **row} for index, (_, row) in enumerate(events)])
