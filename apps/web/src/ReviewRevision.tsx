/** Inbox links are exact revision selectors, not approval of a newer record. */
export function reviewRevisionMatches(kind:string, revision:string|number|null|undefined) {
  const query=new URLSearchParams(window.location.search);
  if(query.get('review')!==kind || !query.has('revision'))return true;
  return revision!=null && query.get('revision')===String(revision);
}

export default function ReviewRevision({kind,revision}:{kind:string;revision:string|number|null|undefined}) {
  if(reviewRevisionMatches(kind,revision))return null;
  const url=new URL(window.location.href);
  if(revision!=null)url.searchParams.set('revision',String(revision));
  return <p role="alert" className="review-revision-notice">
    <strong>Review updated version.</strong> The inbox revision is no longer current. This link cannot approve the changed record.
    {revision!=null&&<> <a href={url.pathname+url.search+url.hash}>Open current version for a new decision</a></>}
  </p>;
}
