"""UX1-30 local axe, keyboard, contrast, bidi and reduced-motion checks.

Synthetic read-only records; no accessibility certification or screen-reader claim.
axe API: https://github.com/dequelabs/axe-core/blob/develop/doc/API.md
"""

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from ux1_responsive_fixtures import AGENT, GOAL, MISSION, PROJECT, TASK, SPECIALIST, install, sections


AXE = Path(__file__).resolve().parents[1] / 'apps/web/node_modules/axe-core/axe.min.js'


def contrast(foreground, background):
    def luminance(value):
        values = [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))
    light, dark = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (light + .05) / (dark + .05)


def measure_palette(page):
    tokens = page.evaluate('''() => {const s=getComputedStyle(document.documentElement);
        return Object.fromEntries(['text','muted','page','surface','raised','action','control','focus']
            .map(k=>[k,s.getPropertyValue('--ux-'+k).trim()]));}''')
    primary = page.locator('.ux-dashboard-primary')
    primary.hover()
    hover = primary.evaluate('''e=>{const s=getComputedStyle(e);const hex=v=>'#'+v.match(/[0-9]+/g).slice(0,3)
        .map(n=>Number(n).toString(16).padStart(2,'0')).join('');return [hex(s.color),hex(s.backgroundColor)];}''')
    page.mouse.move(0, 0)
    pairs = [(fg + '/' + bg, tokens[fg], tokens[bg], 4.5)
             for fg in ('text', 'muted') for bg in ('page', 'surface', 'raised')]
    pairs += [('primary', '#ffffff', tokens['action'], 4.5), ('primary-hover', hover[0], hover[1], 4.5),
              ('input-boundary', tokens['control'], tokens['page'], 3),
              ('focus', tokens['focus'], tokens['raised'], 3),
              ('map-label', tokens['muted'], '#162237', 4.5),
              ('map-boundary', tokens['control'], '#162237', 3)]
    values = {name: round(contrast(fg, bg), 2) for name, fg, bg, _ in pairs}
    for name, fg, bg, minimum in pairs:
        assert contrast(fg, bg) >= minimum, (name, values[name], minimum)
    return values


def keyboard_to(page, target):
    """Reach a visible element with real sequential Tab presses, without focus()."""
    target.wait_for(state='visible')
    for _ in range(180):
        if target.evaluate('(e) => e === document.activeElement'):
            style = target.evaluate('(e) => {const s=getComputedStyle(e);return {style:s.outlineStyle,width:parseFloat(s.outlineWidth)}}')
            assert style['style'] != 'none' and style['width'] >= 2, ('Missing focus indication', style)
            return
        page.keyboard.press('Tab')
    raise AssertionError('Keyboard target was not reachable: ' + str(target))


def activate(page, target):
    keyboard_to(page, target)
    page.keyboard.press('Enter')


def axe(page):
    page.add_script_tag(path=str(AXE))
    return page.evaluate('''async () => {
        const result = await axe.run(document);
        const compact = list => list.map(rule => ({id:rule.id,impact:rule.impact,
            nodes:rule.nodes.map(node=>({target:node.target,summary:node.failureSummary}))}));
        return {violations:compact(result.violations),incomplete:compact(result.incomplete)};
    }''')


