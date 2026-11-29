import Markdown from 'react-markdown';

export function safeMarkdownUrl(value: string): string {
  if (value.startsWith('/') && !value.startsWith('//')) return value;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : '';
  } catch {
    return '';
  }
}

export default function SafeMarkdown({text}: {text:string}) {
  return <Markdown skipHtml urlTransform={safeMarkdownUrl} components={{
    a: ({href,children}) => href ? <a href={href} target="_blank" rel="noopener noreferrer nofollow">{children}</a> : <span>{children}</span>,
    img: () => null,
    pre: ({children}) => <pre dir="ltr">{children}</pre>,
    code: ({children,className}) => <code dir="ltr" className={className}>{children}</code>,
  }}>{text}</Markdown>;
}
