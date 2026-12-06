"""Local, synthetic UX1-33 timing evidence. No SaaS telemetry or Provider calls."""

import argparse
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

from ux1_fixture_catalog import scenario
from ux1_responsive_fixtures import install


OBSERVERS = '''(() => {
  const records={lcp:[],events:[],longtasks:[],supported:PerformanceObserver.supportedEntryTypes};
  window.__uxTiming=records;
  for(const [type,key] of [['largest-contentful-paint','lcp'],['event','events'],['longtask','longtasks']]){
    if(!records.supported.includes(type))continue;
    new PerformanceObserver(list=>{for(const e of list.getEntries())records[key].push({
      name:e.name,start:e.startTime,duration:e.duration,interaction:e.interactionId??null});})
      .observe({type,buffered:true,...(type==='event'?{durationThreshold:16}:{})});
  }
})();'''


def bundle_evidence(directory):
    root = Path(directory)
    index = root / 'index.html'
    if not index.is_file():
        return {'status': 'NOT_AVAILABLE', 'source_revision': 'UNVERIFIED'}
    text = index.read_text()
    paths = re.findall(r'(?:src|href)="(/assets/[^"?]+\.(?:js|css))"', text)
    assets = []
    for item in paths:
        path = root / item.lstrip('/')
        data = path.read_bytes()
        assets.append({'path': item, 'bytes': len(data), 'gzip_bytes': len(gzip.compress(data, mtime=0)),
                       'sha256': hashlib.sha256(data).hexdigest()})
    lazy = [{'path': str(path.relative_to(root)), 'gzip_bytes': len(gzip.compress(path.read_bytes(), mtime=0))}
            for path in sorted((root / 'assets').glob('GraphViewer-*.js'))]
    return {'status': 'MEASURED', 'source_revision': 'UNVERIFIED', 'initial_assets': assets, 'graph_chunks': lazy}


def run(args):
    if urlparse(args.base_url).hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('Performance fixtures must use a Local Web URL.')
    cases = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.chrome)
        try:
            for name in ('graph-80', 'roster-500'):
                page = browser.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce')
                page.add_init_script(OBSERVERS)
                case = scenario(args.workspace_id, name)
                unexpected = install(page, args.workspace_id, records=case.records, http_errors=case.http_errors,
                                     workspace_name='Synthetic performance fixture')
                readiness = []
                agent_id = next(agent['id'] for agent in case.records['organization/agents'] if agent['enabled'])

                def readiness_response(route):
                    query = parse_qs(urlparse(route.request.url).query)
                    if route.request.method != 'GET' or query != {'action': ['assistant_reply'], 'agent_id': [agent_id]}:
                        route.fallback()
                        return
                    readiness.append(agent_id)
                    observed = datetime.now(timezone.utc)
                    route.fulfill(json={'schema_version': 1, 'action': 'assistant_reply',
                        'scope': {'workspace_id': args.workspace_id, 'agent_id': agent_id}, 'supported': True,
                        'authorization': 'allowed', 'readiness': 'blocked', 'observed_at': observed.isoformat(),
                        'stale_after': (observed + timedelta(minutes=2)).isoformat(), 'checks': [], 'preflight_kind': None})

                page.route(f'**/api/workspaces/{args.workspace_id}/action-readiness?*', readiness_response)
                errors, writes = [], []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('request', lambda req: writes.append(req.url) if req.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                cdp = page.context.new_cdp_session(page)
                cdp.send('Network.enable')
                cdp.send('Network.clearBrowserCache')
                cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
                cdp.send('Emulation.setCPUThrottlingRate', {'rate': args.cpu_rate})
                page.goto(f'{args.base_url.rstrip("/")}/workspaces/{args.workspace_id}/team', wait_until='networkidle')
                assert not readiness and not unexpected, (readiness, unexpected)
                page.get_by_text('Explore configured team structure', exact=True).click()
                if name == 'graph-80':
                    page.get_by_role('button', name='Map', exact=True).first.click()
                    page.wait_for_function('document.querySelectorAll(".ux-team-explorer .react-flow__node").length===80')
                    search = page.get_by_role('searchbox', name='Search loaded map')
                    search.press_sequentially('Agent 078', delay=20)
                    page.get_by_role('button', name='Synthetic Agent 078', exact=True).last.click()
                    page.get_by_role('button', name='Close details', exact=True).click()
                else:
                    page.get_by_role('button', name='List', exact=True).first.click()
                    assert page.locator('.ux-team-explorer-list li').count() == 12
                    search = page.get_by_label('Find an Agent', exact=True)
                    search.press_sequentially('Agent 499', delay=20)
                    assert page.locator('.ux-team-explorer-list li').count() == 1
                page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
                timing = page.evaluate('window.__uxTiming')
                detail = page.get_by_text('Check current response readiness', exact=True).first
                assert not readiness
                detail.click()
                page.get_by_text('Action blocked', exact=True).wait_for()
                assert readiness == [agent_id]
                detail.click()
                page.get_by_text('Action blocked', exact=True).wait_for(state='detached')
                lcp = timing['lcp'][-1]['start'] if timing['lcp'] else None
                interactions = [item['duration'] for item in timing['events'] if item['interaction']]
                # A small local sample: worst observed Event Timing interaction, not field p75.
                interaction = max(interactions) if interactions else None
                row = {'fixture': name, 'fingerprint': case.fingerprint(), 'lcp_ms': lcp,
                       'worst_observed_interaction_ms': interaction, 'event_timing': timing['events'],
                       'long_tasks_over_50ms': [item for item in timing['longtasks'] if item['duration'] > 50],
                       'supported_entry_types': timing['supported'], 'writes': len(writes), 'pageerrors': errors,
                       'collapsed_readiness_requests': 0, 'expanded_readiness_requests': len(readiness)}
                row['timing_status'] = 'MEASURED' if lcp is not None and interaction is not None else 'INCOMPLETE'
                row['within_local_target'] = lcp is not None and interaction is not None and lcp <= 2500 and interaction <= 200
                cases.append(row)
                assert not unexpected and not writes and not errors, (unexpected, writes, errors)
                page.close()
        finally:
            browser.close()
    report = {'timestamp': datetime.now(timezone.utc).isoformat(), 'server_mode': args.server_mode,
              'browser': args.chrome, 'viewport': [1440, 900], 'cpu_throttle_rate': args.cpu_rate,
              'cache': 'disabled; cleared per fixture', 'synthetic_only': True, 'cases': cases,
              'bundle': bundle_evidence(args.build_directory), 'field_core_web_vitals': 'NOT_MEASURED',
              'status': 'PASS' if all(case['within_local_target'] for case in cases) else 'REVIEW_REQUIRED'}
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2))
    print(json.dumps({'status': report['status'], 'cases': [{k: v for k, v in case.items()
          if k in ('fixture', 'lcp_ms', 'worst_observed_interaction_ms', 'timing_status')} for case in cases]}))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--server-mode', choices=['development', 'preview'], required=True)
    parser.add_argument('--cpu-rate', type=int, choices=[1, 2, 4, 6], default=1)
    parser.add_argument('--build-directory', default='apps/web/dist')
    parser.add_argument('--report', default='.local/ux-audit/ux1-33/performance.json')
    raise SystemExit(run(parser.parse_args()))
