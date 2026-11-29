"""Real UI flow against Compose plus explicitly isolated browser-response fixtures."""

import asyncio
import os
from pathlib import Path
import re

from playwright.async_api import async_playwright, expect

WEB = os.environ.get("AGENTIC_COMPANY_WEB_URL", "http://127.0.0.1:5173")


async def task_ui_contracts(context, wid, mission, errors):
    """Read-only UI response fixtures; no real approval, Task execution or QA result."""
    page = await context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    tid = "11111111-1111-4111-8111-111111111111"
    dependent = "22222222-2222-4222-8222-222222222222"
    parent = "33333333-3333-4333-8333-333333333333"
    owner_id = "44444444-4444-4444-8444-444444444444"
    base = dict(workspace_id=wid, mission_id=mission["id"], plan_sha256="fixture", state="pending",
                readiness="owner_required", owner_agent_id=None, attempts=0, attempt_limit=3, version=1,
                prerequisite_ids=[], waiting_for_ids=[], waiting_for_delegated_child_ids=[],
                evidence_kind=None, evidence_ref_id=None, evidence_sha256=None, review_note=None,
                review_level=None, consultation_id=None, consultation_state=None, created_at=None,
                expected_result="UI CONTRACT FIXTURE — reviewable advice only, no actual work")
    tasks = [dict(base, id=tid, task_key="fixture-first", title="UI fixture: inspect release process"),
             dict(base, id=dependent, task_key="fixture-dependent", title="UI fixture: dependent recommendation",
                  prerequisite_ids=[tid], waiting_for_ids=[tid], readiness="waiting_for_dependencies"),
             dict(base, id=parent, task_key="fixture-parent", title="UI fixture: delegated review",
                  state="review_ready", readiness="review_ready", owner_agent_id=owner_id,
                  waiting_for_delegated_child_ids=[tid], evidence_sha256="fixture", review_note="UI fixture feedback")]
    agents = [dict(id=owner_id,workspace_id=wid,name="UI fixture researcher",role="Researcher",
                   capabilities=["research"],skills=[],model_profile=None,enabled=True,version=1)]
    checkouts, trees = [], []
    flags = {"tasks_error":False,"git_error":False}
    mutations = []
    page.on("request",lambda request: mutations.append(request.url) if request.method not in ["GET","HEAD","OPTIONS"] else None)

    async def mission_response(route):
        real = await route.fetch()
        items = await real.json()
        for item in items:
            if item["id"] == mission["id"]:
                item.update(state="approved",error_code=None,objective="UI CONTRACT FIXTURE — approved-state display only",
                            proposal={"summary":"Not a real model plan or approval", "steps":["Inspect UI fixture"],
                                      "acceptance_criteria":["The current prerequisite is visible"],"open_questions":[]})
        await route.fulfill(response=real,json=items)
    async def task_response(route):
        await route.fulfill(status=503 if flags["tasks_error"] else 200,json={"detail":"Task fixture unavailable"} if flags["tasks_error"] else tasks)
    async def agent_response(route):
        await route.fulfill(json=agents)
    async def checkout_response(route):
        await route.fulfill(status=503 if flags["git_error"] else 200,json={"detail":"Git fixture unavailable"} if flags["git_error"] else checkouts)
    async def tree_response(route):
        await route.fulfill(json=trees)
    async def collaboration_response(route):
        await route.fulfill(json=[])
    await page.route(f"**/api/workspaces/{wid}/missions",mission_response)
    await page.route(f"**/api/workspaces/{wid}/missions/{mission['id']}/tasks",task_response)
    await page.route(f"**/api/workspaces/{wid}/organization/agents",agent_response)
    await page.route(f"**/api/workspaces/{wid}/organization/collaborations",collaboration_response)
    await page.route(f"**/api/workspaces/{wid}/checkouts",checkout_response)
    await page.route(f"**/api/workspaces/{wid}/checkouts/*/worktrees",tree_response)
    detail = f"{WEB}/workspaces/{wid}/missions/{mission['id']}"
    await page.goto(detail,wait_until="networkidle")
    await expect(page.get_by_role("link",name="Open Task →",exact=True)).to_have_count(3)
    await expect(page.get_by_label("Assign fixture-first",exact=True)).to_have_count(0)
    await expect(page.get_by_text("Prepare a checkout for code work",exact=True)).to_be_visible()
    await expect(page.get_by_label("Patch file path",exact=True)).to_have_count(0)
    await page.locator(".mission-task-card").filter(has_text="UI fixture: inspect release process").get_by_role("link",name="Open Task →",exact=True).click()
    task_url = detail + "/tasks/" + tid
    await expect(page).to_have_url(task_url)
    await expect(page.get_by_label("Assign fixture-first",exact=True)).to_be_visible()
    await expect(page.get_by_text("Choose an owner",exact=True)).to_be_visible()
    await expect(page.get_by_text("Code change proposal",exact=True)).to_have_count(0)
    await page.reload(wait_until="networkidle")
    await expect(page.get_by_role("heading",name="UI fixture: inspect release process",exact=True)).to_be_visible()
    await page.go_back(wait_until="networkidle")
    await expect(page).to_have_url(detail)
    await page.go_forward(wait_until="networkidle")
    await expect(page).to_have_url(task_url)
    await page.goto(detail + "/tasks/" + dependent,wait_until="networkidle")
    await expect(page.get_by_text("Waiting for prerequisites",exact=True)).to_be_visible()
    await expect(page.get_by_role("button",name="Start Task",exact=True)).to_have_count(0)
    await page.get_by_role("link",name="UI fixture: inspect release process",exact=True).click()
    await expect(page).to_have_url(task_url)
    await page.goto(detail + "/tasks/" + parent,wait_until="networkidle")
    await expect(page.get_by_text("Waiting for delegated review",exact=True)).to_be_visible()
    await expect(page.get_by_role("button",name="Accept advice for dependent Tasks",exact=True)).to_be_disabled()
    await expect(page.get_by_text("UI fixture feedback",exact=True)).to_be_visible()
    await page.set_viewport_size({"width":390,"height":844})
    assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    task_heading = page.get_by_role("heading",name="UI fixture: delegated review",exact=True)
    assert (await task_heading.bounding_box())["y"] < 844, "Task identity must appear in the initial mobile viewport"
    await page.screenshot(path="artifacts/agentic-company-task-fixture.png",full_page=True)
    await page.goto(detail + "/tasks/55555555-5555-4555-8555-555555555555",wait_until="networkidle")
    await expect(page.get_by_role("heading",name="Task unavailable",exact=True)).to_be_visible()
    await expect(page.get_by_label("Assign fixture-first",exact=True)).to_have_count(0)
    tasks[0].update(owner_agent_id=owner_id,readiness="ready_to_start")
    agents[0]["enabled"] = False
    await page.goto(task_url,wait_until="networkidle")
    await expect(page.get_by_text("Owner unavailable",exact=True)).to_be_visible()
    await expect(page.get_by_role("button",name="Start Task",exact=True)).to_be_disabled()
    flags["tasks_error"] = True
    await page.reload(wait_until="networkidle")
    await expect(page.get_by_role("alert").filter(has_text="Task fixture unavailable")).to_be_visible()
    await expect(page.get_by_role("heading",name="Task unavailable",exact=True)).to_have_count(0)
    await expect(page.get_by_role("button",name="Create Tasks from approved Plan",exact=True)).to_have_count(0)
    flags["tasks_error"] = False
    await page.get_by_role("button",name="Refresh Tasks",exact=True).click()
    await expect(page.get_by_role("heading",name="UI fixture: inspect release process",exact=True)).to_be_visible()
    checkouts.append(dict(id="fixture-checkout",state="ready"))
    await page.goto(detail,wait_until="networkidle")
    await expect(page.get_by_text("Create an isolated worktree",exact=True)).to_be_visible()
    trees.append(dict(id="fixture-tree",state="running",task_label="UI fixture tree",branch="fixture-only"))
    await page.get_by_role("button",name="Refresh code options",exact=True).click()
    await expect(page.get_by_text("Worktree preparation pending",exact=True)).to_be_visible()
    trees[0]["state"] = "failed"
    await page.get_by_role("button",name="Refresh code options",exact=True).click()
    await expect(page.get_by_text("Worktree needs attention",exact=True)).to_be_visible()
    trees[0]["state"] = "ready"
    await page.get_by_role("button",name="Refresh code options",exact=True).click()
    await expect(page.get_by_text("Git worktree available",exact=True)).to_be_visible()
    await expect(page.get_by_label("Patch file path",exact=True)).to_be_visible()
    await expect(page.get_by_role("button",name="Ask Agent for a patch",exact=True)).to_be_disabled()
    flags["git_error"] = True
    await page.get_by_role("button",name="Refresh code options",exact=True).click()
    await expect(page.get_by_role("alert").filter(has_text="No readiness is assumed")).to_be_visible()
    await expect(page.get_by_label("Patch file path",exact=True)).to_have_count(0)
    flags["git_error"] = False
    await page.get_by_role("button",name="Refresh code options",exact=True).click()
    await expect(page.get_by_text("Git worktree available",exact=True)).to_be_visible()
    assert not mutations, "Read-only fixtures must never issue an approval, assignment, execution or QA mutation"
    await page.close()
    print("UI TASK RESPONSE FIXTURES PASS: scoped detail/history, owner/dependency/Child review, read errors, Git prerequisites and refresh; NO real Task execution or approval")