def audit(args):
    assert AXE.is_file(), 'Install the pinned Web development dependencies before the audit.'
    results, checks, palette = [], [], {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.chrome)
        try:
            for width in (args.width,) if args.width else (390, 1440):
                page = browser.new_page(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
                unexpected = install(page, args.workspace_id)
                fixture_api = f'**/api/workspaces/{args.workspace_id}'
                for path in (f'/projects/{PROJECT}/sites', f'/goals/{GOAL}/missions', '/manual-tasks'):
                    page.route(fixture_api + path + '*', lambda route: route.fulfill(json={'items': [], 'next_cursor': None}))
                page.route(fixture_api + f'/goals/{GOAL}/progress', lambda route: route.fulfill(json=None))
                # Keep the original consultation evidence and add an explicit delegation/return.
                requests = [
                    {'id': 'fixture-advice', 'kind': 'consult', 'parent_id': None, 'state': 'returned',
                     'from_agent_id': AGENT, 'to_agent_id': SPECIALIST, 'response': 'Synthetic advice'},
                    {'id': 'fixture-delegation', 'kind': 'delegate', 'parent_id': None, 'state': 'returned',
                     'from_agent_id': AGENT, 'to_agent_id': SPECIALIST, 'response': None},
                    {'id': 'fixture-return', 'kind': 'report', 'parent_id': 'fixture-delegation', 'state': 'returned',
                     'from_agent_id': SPECIALIST, 'to_agent_id': AGENT, 'response': 'Synthetic child return'},
                ]
                for request in requests:
                    request.update({'mission_id': MISSION, 'purpose': 'Synthetic scoped collaboration',
                                    'expected_result': 'Explicit review remains required', 'hops': 1})
                page.route(f'**/api/workspaces/{args.workspace_id}/organization/collaborations',
                           lambda route: route.fulfill(json=requests))
                errors, writes = [], []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('request', lambda request: writes.append(request.url)
                        if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                root = f'{args.base_url.rstrip("/")}/workspaces/{args.workspace_id}/'

                for section in (() if args.interactions_only else sections()):
                    page.goto(root + section, wait_until='networkidle')
                    page.locator('.workspace-page-header h1, .workspace-header h1').wait_for()
                    if section == 'knowledge':
                        activate(page, page.locator('.knowledge-layout aside button').first)
                        page.locator('.knowledge-source-text').wait_for()
                    result = axe(page)
                    results.append({'width': width, 'section': section, **result})
                    print(json.dumps({'audit_width':width,'section':section,'violation_rules':[v['id'] for v in result['violations']]}), flush=True)

                # S1: understand the Overview, inspect a real record and find its decision.
                page.goto(root + 'overview', wait_until='networkidle')
                palette = measure_palette(page)
                activate(page, page.get_by_role('button', name='Structure', exact=True))
                activate(page, page.get_by_role('button', name='List', exact=True))
                profile = page.locator('.ux-map-agents button').first
                activate(page, profile)
                if width == 390:
                    dialog = page.get_by_role('dialog', name='Selected Agent details')
                    dialog.wait_for()
                    first = dialog.get_by_role('button', name='Close details')
                    keyboard_to(page, first)
                    page.keyboard.press('Shift+Tab')
                    assert dialog.evaluate('(e)=>e.contains(document.activeElement)'), 'Drawer leaked keyboard focus'
                    page.keyboard.press('Escape')
                    dialog.wait_for(state='hidden')
                    assert profile.evaluate('(e)=>e===document.activeElement'), 'Drawer did not restore trigger'
                else:
                    activate(page, page.get_by_role('button', name='Close details'))
                activate(page, page.locator('.overview-activity > summary'))
                activate(page, page.locator('.ux-dashboard-attention a').first)
                page.wait_for_url('**/missions/**')
                page.wait_for_function('document.activeElement.tagName === "H1"')

                # S2: profile to private Chat, with configuration distinct from readiness.
                page.goto(root + f'team/agents/{AGENT}', wait_until='networkidle')
                assert page.get_by_text('No model is assigned.', exact=True).is_visible()
                activate(page, page.get_by_role('link', name='Start a conversation', exact=True))
                page.wait_for_url(f'**/conversations/new/{AGENT}')
                page.wait_for_load_state('networkidle')
                title = page.get_by_role('textbox', name='Conversation title', exact=True)
                activate(page, page.get_by_role('button', name='Create conversation', exact=True))
                assert title.evaluate('(e)=>e===document.activeElement && e.validity.valueMissing'), \
                    'Required-field validation must identify and focus the invalid input without a write'
                keyboard_to(page, title)
                page.keyboard.insert_text('Conversation draft')
                activate(page, page.locator('.conversation-list button').first)
                composer = page.get_by_role('textbox', name='Your message', exact=True)
                keyboard_to(page, composer)
                page.keyboard.type('SKU-42 ')
                page.keyboard.insert_text('Test product')
                assert 'SKU-42' in composer.input_value()
                assert composer.get_attribute('dir') == 'auto'

                # S3: exact work and evidence through the inbox. No mutation is sent.
                page.goto(root + 'tasks', wait_until='networkidle')
                activate(page, page.locator('.work-inbox-list a').first)
                page.wait_for_url(f'**/missions/{MISSION}/tasks/{TASK}')
                activate(page, page.get_by_role('button', name='Relations', exact=True))
                activate(page, page.get_by_role('button', name='Evidence', exact=True))
                assert page.get_by_role('region', name='Task evidence and relationships').is_visible()
                decision = page.get_by_label('Decision for this exact evidence', exact=True)
                keyboard_to(page, decision)
                page.keyboard.press('ArrowDown')
                page.keyboard.press('Enter')
                assert decision.input_value() == 'accepted'
                feedback = page.get_by_role('textbox', name='Review note', exact=True)
                keyboard_to(page, feedback)
                page.keyboard.insert_text('Inspect evidence for SKU-42, unsent draft')
                assert feedback.get_attribute('dir') == 'auto'
                assert feedback.get_attribute('aria-describedby')
                code = page.locator('code[dir="ltr"]')
                if code.count():
                    assert code.first.evaluate('(e)=>getComputedStyle(e).direction') == 'ltr'

                # S4: recorded consultations differ from configured relationships.
                page.goto(root + 'team', wait_until='networkidle')
                activate(page, page.get_by_role('button', name='Recorded', exact=True))
                assert 'Advice request; the accountable Task owner does not change.' in page.locator('.ux-team-collaboration').inner_text()
                assert 'Delegated work needs an explicit child return and review.' in page.locator('.ux-team-collaboration').inner_text()
                activate(page, page.locator('.ux-team-collaboration summary').first)
                assert page.locator('.ux-team-collaboration details').first.get_attribute('open') is not None
                activate(page, page.locator('.ux-team-collaboration summary').last)
                assert page.get_by_text('Parent request:', exact=False).is_visible()
                activate(page, page.get_by_role('button', name='Configured', exact=True))

                # S5: inspect source version without starting a model or changing knowledge.
                page.goto(root + 'knowledge', wait_until='networkidle')
                activate(page, page.locator('.knowledge-layout aside button').first)
                revision = page.get_by_label('View revision')
                keyboard_to(page, revision)
                assert revision.input_value() == '1'
                assert page.locator('.knowledge-source-text').get_attribute('dir') == 'auto'
                assert page.locator('.knowledge-source-text code[dir="ltr"]').first.evaluate('(e)=>getComputedStyle(e).direction') == 'ltr'

                # Modal trap, dismissal, return focus and reduced-motion computed state.
                switcher = page.locator('.workspace-switcher-button').filter(visible=True)
                activate(page, switcher)
                modal = page.get_by_role('dialog', name='Switch workspace', exact=True)
                modal.wait_for()
                for _ in range(12):
                    page.keyboard.press('Tab')
                    assert modal.evaluate('(e)=>e.contains(document.activeElement)')
                page.keyboard.press('Escape')
                modal.wait_for(state='hidden')
                assert switcher.evaluate('(e)=>e===document.activeElement')
                assert page.evaluate('matchMedia("(prefers-reduced-motion:reduce)").matches')
                assert page.evaluate('''() => [...document.querySelectorAll('*')].filter(e=>e.checkVisibility())
                    .every(e=>getComputedStyle(e).animationDuration.split(',').every(d=>parseFloat(d)<=.00001))''')
                assert not unexpected and not writes and not errors, (unexpected, writes, errors)
                checks.append({'width': width, 'keyboard_journeys': 5, 'drawer_and_modal': 'pass',
                               'reduced_motion': 'pass', 'bidi': 'pass', 'writes': 0, 'pageerrors': 0})
                page.close()
        finally:
            browser.close()
    report = {'axe': results, 'interaction': checks, 'contrast_ratios': palette}
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2))
    violations = [item for item in results if item['violations']]
    print(json.dumps({'axe_views': len(results), 'violations': violations, 'interaction': checks,
                      'incomplete_rules': sorted({r['id'] for v in results for r in v['incomplete']})}))
    assert not violations, 'See local report for accessibility failures.'
    assert all(rule['id'] == 'color-contrast' for view in results for rule in view['incomplete']), \
        'Unreviewed manual checks remain; see local report.'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--interactions-only', action='store_true')
    parser.add_argument('--width', type=int, choices=[390, 1440])
    parser.add_argument('--report', default='.local/ux-audit/ux1-30/accessibility.json')
    audit(parser.parse_args())
