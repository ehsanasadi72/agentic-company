import { useEffect, useRef, useState } from 'react';
import { ActionButton } from './Access';
import { api, type MessageAttachment, type MessageAttachmentRef } from './api';
import { conversationAttachment, type AttachmentMedia } from './managedArtifactMedia';
import { Icon } from './ui/Icon';
import './ConversationAttachments.css';

export function SavedConversationAttachments({ workspaceId, attachments }: {
  workspaceId: string;
  attachments: MessageAttachment[];
}) {
  return <ul aria-label="Message attachments">{attachments.map(attachment => <li key={attachment.artifact_id}>
    {attachment.available ? <a download href={`/api/workspaces/${encodeURIComponent(workspaceId)}/artifacts/${encodeURIComponent(attachment.artifact_id)}/content`}>
      {attachment.filename}
    </a> : 'Attachment is no longer available'}
  </li>)}</ul>;
}

export type AttachmentDraft = { requestId: string; file: File; mediaType: AttachmentMedia };
export const attachmentLimit = 4;
export const emptyAttachmentDraft = { attachments: [] as AttachmentDraft[], notice: '' };

export function pastedFiles(clipboard: DataTransfer): File[] {
  const files = Array.from(clipboard.files);
  if (files.length) return files;
  return Array.from(clipboard.items).flatMap(item => {
    const file = item.kind === 'file' ? item.getAsFile() : null;
    return file ? [file] : [];
  });
}

export function addAttachmentFiles(current: AttachmentDraft[], files: File[]) {
  const attachments = [...current];
  const issues = new Set<string>();
  for (const original of files) {
    if (attachments.length >= attachmentLimit) {
      issues.add('A message can have up to four attachments.');
      break;
    }
    const attachment = conversationAttachment(original);
    if (!attachment) {
      issues.add('Use PNG, JPEG, WebP, PDF, text, Markdown, CSV or HTML.');
      continue;
    }
    const maxSize = attachment.mediaType.startsWith('image/') ? 2 * 1024 * 1024 : 256 * 1024;
    if (!attachment.file.size || attachment.file.size > maxSize) {
      issues.add('Images can be up to 2 MB and documents up to 256 KB. Choose a non-empty file.');
      continue;
    }
    attachments.push({ ...attachment, requestId: crypto.randomUUID() });
  }
  return { attachments, notice: [...issues].join(' ') };
}

export async function uploadDraftAttachments(workspaceId: string, drafts: AttachmentDraft[]): Promise<MessageAttachmentRef[]> {
  const references = [];
  for (const draft of drafts) {
    const saved = await api.uploadArtifact(workspaceId, draft.file, draft.mediaType, draft.requestId, 'private');
    references.push({ artifact_id: saved.id, sha256: saved.sha256 });
  }
  return references;
}

function DraftImage({ file, mediaType }: { file: File; mediaType: AttachmentMedia }) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    const reader = new FileReader();
    reader.onload = () => setUrl(typeof reader.result === 'string' ? reader.result : '');
    reader.readAsDataURL(file.slice(0, file.size, mediaType));
    return () => { reader.onload = null; reader.abort(); };
  }, [file, mediaType]);
  return url ? <img src={url} alt="" className="conversation-attachment-preview"/> : null;
}

export function ConversationAttachments({ attachments, disabled, notice, onSelect, onRemove }: {
  attachments: AttachmentDraft[];
  disabled: boolean;
  notice: string;
  onSelect: (files: File[]) => void;
  onRemove: (requestId: string) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  return <div className="conversation-attachments">
    {!!attachments.length && <ul aria-label="Draft attachments">{attachments.map(attachment => <li key={attachment.requestId}>
      {attachment.mediaType.startsWith('image/') && <DraftImage file={attachment.file} mediaType={attachment.mediaType}/>}
      <span title={attachment.file.name} dir="auto">{attachment.file.name}</span>
      <button type="button" disabled={disabled} aria-label={`Remove ${attachment.file.name}`}
        onClick={() => onRemove(attachment.requestId)}><Icon name="close" size={15}/></button>
    </li>)}</ul>}
    <div className="conversation-attachment-tools">
      <input ref={input} type="file" multiple hidden accept=".png,.jpg,.jpeg,.webp,.txt,.md,.csv,.html,.htm,.pdf"
        onChange={event => {
          onSelect(Array.from(event.currentTarget.files ?? []));
          event.currentTarget.value = '';
        }}/>
      <ActionButton type="button" disabled={disabled || attachments.length >= attachmentLimit}
        onClick={() => input.current?.click()}>Attach files</ActionButton>
      <small>Paste an image or file to attach it.</small>
    </div>
    {!!attachments.length && <small role="status">{attachments.length} of {attachmentLimit} attachments. Files are saved with your message.</small>}
    {notice && <p role="alert">{notice}</p>}
  </div>;
}