async def sampled_readability(page):
    checks=await page.evaluate(r"""() => {
      const rgb = s => {const a=s.match(/[\d.]+/g);return a?a.map(Number):null;};
      const lum = c => c.slice(0,3).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
      const results=[];
      for(const el of document.querySelectorAll('.access-status span,.setup-guide p,.setup-guide li,.mission-next p,.code-diff code,.view-heading,.sidebar-bottom p,footer')){
        if(!el.getClientRects().length)continue;
        const style=getComputedStyle(el),fg=rgb(style.color);let bg=null;
        for(let parent=el;parent;parent=parent.parentElement){const s=getComputedStyle(parent),c=rgb(s.backgroundColor);if(s.backgroundImage!=='none'){bg=null;break;}if(c&&(c.length<4||c[3]===1)){bg=c;break;}}
        if(!fg||!bg||fg.length===4&&fg[3]!==1)continue;
        const a=lum(fg),b=lum(bg),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05),size=parseFloat(style.fontSize),large=size>=24||size>=18.66&&parseInt(style.fontWeight)>=700;
        results.push({selector:el.tagName,ratio,required:large?3:4.5});
      }
      return results;
    }""")
    assert checks,'Readability sample must inspect visible text'
    assert all(c['ratio']+.001>=c['required'] for c in checks),checks
    print(f"Sampled rendered text contrast PASS: {len(checks)} checks, minimum {min(c['ratio'] for c in checks):.2f}:1 (not a full WCAG audit)")


