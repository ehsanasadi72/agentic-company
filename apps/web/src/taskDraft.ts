export const taskDraftInstructions = [
    '',
    '',
    'Task assistant request:',
    'Help turn my request into one workspace task. Ask a short follow-up if a required outcome is unclear. Do not invent missing facts, claim that a task was saved, or start any work.',
    'When you can propose a useful task, include one task-draft block with a JSON object. Use my language and keep the title 3–400 characters and the expected result 10–600 characters.',
    '```task-draft',
    '{"title":"Task title","expected_result":"A concrete, verifiable outcome"}',
    '```',
].join('\n');

export const assistantDraftInstructions = [
    '',
    '',
    'Task assistant request:',
    'Draft actionable workspace tasks from my request. Ask a short follow-up when an outcome is unclear. Do not invent facts, claim tasks were saved, or start work.',
    'Return one task-draft block per task, up to five. Each block contains only a JSON object with title (3–400 characters) and expected_result (10–600 characters). Use my language.',
    '```task-draft',
    '{"title":"Task title","expected_result":"A concrete, verifiable outcome"}',
    '```',
].join('\n');

export function visibleTaskRequest(message: string): string {
    const suffix = [taskDraftInstructions,assistantDraftInstructions].find(instructions=>message.endsWith(instructions));
    return suffix ? message.slice(0,-suffix.length) : message;
}

export type TaskDraft = {title:string;expected_result:string};

export function parseTaskDraft(reply: string): TaskDraft | null {
    const drafts = parseTaskDrafts(reply);
    return drafts.length === 1 ? drafts[0] : null;
}

export function parseTaskDrafts(reply: string): TaskDraft[] {
    const blocks = [...reply.matchAll(/(?:^|\n)```task-draft[ \t]*\r?\n([\s\S]+?)\r?\n```(?=\s|$)/g)];
    if (blocks.length > 5 || blocks.some(block=>block[1].length>6000)) return [];
    const drafts = blocks.map(block=>decodeDraft(block[1]));
    if (!drafts.every((draft):draft is TaskDraft=>draft!==null)) return [];
    const unique = new Set(drafts.map(draft=>JSON.stringify([draft.title,draft.expected_result])));
    return unique.size === drafts.length ? drafts : [];
}

function decodeDraft(json: string): TaskDraft | null {
    try {
        const candidate: unknown = JSON.parse(json);
        if (!candidate || typeof candidate !== 'object' || Array.isArray(candidate) ||
            !('title' in candidate) || !('expected_result' in candidate) ||
            Object.keys(candidate).length !== 2 ||
            typeof candidate.title !== 'string' || typeof candidate.expected_result !== 'string') return null;
        const title = candidate.title.trim();
        const expected_result = candidate.expected_result.trim();
        if (title.length < 3 || title.length > 400 || expected_result.length < 10 || expected_result.length > 600 ||
            title.includes('\x00') || expected_result.includes('\x00')) return null;
        return {title, expected_result};
    } catch {
        return null;
    }
}
