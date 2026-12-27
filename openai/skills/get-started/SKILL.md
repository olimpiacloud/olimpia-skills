---
name: get-started
description: Welcomes a user to Olimpia, shows what their team already has and helps with the first deployment. Use when the plugin is first installed or the user asks how to start with Olimpia.
---

# Get started with Olimpia

1. Greet the user in one short sentence and call `list_projects`.
2. If the team has apps, summarize the projects and the health of their apps, and offer to review the ones that fail with `get_deployment` and `get_logs`.
3. If it is empty, ask what they want to publish: a folder, a GitHub repository, a Docker image or a ready-made template. Follow the `olimpia` skill for the deployment.
4. Before creating resources, check `get_usage` and say what will be created.

Keep it short. Do not quote prices or recommend a plan. If something is not included in the current plan, say so once and offer what fits in it.
