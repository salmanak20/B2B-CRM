import {readFileSync} from 'node:fs';
import {test,expect} from '@playwright/test';
import {productionApi} from '../fixtures/production-api.js';

const API='https://b2-b-crm.vercel.app/api/v1';
const page1=items=>[200,{items,total:items.length,page:1,page_size:100,pages:1}];
const banner=page=>page.locator('.desktop-connection-status');
const open=async(page,path,overrides={},options={})=>{const api=await productionApi(page,{role:'admin',signedIn:true,overrides,...options});await page.goto(path);return api;};
const lead={id:7,title:'Website enquiry',status:'new',source:'website',estimated_value:500,lead_score:0,company_id:4,contact_id:9,company:{id:4,name:'Acme Ltd'},contact:{id:9,name:'Ayesha Khan'},owner:{id:1,name:'Test Person'},created_at:'2026-01-01T00:00:00Z'};
const reports={
  'GET /dashboard/summary':[200,{total_leads:12}],
  'GET /dashboard/sales-performance':[200,{total_deals:0,won_deals:0,lost_deals:0,won_revenue:0,average_deal_value:0,win_rate:0}],
  'GET /dashboard/lead-analytics':[200,{by_source:[],by_status:[],conversion_rate:0}],
  'GET /dashboard/pipeline-analytics':[200,{value_by_stage:[],total_pipeline_value:0,weighted_pipeline_value:0}],
  'GET /dashboard/revenue-trend':[200,{data:[]}],
  'GET /dashboard/activity-summary':[200,{pending_tasks:0,completed_tasks:0,overdue_tasks:0,activities_by_type:[]}],
  'GET /dashboard/team-performance':[200,{users:[]}],
  'GET /activities':page1([]),
};

for(const [path,name,title] of [['/dashboard.html','Dashboard','Analytics Overview'],['/analytics.html','Analytics','Analytics Overview'],['/reports.html','Reports','Sales reports'],['/team.html','Team','Team performance']]){
  test(`${name} opens its own screen`,async({page})=>{
    await open(page,path,reports);
    await expect(page.getByRole('heading',{level:1})).toHaveText(title);
    await expect(page.locator('.breadcrumb')).toHaveText(`Workspace / ${name}`);
    await expect(page.locator('nav [aria-current=page]')).toHaveText(name);
  });
}

test('a slow report does not hold back the other dashboard cards',async({page})=>{
  await productionApi(page,{role:'admin',signedIn:true,overrides:reports});
  await page.route(`${API}/dashboard/team-performance`,()=>{});
  await page.goto('/dashboard.html');
  await expect(page.locator('[data-kpi=total_leads]')).toHaveText('12');
  await expect(page.getByText('No recent activities')).toBeVisible();
  await expect(page.locator('[data-section=team-performance]')).toContainText('Loading');
});

test('the hidden connection banner cannot be reached with the keyboard',async({page})=>{
  await open(page,'/leads.html',{'GET /leads':page1([])});
  await expect(page.getByText('No leads found')).toBeVisible();
  await expect(banner(page).getByRole('button',{includeHidden:true})).toBeHidden();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link',{name:'Skip to content'})).toBeFocused();
});

test('the connection banner leaves the search box free and clears once the server answers',async({page})=>{
  await open(page,'/leads.html',{'GET /leads':page1([])});
  await expect(page.getByText('No leads found')).toBeVisible();
  await page.route(`${API}/leads?*`,route=>route.abort());
  await page.locator('#search-leads').fill('acme');
  await expect(banner(page)).toBeVisible();
  await expect(banner(page)).toHaveCSS('opacity','1');
  const [alert,search]=[await banner(page).boundingBox(),await page.getByRole('searchbox',{name:'Search CRM records'}).boundingBox()];
  expect(alert.y).toBeGreaterThan(search.y+search.height);
  await page.unroute(`${API}/leads?*`);
  await page.locator('[data-retry]').click();
  await expect(page.getByText('No leads found')).toBeVisible();
  await expect(banner(page)).toBeHidden();
});

test('record details show linked names instead of database ids',async({page})=>{
  await open(page,'/leads.html?id=7',{'GET /leads/7':[200,lead],'GET /records/leads/7/related':[200,{}],'GET /activities':page1([]),'GET /attachments/config':[200,{available:false}],'GET /records/leads/7/attachments':[200,[]]});
  const fields=page.locator('.details .fields');
  await expect(fields.getByRole('link',{name:'Acme Ltd'})).toHaveAttribute('href','/companies?id=4');
  await expect(fields.getByRole('link',{name:'Ayesha Khan'})).toHaveAttribute('href','/contacts?id=9');
});

test('a task links to its records even though the API sends only their ids',async({page})=>{
  await open(page,'/tasks.html?id=3',{'GET /tasks/3':[200,{id:3,title:'Call back',priority:'high',status:'pending',company_id:4,owner:{id:1,name:'Test Person'},created_at:'2026-01-01T00:00:00Z'}]});
  await expect(page.locator('.details .fields').getByRole('link',{name:'View company'})).toHaveAttribute('href','/companies?id=4');
});

