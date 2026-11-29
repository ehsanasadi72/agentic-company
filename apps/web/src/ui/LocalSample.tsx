import { useState } from 'react';

const seedCommand = 'python3 scripts/demo_workspace.py';

export default function LocalSample() {
  const [copyResult, setCopyResult] = useState<'' | 'copied' | 'unavailable'>('');

  async function copy() {
    try {
      await navigator.clipboard.writeText(seedCommand);
      setCopyResult('copied');
    } catch {
      setCopyResult('unavailable');
    }
  }

  return <details className="directory-sample">
    <summary>Try the sample workshop</summary>
    <p>Explore a fictional project with an invitation draft, a review task, and a follow-up. No model connection is required.</p>
    <p>Run this from the repository on the machine running this Local installation. Then open the Sample tasks link it prints.</p>
    <div className="directory-sample-command">
      <code>{seedCommand}</code>
      <button type="button" onClick={() => { void copy(); }}>Copy command</button>
    </div>
    {copyResult && <p role="status">
      {copyResult === 'copied' ? 'Command copied.' : 'Select the command to copy it manually.'}
    </p>}
  </details>;
}