async def ux_completion_contracts(context,wid,mission,errors):
    """Explicit UI response contracts; identity transport and model output are synthetic."""
    page=await context.new_page()
    page.on("pageerror",lambda error:errors.append(str(error)))
    detail=f"{WEB}/workspaces/{wid}/missions/{mission['id']}"
    mode={"mode":"oidc","role":"viewer","edit":False,"review":False,"manage":False}
    async def access(route):
        real=await route.fetch();data=await real.json();data.update(mode)
        await route.fulfill(response=real,json=data)
    async def proposed(route):
        real=await route.fetch();items=await real.json()
        for item in items:
            if item['id']==mission['id']:
                item.update(state='proposed',proposal={"summary":"UI CONTRACT FIXTURE — role display only", "steps":["Inspect the UI contract"],"acceptance_criteria":["No permission is inferred from a button"],"open_questions":[]})
        await route.fulfill(response=real,json=items)
    await page.route(f"**/api/workspaces/{wid}/capabilities",access)
    await page.route(f"**/api/workspaces/{wid}/missions",proposed)
    await page.goto(detail,wait_until='networkidle')
    await expect(page.get_by_role('button',name='Approve this plan',exact=True)).to_have_count(0)
    await expect(page.get_by_role('button',name='Start a mission',exact=False)).to_have_count(0)
    await expect(page.get_by_text('Read-only. Ask an administrator if you need to contribute.',exact=True)).to_be_visible()
    mode.update(role='editor',edit=True)
    await page.get_by_role('button',name='Refresh access',exact=True).click()
    await expect(page.get_by_role('button',name='Start a mission',exact=False)).to_be_visible()
    await expect(page.get_by_role('button',name='Approve this plan',exact=True)).to_have_count(0)
    mode.update(role='reviewer',edit=False,review=True)
    await page.get_by_role('button',name='Refresh access',exact=True).click()
    await expect(page.get_by_role('button',name='Approve this plan',exact=True)).to_be_visible()
    # No synthetic approval is clicked.
    await page.goto(f"{WEB}/workspaces/{wid}/reviews",wait_until='networkidle')
    await expect(page.get_by_role('heading',name='Decisions waiting for review',exact=True)).to_be_visible()
    await page.unroute(f"**/api/workspaces/{wid}/capabilities",access)
    await page.unroute(f"**/api/workspaces/{wid}/missions",proposed)
    await page.goto(f"{WEB}/workspaces/{wid}/settings",wait_until='networkidle')
    await expect(page.get_by_role('heading',name='Prepare for the work you need',exact=True)).to_be_visible()
    for width in [320,390,768,1360]:
        await page.set_viewport_size({'width':width,'height':900})
        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth'),f"Setup overflow at {width}"
    await page.set_viewport_size({'width':390,'height':844})
    await sampled_readability(page)
    await page.screenshot(path='artifacts/agentic-company-setup.png',full_page=True)
    await page.goto(f"{WEB}/workspaces/{wid}/missions/new",wait_until='networkidle')
    goal='UI CONTRACT FIXTURE — retain this unsaved goal through session recovery'
    await page.get_by_label('Mission objective',exact=True).fill(goal)
    attempts=[]
    async def expired(route):
        if route.request.method=='POST':
            attempts.append(1);await route.fulfill(status=401,json={'detail':'UI expiry fixture'})
        else:await route.continue_()
    await page.route(f"**/api/workspaces/{wid}/missions",expired)
    await page.get_by_role('button',name='Save goal and request plan',exact=True).click()
    await expect(page.get_by_role('dialog',name='Sign in again to continue',exact=True)).to_be_visible()
    # Native modal must keep keyboard focus within its controls.
    for _ in range(6):
        await page.keyboard.press('Tab')
        assert await page.evaluate("!!document.activeElement.closest('dialog')")
    for _ in range(4):
        await page.keyboard.press('Shift+Tab')
        assert await page.evaluate("!!document.activeElement.closest('dialog')")
    await page.get_by_role('button',name='I signed in — check session',exact=True).click()
    await expect(page.get_by_role('dialog')).not_to_be_visible()
    await expect(page.get_by_label('Mission objective',exact=True)).to_have_value(goal)
    await expect(page.get_by_role('alert').filter(has_text='Your session expired')).to_have_count(0)
    await expect(page.get_by_role('button',name='Save goal and request plan',exact=True)).to_be_visible()
    await asyncio.sleep(.2)
    assert len(attempts)==1,'No automatic mutation retry after session recovery'
    await page.unroute(f"**/api/workspaces/{wid}/missions",expired)
    # Render a read-only patch fixture; acceptance stays unchecked and is never submitted.
    async def approved(route):
        real=await route.fetch();items=await real.json()
        for item in items:
            if item['id']==mission['id']:
                item.update(state='approved',proposal={"summary":"UI CONTRACT FIXTURE — code comparison only", "steps":["Inspect exact lines"],"acceptance_criteria":["No change applied"],"open_questions":[]})
        await route.fulfill(response=real,json=items)
    patch={'id':'fixture-patch','mission_id':mission['id'],'workspace_id':wid,'worktree_id':'fixture-tree','file_path':'example.py','state':'proposed','phase':'model','error_code':None,'attempts':1,'preimage_sha256':'a'*64,'proposed_sha256':'b'*64,'original':'first\nold value\nlast\n','replacement':'first\nnew value\nlast\n','rationale':'UI CONTRACT FIXTURE — no model result','suggested_tests':['Not run']}
    async def patch_response(route):await route.fulfill(json=patch)
    await page.route(f"**/api/workspaces/{wid}/missions",approved)
    await page.route(f"**/api/workspaces/{wid}/missions/{mission['id']}/patch-draft",patch_response)
    await page.goto(detail,wait_until='networkidle')
    await expect(page.get_by_role('region',name='Scrollable code changes',exact=True)).to_be_visible()
    await expect(page.locator('.code-diff .add')).to_have_count(1)
    await expect(page.locator('.code-diff .remove')).to_have_count(1)
    acceptance=page.get_by_label('I reviewed the original and proposed code and explicitly approve this file edit.',exact=True)
    await expect(acceptance).not_to_be_checked()
    await acceptance.check()
    patch['proposed_sha256']='c'*64
    await page.get_by_role('button',name='Refresh code options',exact=True).click()
    await expect(acceptance).not_to_be_checked()
    for width in [320,390,768,1360]:
        await page.set_viewport_size({'width':width,'height':900})
        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth'),f"Diff overflow at {width}"
    await page.set_viewport_size({'width':1360,'height':900})
    await sampled_readability(page)
    await page.screenshot(path='artifacts/agentic-company-review-fixture.png',full_page=True)
    # Keyboard navigation exposes the skip link and a visible focus indicator.
    await page.goto(WEB,wait_until='networkidle')
    await page.keyboard.press('Tab')
    await expect(page.get_by_role('link',name='Skip to content',exact=True)).to_be_focused()
    await page.keyboard.press('Enter')
    assert await page.evaluate("document.activeElement.id==='main-content'")
    await page.close()
    print('UX RESPONSE CONTRACTS PASS: role-specific actions, native modal focus/draft recovery without retry, exact diff/reset, keyboard skip and responsive setup/diff; NO live IdP or model/patch approval claimed')


