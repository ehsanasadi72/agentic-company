import { releases } from '../releaseHistory';

export default function ReleaseDetails() {
    const release = releases[0];
    const revision = import.meta.env.VITE_AGENTIC_COMPANY_REVISION;
    const build = typeof revision === 'string' && /^[a-f0-9]{12,64}$/.test(revision) ? revision : null;
    return <details className="app-release">
      <summary aria-label={`Agentic Company v${release.version}`}>v{release.version}</summary>
      <div className="app-release-panel">
        <strong>Agentic Company v{release.version}</strong>
        <p>{import.meta.env.DEV ? 'Development build' : 'Server build'}{build && <> · <code title={build}>{build.slice(0,12)}</code></>}</p>
        <ul>{release.changes.map(change=><li key={change}>{change}</li>)}</ul>
        {releases.slice(1).map(previous=><details className="app-release-previous" key={previous.version}>
          <summary>v{previous.version}</summary>
          <ul>{previous.changes.map(change=><li key={change}>{change}</li>)}</ul>
        </details>)}
      </div>
    </details>;
}
