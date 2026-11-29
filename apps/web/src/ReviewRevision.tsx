export default function ReviewRevision({ kind, revision }: {kind:string;revision:string|number|null|undefined}) {
  const query = new URLSearchParams(window.location.search);
  const expected = query.get('review') === kind ? query.get('revision') : null;
  return expected && expected !== String(revision) ? <p role="alert" className="review-revision-notice">
    <strong>Review updated version.</strong> The item changed since the review inbox was opened. Read the current version and evidence before making a decision.
  </p> : null;
}
