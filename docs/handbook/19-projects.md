# 19. Client projects
<!-- ui:summary Work for clients: a project for one client, its batches, and the tasks each batch holds -->

[← Training data](18-training-data.md) · [Handbook](README.md) · Next: [Glossary →](glossary.md)

## What this part is for

Tasks and trajectories are made for somebody. **Projects** keeps that order: a **project** is the work for one
client, a project holds **batches**, and a batch is a set of tasks that belong together, for example one
delivery.

| | |
|---|---|
| **Project** | Has a name, the client it is for, and a description. Holds any number of batches. |
| **Batch** | Has a name and a kind, and holds a set of tasks. |
| **Evals batch** | Holds [tasks](08-tasks.md) of the platform: a request, a golden solution and verifiers. |
| **SFT batch** | Holds [trajectories](18-training-data.md) written in the SFT part. |

Two names are used elsewhere for other things, so that nothing gets mixed up:

- An **SFT project** (in the SFT part) holds the guidelines and the rubric that trajectories are written to. A
  client project only groups. A trajectory of any SFT project can go into an SFT batch.
- A batch on the page **Rollouts & Benchmarks** is one *run* of many tasks against a model. A batch here is a
  *set* of tasks and runs nothing.

## The project list

**Projects** in the menu lists every project with its client, the number of batches (and how many of each
kind), and the number of tasks in all its batches. The search box looks in the name and in the client.

**New project** asks for a name, the client and a description, and opens the new project's page.

## A project's page

At the top: the client, the counts, and the description. **Edit** changes name, client and description.
**Delete** removes the project and its batches. It never deletes a task or a trajectory.

Below is the list of **Batches**. **New batch** asks for:

| Field | |
|---|---|
| **Name** | Must be different from the other batches of this project. |
| **Kind** | **Evals batch** or **SFT batch**. It is chosen once: a batch keeps its kind, so that it never holds a mixture. |
| **Description** | Free text. |

## A batch

A batch's page lists what it holds. For an evals batch each row shows the task's gym, difficulty and whether
it is [validated](08-tasks.md#validation-proving-a-task-is-sound); for an SFT batch, the trajectory's state
(draft, handed in, approved …), its SFT project and its author. A row opens the task or the trajectory.

**Add tasks** (or **Add trajectories**) opens a list to choose from, with a search box and, for tasks, a
filter by gym. Tick what you want, or press **Select the … shown**, then **Add**. What is already in the batch
is marked and cannot be added twice.

Things worth knowing:

- A batch **points at** its tasks; it does not copy them. The row always shows the task as it is now. If you
  change a task, every batch that holds it shows the change.
- The **same task can be in several batches**, also in batches of different projects.
- The **×** at the end of a row takes the task out of the batch. The task itself stays.
- If a task or trajectory is deleted elsewhere, its row stays in the batch and reads **No longer exists**, so
  that a delivery does not shrink without anybody noticing. Take the row out when you have seen it.
- A batch has no state of its own, and it does not start runs or produce files. To run the tasks of an evals
  batch against a model, use [Rollouts & Benchmarks](12-batches-and-analytics.md); to produce training files
  from approved trajectories, use [datasets](18-training-data.md#datasets).

## Who can do what

| Role | Can |
|---|---|
| **viewer**, **reviewer** | Read projects and batches. |
| **researcher**, **admin** | Create, change and delete projects and batches, and put tasks in and take them out. |
| **annotator** | Nothing here: annotators see only their own trajectories. |

Every change is written to the audit log.