async def main():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1360, "height": 900})
        page = await context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        await page.goto(WEB, wait_until="networkidle")
        await page.get_by_role("button", name="Software Studio", exact=False).click()
        await page.get_by_label("Workspace name").fill("Browser Acceptance Workspace")
        await page.get_by_label("Description", exact=False).fill("Created through Chromium")
        await page.get_by_role("button", name="Create workspace →").click()
        await expect(page.get_by_role("heading", name="Browser Acceptance Workspace", exact=True)).to_be_visible()
        await expect(page).to_have_url(re.compile(r"/workspaces/[^/]+/overview$"))
        wid = page.url.split("/workspaces/")[1].split("/")[0]
        start = page.get_by_role("button", name="Start a mission", exact=False)
        assert (await start.bounding_box())["y"] < 900
        await start.click()
        await expect(page).to_have_url(re.compile(r"/missions/new$"))
        await page.locator("summary").filter(has_text="Goal context").click()
        await page.get_by_role("button", name="Team", exact=True).click()
        objective = "Investigate the team's release process and propose a bounded plan"
        await page.get_by_label("Mission objective", exact=True).fill(objective)
        async with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/missions") and r.status == 201) as created:
            await page.get_by_role("button", name="Save goal and request plan").click()
        mission = await (await created.value).json()
        detail = f"{WEB}/workspaces/{wid}/missions/{mission['id']}"
        await expect(page).to_have_url(detail)
        await expect(page.get_by_text(objective, exact=True)).to_be_visible()
        await expect(page.get_by_label("Mission objective", exact=True)).to_have_count(0)
        await page.reload(wait_until="networkidle")
        await expect(page).to_have_url(detail)
        await expect(page.get_by_text(objective, exact=True)).to_be_visible()
        await page.get_by_role("link", name="Team", exact=True).click()
        await expect(page.get_by_role("heading", name="AI Teams & Collaboration")).to_be_visible()
        await page.go_back(wait_until="networkidle")
        await expect(page).to_have_url(detail)
        await page.go_forward(wait_until="networkidle")
        await expect(page).to_have_url(re.compile(r"/team$"))
        await page.go_back(wait_until="networkidle")

        # Real API fixture workspace: no model call or completed-work status is invented.
        response = await context.request.post(WEB + "/api/workspaces", data={"name":"Mobile Research Workspace", "blueprint_id":"focused-mission"})
        assert response.status == 201
        other = await response.json()
        await page.reload(wait_until="networkidle")
        await page.set_viewport_size({"width":390,"height":844})
        picker = page.get_by_role("combobox", name="Switch workspace")
        await expect(picker).to_be_visible()
        await picker.select_option(other["id"])
        await expect(page.get_by_role("heading", name=other["name"], exact=True)).to_be_visible()
        await expect(page.get_by_text(objective, exact=True)).to_have_count(0)
        await picker.select_option(wid)
        await expect(page.get_by_role("heading", name="Browser Acceptance Workspace", exact=True)).to_be_visible()
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        await picker.select_option("")
        await page.locator(".workspace-directory-card").filter(has_text="Browser Acceptance Workspace").click()
        Path("artifacts").mkdir(exist_ok=True)
        await page.screenshot(path="artifacts/agentic-company-workspace-mobile.png", full_page=True)
        await page.set_viewport_size({"width":1360,"height":900})
        await page.goto(detail, wait_until="networkidle")
        await page.screenshot(path="artifacts/agentic-company-workspace.png", full_page=True)
        await page.goto(f"{WEB}/workspaces/{other['id']}/missions/{mission['id']}",wait_until="networkidle")
        await expect(page.get_by_role("heading",name="Mission unavailable")).to_be_visible()
        await expect(page.get_by_text(objective,exact=True)).to_have_count(0)
        await page.goto(WEB + "/unknown",wait_until="networkidle")
        await expect(page.get_by_role("heading",name="Page not found")).to_be_visible()

        # Contract fixture: renders an open question but never approves a fabricated plan.
        fixture_page = await context.new_page()
        fixture_page.on("pageerror",lambda error:errors.append(str(error)))
        async def proposed(route):
            real = await route.fetch()
            items = await real.json()
            for item in items:
                if item["id"] == mission["id"]:
                    item.update(state="proposed",error_code=None,proposal={"summary":"UI CONTRACT FIXTURE — proposed plan, not real model output", "steps":["Inspect the acceptance fixture"], "acceptance_criteria":["The question is visible"], "open_questions":["Which environment should be inspected?"]})
            await route.fulfill(response=real,json=items)
        await fixture_page.route(f"**/api/workspaces/{wid}/missions",proposed)
        await fixture_page.goto(detail,wait_until="networkidle")
        await expect(fixture_page.get_by_text("Which environment should be inspected?",exact=True)).to_be_visible()
        await expect(fixture_page.get_by_role("button",name="Approve this plan",exact=True)).to_be_visible()
        await expect(fixture_page.get_by_role("button",name="Save goal and request plan")).to_have_count(0)
        await fixture_page.close()

        # Delayed stale GET must not overwrite a newly saved/queued mission.
        race = await context.new_page()
        race.on("pageerror",lambda error:errors.append(str(error)))
        release = asyncio.Event()
        pending=[]
        async def stale(route):
            if route.request.method != "GET":
                await route.continue_();return
            pending.append(route)
            await release.wait()
            await route.fulfill(status=200,content_type="application/json",body="[]")
        await race.route(f"**/api/workspaces/{other['id']}/missions",stale)
        await race.goto(f"{WEB}/workspaces/{other['id']}/missions/new",wait_until="domcontentloaded")
        await race.get_by_label("Mission objective",exact=True).fill("Check that a delayed empty list cannot lose a saved mission")
        await race.get_by_role("button",name="Save goal and request plan").click()
        await expect(race).to_have_url(re.compile(r"/missions/(?!new)[^/]+$"))
        release.set()
        await asyncio.sleep(.3)
        await expect(race.get_by_text("Check that a delayed empty list cannot lose a saved mission",exact=True)).to_be_visible()
        assert pending, "The stale-request fixture must exercise at least one delayed GET"
        await race.close()

        # Leaving a workspace during an in-flight request must not navigate back on completion.
        switch = await context.new_page()
        switch.on("pageerror",lambda error:errors.append(str(error)))
        await switch.set_viewport_size({"width":390,"height":844})
        planned = asyncio.Event()
        finish_plan = asyncio.Event()
        async def delayed_plan(route):
            response = await route.fetch()
            planned.set()
            await finish_plan.wait()
            await route.fulfill(response=response)
        await switch.route(f"**/api/workspaces/{other['id']}/missions/*/plan",delayed_plan)
        await switch.goto(f"{WEB}/workspaces/{other['id']}/missions/new",wait_until="networkidle")
        await switch.get_by_label("Mission objective",exact=True).fill("Keep the selected workspace when a previous plan request finishes")
        await switch.get_by_role("button",name="Save goal and request plan").click()
        await asyncio.wait_for(planned.wait(),timeout=20)
        await switch.get_by_role("combobox",name="Switch workspace").select_option(wid)
        await expect(switch.get_by_role("heading",name="Browser Acceptance Workspace",exact=True)).to_be_visible()
        finish_plan.set()
        await asyncio.sleep(.3)
        await expect(switch).to_have_url(f"{WEB}/workspaces/{wid}/overview")
        await switch.close()
        await task_ui_contracts(context,wid,mission,errors)
        await ux_completion_contracts(context,wid,mission,errors)
        assert not errors,errors
        await browser.close()
        print("Chromium real stack PASS: single goal -> persisted detail URL -> reload/Back/Forward -> mobile workspace switch; wrong-workspace detail rejected")
        print("UI response fixtures PASS: open questions and stale initial GET; no live model or real proposed-plan approval claimed")


if __name__ == "__main__":
    asyncio.run(main())
