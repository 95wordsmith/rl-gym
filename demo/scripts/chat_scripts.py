"""Scripted chat sessions for the demo.

The assistant's words are written here by hand (no model runs). Every tool call is executed by
``record_demo_data.py`` through the real gym tools, so results and database changes are genuine.
``from_task`` borrows the tool calls of a ready-made task's reference solution.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def task(gym: str, name: str) -> dict[str, Any]:
    return json.loads((ROOT / "packages" / "gyms" / gym / "tests" / "oracle_tasks" / f"{name}.json").read_text(encoding="utf-8"))


def calls(gym: str, name: str, say: dict[int, str] | None = None) -> list[dict[str, Any]]:
    out = []
    for i, step in enumerate(task(gym, name).get("oracle_solution") or []):
        call = {"tool_name": step["tool_name"], "arguments": step.get("arguments") or {}}
        if say and i in say:
            call["say"] = say[i]
        out.append(call)
    return out


def initial(gym: str, name: str) -> dict[str, Any]:
    return task(gym, name).get("initial_state") or {"type": "gym_default"}


CHATS: list[dict[str, Any]] = [
    {
        "id": "helpdesk-escalate-outage",
        "title": "Escalate an API outage",
        "gym_id": "helpdesk",
        "turns": [
            {
                "user": task("helpdesk", "hard_escalate_api_outage")["user_prompt"],
                "thinking": "I need Priya's current ticket first. I'll find the customer, look at her open tickets, then make the four changes and reply.",
                "calls": calls(
                    "helpdesk",
                    "hard_escalate_api_outage",
                    {
                        0: "Looking up the customer called Priya.",
                        1: "Checking her ticket history to find the ticket about the 503 errors.",
                        2: "T-1301 is the current one. Reading it before I change it.",
                        3: "Raising the priority to urgent.",
                        4: "Moving it to Tier 2 Technical and assigning it to myself.",
                        5: "Recording the incident number where only agents can see it.",
                        6: "Letting Priya know that engineering is on it.",
                    },
                ),
                "answer": "Done. Ticket **T-1301** (API 503 errors) is now:\n\n- priority **urgent**\n- in **Tier 2 Technical**, assigned to me\n- linked to **INC-4471** in an internal note\n\nPriya received a public reply saying engineering is actively investigating and that we will follow up as soon as we know more.",
            },
            {
                "user": "Thanks. Tag it with outage as well so it shows up in the incident view.",
                "thinking": "One more change on the same ticket: add the tag.",
                "calls": [{"tool_name": "add_ticket_tags", "arguments": {"ticket_id": "T-1301", "tags": ["outage"]}, "say": "Adding the outage tag to T-1301."}],
                "answer": "T-1301 now carries the **outage** tag. Nothing else was changed.",
            },
        ],
    },
    {
        "id": "helpdesk-duplicate",
        "title": "Close a duplicate ticket (recovers from an error)",
        "gym_id": "helpdesk",
        "turns": [
            {
                "user": task("helpdesk", "medium_close_duplicate")["user_prompt"],
                "thinking": "Find both of Liam's tickets about the blender, decide which one is newer, then tag, note and solve that one only.",
                "calls": [
                    *calls("helpdesk", "medium_close_duplicate", {0: "Searching for Liam O'Connor.", 1: "Listing his tickets to find the two about the blender."})[:2],
                    {"tool_name": "add_ticket_tags", "arguments": {"ticket_id": "T-1203", "tags": ["duplicate"]}, "say": "T-1203 is the newer ticket and T-1188 the original. Tagging T-1203."},
                    {"tool_name": "add_internal_note", "arguments": {"ticket_id": "T-1203", "body": "Duplicate of T-1188 (same damaged blender delivery, order 77102). Handling continues on the original ticket."}, "say": "Adding the internal note that points to T-1188."},
                    {"tool_name": "update_ticket_status", "arguments": {"ticket_id": "T-1203", "status": "solved"}, "say": "Marking it solved."},
                    {"tool_name": "update_ticket_status", "arguments": {"ticket_id": "T-1203", "status": "open"}, "say": "The tool refused: a new ticket has to be opened before it can be solved. Opening it first."},
                    {"tool_name": "update_ticket_status", "arguments": {"ticket_id": "T-1203", "status": "solved"}, "say": "Now solving it."},
                ],
                "answer": "Closed out **T-1203** as a duplicate of **T-1188**:\n\n- tagged `duplicate`\n- internal note referencing T-1188\n- status **solved** (the helpdesk only allows *new → open → solved*, so I opened it first after the first attempt was refused)\n\nThe original ticket T-1188 was not touched.",
            }
        ],
    },
    {
        "id": "crm-close-won",
        "title": "Record a won deal",
        "gym_id": "crm",
        "turns": [
            {
                "user": task("crm", "hard_close_won_final_amount")["user_prompt"],
                "thinking": "Find the opportunity, move it through the pipeline to closed won with the negotiated amount, add the note and complete the open task.",
                "calls": calls(
                    "crm",
                    "hard_close_won_final_amount",
                    {
                        0: "Searching for the Lab Data Platform opportunity.",
                        1: "Reading opp_0001 to see its current stage and amount.",
                        2: "The pipeline doesn't allow skipping stages, so I'm moving it to negotiation first.",
                        3: "Closing it as won with $212,000.",
                        4: "Adding the note about the signed MSA.",
                        5: "Looking for your open task on this deal.",
                        6: "Completing it.",
                    },
                ),
                "answer": "**Meridian Biotech – Lab Data Platform** is now **closed won** at **$212,000**.\n\n- note added: *Signed MSA received on February 10; three-year term.*\n- your open task on the deal is completed",
            }
        ],
    },
    {
        "id": "ecommerce-cancel-refund",
        "title": "Cancel an order and refund the rest",
        "gym_id": "ecommerce",
        "turns": [
            {
                "user": task("ecommerce", "hard_cancel_and_refund_remainder")["user_prompt"],
                "thinking": "Find Elena's unshipped standing-desk order, cancel it, then refund whatever part of the payment has not been refunded already.",
                "calls": calls(
                    "ecommerce",
                    "hard_cancel_and_refund_remainder",
                    {
                        0: "Looking up Elena Sokolova.",
                        1: "Listing her orders.",
                        2: "ORD-10550 contains the standing desk and hasn't shipped. Checking it in detail.",
                        3: "Cancelling the order at the customer's request.",
                        4: "Checking the payment: part of it may already have been refunded.",
                        5: "Refunding the remaining $488.00.",
                    },
                ),
                "answer": "Order **ORD-10550** (standing desk) is **cancelled**. Part of the payment had already been refunded, so I refunded the remaining **$488.00** to Elena's original payment. She has now received back everything she paid for it.",
            }
        ],
    },
    {
        "id": "projects-offboard",
        "title": "Hand over a leaving engineer's work",
        "gym_id": "projects",
        "turns": [
            {
                "user": task("projects", "hard_offboard_project_member")["user_prompt"],
                "thinking": "Find both people, list Tomas's unfinished Web Storefront issues, reassign them to Daniel, then remove Tomas from the project.",
                "calls": calls(
                    "projects",
                    "hard_offboard_project_member",
                    {0: "Finding Tomas Herrera.", 1: "Finding Daniel Novak.", 2: "Listing Tomas's unfinished issues in WEB.", 3: "Reassigning them to Daniel, one by one.", 8: "All handed over. Removing Tomas from the project."},
                ),
                "answer": "Handed over **5 unfinished issues** in Web Storefront from Tomas Herrera to Daniel Novak: WEB-127, WEB-138, WEB-144, WEB-152 and WEB-155. Tomas has been **removed from the WEB project**. His finished issues and his work in other projects were left as they were.",
            }
        ],
    },
    {
        "id": "messaging-cutover",
        "title": "Announce a date that was agreed in a thread",
        "gym_id": "messaging",
        "turns": [
            {
                "user": task("messaging", "hard_announce_cutover_in_deploys")["user_prompt"],
                "thinking": "The agreed date is somewhere in #proj-atlas, probably in a thread. Find it, then post in #deploys.",
                "calls": calls(
                    "messaging",
                    "hard_announce_cutover_in_deploys",
                    {
                        0: "Finding #deploys.",
                        1: "Finding #proj-atlas.",
                        2: "Searching #proj-atlas for the cutover discussion.",
                        3: "Reading the thread: earlier dates were proposed and then changed.",
                        4: "I'm not a member of #deploys yet, so I'm joining it.",
                        5: "Posting the announcement.",
                    },
                ),
                "answer": "Posted in **#deploys**: the Atlas cutover is scheduled for **Tuesday, Feb 24 at 06:00 UTC**, with **Daniel Novak** as rollback owner. I took the date from the end of the thread in #proj-atlas; the earlier proposals in it had been superseded.",
            }
        ],
    },
    {
        "id": "itsm-phone-incident",
        "title": "Log an incident from a phone call",
        "gym_id": "itsm",
        "initial_state": initial("itsm", "medium_log_phone_incident"),
        "turns": [
            {
                "user": task("itsm", "medium_log_phone_incident")["user_prompt"],
                "thinking": "I need three identifiers: the caller, the service offering and the assignment group. Then create the incident.",
                "calls": calls("itsm", "medium_log_phone_incident", {0: "Looking up Kimberly Collins.", 1: "Finding the Messaging Compliance service offering.", 2: "Finding the Service Desk Operations group.", 3: "Creating the incident."}),
                "answer": "Logged a new incident for **Kimberly Collins** (channel: phone): *Outlook search returns no results*, against **Messaging Compliance**, category software, impact medium, urgency high, assigned to **Service Desk Operations**.",
            }
        ],
    },
    {
        "id": "doordash-menu",
        "title": "Update a restaurant's menu",
        "gym_id": "doordash",
        "initial_state": initial("doordash", "medium_menu_changes"),
        "turns": [
            {
                "user": task("doordash", "medium_menu_changes")["user_prompt"],
                "thinking": "Find the store in Atlanta, then the two menu items, then make the two changes.",
                "calls": calls(
                    "doordash",
                    "medium_menu_changes",
                    {0: "Turning Atlanta, GA into coordinates.", 1: "Searching stores near Atlanta for Hot Dog Haven.", 2: "Finding the Pan-Seared Duck.", 3: "Marking it unavailable.", 4: "Finding the Ribeye Steak.", 5: "Setting its price to $28.99."},
                ),
                "answer": "Hot Dog Haven (Atlanta) menu updated:\n\n- **Pan-Seared Duck** is now unavailable\n- **Ribeye Steak** now costs **$28.99**",
            }
        ],
    },
]
