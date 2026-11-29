# Work in your first workspace

## Follow the sample from draft to review

1. Create the fictional workshop project using the [quickstart](DEPLOYMENT.md).
2. Open **Invitation draft** from the terminal output. Note the agenda and which event details remain open.
3. Open **Sample tasks**. Select **Review the workshop invitation**, start manual work, then report the review with the agenda and open questions.
4. Open **Prepare the final workshop invitation**. It can now start. Its task details retain the prerequisite and expected result.

The work queue distinguishes human-reported completion from evidence produced by an Agent Run. Repeating the seed keeps completed work and the saved draft. You can change the synthetic example in the UI.

## Verify a software preview

With the [Local stack](DEPLOYMENT.md) running, seed a second project in the same sample workspace.

```bash
python3 scripts/demo_workspace.py --scenario software
```

1. Open **Release checklist** from the terminal output. It uses your Local Web address as a preview and gives the health command and expected response.
2. Open **Software project** and start **Verify the preview health endpoint**. Run the checklist command and record the actual HTTP status, response, and UTC time in the task. If the check fails, leave the task open and record the issue.
3. Report the successful check as done. In **Write preview release notes**, draft a note that cites the observed health result and describes the scope of the check.

This exercise takes a preview URL and a checklist as input and produces a recorded API check and a draft release note. The health route checks API availability. Database, worker, and model checks are separate. Repeating the seed preserves recorded progress in both projects.

## Request an Assistant reply

Follow [model setup](DEPLOYMENT.md#connect-a-model) before asking the Assistant for a model-backed reply. Open **Assistant** in the Workspace and describe the outcome. Set Project context when the request is about a specific Project. When confirming a Run, review the model, budget estimate and any attachments. The model reply, a proposed task, and work performed on that task have separate states.

Open **Run details** to see whether the provider responded and measured usage was recorded. If the outcome is unknown, inspect the run evidence before making another request. A new reply may incur a separate charge. [Operations](OPERATIONS.md)
