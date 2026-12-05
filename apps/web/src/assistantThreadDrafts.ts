import type {api} from './api';
import type {AttachmentDraft} from './ConversationAttachments';
import {readContextVersion} from './pendingReads.ts';

export type RepairTarget = {conversationId: string; id: string; title: string; revision: string | null; projectId: string | null};
export type AssistantRequest = Parameters<typeof api.submitAssistantRequest>[1];
export type ThreadDraft = {text?: string; files?: AttachmentDraft[]; target?: RepairTarget | null; pending?: AssistantRequest | null};

let activeScope = '';
let drafts = new Map<string, ThreadDraft>();

// Keep drafts across permission refreshes, but never across a new authenticated read context.
// AccessProvider remounts this workspace subtree when identity or workspace changes.
export function assistantThreadDrafts(identity: string, workspace: string) {
  const scope = JSON.stringify([identity, workspace, readContextVersion()]);
  if (activeScope !== scope) {
    activeScope = scope;
    drafts.clear();
    drafts = new Map();
  }
  return drafts;
}