test('table buttons, badges and words are not split up at the smallest window size',async({page})=>{
  await page.setViewportSize({width:900,height:640});
  await open(page,'/leads.html',{'GET /leads':page1([{...lead,status:'unqualified'}])});
  for(const target of [page.getByRole('button',{name:'Delete'}),page.locator('.data-table .badge'),page.getByRole('cell',{name:'website',exact:true})])
    expect(await target.evaluate(element=>{const range=document.createRange();range.selectNodeContents(element);return new Set([...range.getClientRects()].map(r=>Math.round(r.top))).size;})).toBe(1);
  // The table may scroll sideways instead, so the keyboard must be able to reach it.
  await expect(page.getByRole('group',{name:/scrolls sideways/})).toHaveAttribute('tabindex','0');
});

test('account actions are spaced apart',async({page})=>{
  await open(page,'/users.html',{'GET /users':[200,[{id:2,name:'Rep',email:'rep@example.com',role:{id:3,name:'sales_rep'},is_active:true,auth_linked:false}]]});
  const [setup,edit]=[await page.getByRole('button',{name:'Set up sign-in'}).boundingBox(),await page.getByRole('button',{name:'Edit user'}).boundingBox()];
  expect(edit.x-(setup.x+setup.width)).toBeGreaterThanOrEqual(8);
});

test('the calendar puts each date under its weekday',async({page})=>{
  await page.clock.setFixedTime(new Date('2026-12-15T12:00:00Z'));
  await open(page,'/calendar.html',{'GET /tasks':page1([])});
  await expect(page.locator('.calendar-weekday')).toHaveText(['Sun','Mon','Tue','Wed','Thu','Fri','Sat']);
  const x=async locator=>(await locator.boundingBox()).x;
  // 1 December 2026 is a Tuesday.
  expect(await x(page.locator('.calendar-day').first())).toBe(await x(page.locator('.calendar-weekday').nth(2)));
});

test('a deal can be dragged to another stage',async({page})=>{
  const deal={id:5,title:'Annual plan',value:100,status:'open',company:null};let moved;
  await productionApi(page,{role:'admin',signedIn:true,overrides:{'GET /pipelines':page1([{id:1,name:'Sales'}])}});
  const cors={'access-control-allow-origin':'http://127.0.0.1:4175','access-control-allow-credentials':'true','access-control-allow-methods':'PATCH','access-control-allow-headers':'content-type'};
  await page.route(`${API}/pipelines/1/board`,route=>route.fulfill({headers:cors,json:{stages:[{id:1,name:'New',deals:moved?[]:[deal]},{id:2,name:'Qualified',deals:moved?[deal]:[]}]}}));
  await page.route(`${API}/deals/5/stage`,route=>{if(route.request().method()==='PATCH')moved=route.request().postDataJSON();return route.fulfill({headers:cors,json:{}});});
  await page.goto('/deals.html');
  await expect(page.locator('.stage').first()).toContainText('1 opportunity');
  await page.locator('.kanban-card').dragTo(page.locator('.kanban-cards-dropzone').nth(1));
  await expect.poll(()=>moved).toEqual({stage_id:2});
  await expect(page.locator('.stage').nth(1)).toContainText('Annual plan');
});

test('the Windows window leaves drag and drop to the page',()=>{
  // Tauri otherwise replaces WebView2's drop handler, and dragging deals does nothing on Windows.
  const config=JSON.parse(readFileSync(new URL('../../src-tauri/tauri.conf.json',import.meta.url),'utf8'));
  expect(config.app.windows.map(window=>window.dragDropEnabled)).toEqual([false]);
});

test('the menu and page frame show at once while the server is still answering',async({page})=>{
  await productionApi(page,{role:'admin',signedIn:true,overrides:{'GET /leads':page1([])}});
  let answer;const held=new Promise(resolve=>{answer=resolve;});
  await page.route(`${API}/auth/me`,async route=>{await held;await route.fallback();});
  await page.goto('/leads.html');
  const nav=page.getByRole('navigation',{name:'Primary navigation'});
  await expect(nav.locator('[aria-current=page]')).toHaveText('Leads');
  await expect(page.getByText('Loading CRM Pro')).toHaveCount(0);
  // Admin entries wait for the server on the first screen.
  await expect(nav.getByText('User Management')).toHaveCount(0);
  answer();
  await expect(nav.getByText('User Management')).toBeVisible();
  await expect(page.locator('[data-user-name]')).toHaveText('Test Person');
  await expect(page.getByText('No leads found')).toBeVisible();
  // The next screen keeps the same menu without waiting, and no personal details are stored for it.
  expect(await page.evaluate(()=>Object.values(sessionStorage).join(' '))).not.toMatch(/Test Person|person@example/);
  await page.route(`${API}/auth/me`,()=>{});
  await page.goto('/leads.html');
  await expect(nav.getByText('User Management')).toBeVisible();
  await expect(page.locator('[data-workspace-name]')).toHaveText('Live Workspace');
});

test('an unreachable server leaves the menu in place and says what is wrong',async({page})=>{
  await open(page,'/leads.html',{},{blocked:['/auth/me']});
  await expect(page.getByRole('main').getByRole('alert')).toContainText('Unable to reach the server');
  await expect(page.getByRole('link',{name:'Contacts'})).toBeVisible();
});

test('the remembered menu is dropped on sign-out',async({page})=>{
  await open(page,'/leads.html',{'GET /leads':page1([]),'POST /auth/logout':[200,{}]});
  await expect(page.getByText('User Management')).toBeVisible();
  await page.getByRole('button',{name:'Sign out'}).click();
  await expect(page.getByRole('heading',{name:'Welcome back'})).toBeVisible();
  expect(await page.evaluate(()=>sessionStorage.getItem('crm_frame'))).toBeNull();
});
