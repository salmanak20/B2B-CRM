import {test,expect} from '@playwright/test';

// Mirrors the deployed single-workspace API (hotfix/desktop-cors-production):
// it has no /auth/platform-access, /auth/invitations, /auth/organizations,
// /auth/onboarding or /auth/platform/* routes, so those return FastAPI's 404.
const API='https://b2-b-crm.vercel.app/api/v1';
const userWithRole=role=>({id:1,name:'Test Person',email:'person@example.com',role:{id:1,name:role,description:null},is_active:true,created_at:'2026-01-01T00:00:00Z',preferences:{},auth_linked:true});

async function productionApi(page,{role='sales_rep',signedIn=false,overrides={},blocked=[]}={}){
  const state={signedIn,calls:[]},user=userWithRole(role);
  await page.route(`${API}/**`,async route=>{
    const request=route.request(),path=new URL(request.url()).pathname.replace('/api/v1',''),key=`${request.method()} ${path}`;
    const headers={'access-control-allow-origin':new URL(page.url()).origin,'access-control-allow-credentials':'true','access-control-allow-methods':'GET,POST,PUT,PATCH,DELETE','access-control-allow-headers':'content-type'};
    const reply=(status,json)=>route.fulfill({status,headers,json});
    if(request.method()==='OPTIONS')return route.fulfill({status:204,headers});
    state.calls.push(key);
    // The host answers /path/ with a redirect that has no CORS headers, which the browser blocks.
    if(path.endsWith('/')||blocked.includes(path))return route.abort();
    if(overrides[key])return reply(...overrides[key]);
    if(key==='GET /auth/config')return reply(200,{provider:'supabase',recovery_available:true,session_hours:8,remember_days:30,sso_available:false});
    if(key==='POST /auth/login'){
      if(new URLSearchParams(request.postData()).get('password')!=='correct-password')return reply(401,{detail:'Incorrect email or password'});
      state.signedIn=true;
      return reply(200,{user,token_type:'cookie',expires_in:28800});
    }
    if(key==='GET /auth/me')return state.signedIn?reply(200,user):reply(401,{detail:'Not authenticated'});
    if(key==='GET /workspace')return reply(200,{name:'Live Workspace',currency:'USD',timezone:'UTC'});
    if(state.signedIn&&role==='admin'){
      if(key==='GET /roles')return reply(200,[{id:1,name:'admin'},{id:3,name:'sales_rep'}]);
      if(key==='GET /users')return reply(200,[user]);
      if(key==='GET /audit-logs')return reply(200,[]);
      if(key==='POST /users'){state.invited=request.postDataJSON();return reply(200,{...user,id:2});}
    }
    if(key==='GET /notifications')return reply(200,[]);
    return reply(404,{detail:'Not Found'});
  });
  return state;
}

async function signIn(page,password='correct-password'){
  await page.getByLabel('Email').fill('person@example.com');
  await page.getByRole('textbox',{name:'Password'}).fill(password);
  await page.getByRole('button',{name:'Sign In',exact:true}).click();
}

for(const role of ['admin','sales_rep']){
  test(`${role} signs in to the production API and reaches the dashboard`,async({page})=>{
    const api=await productionApi(page,{role});
    await page.goto('/login.html');
    await expect.poll(()=>api.calls).toContain('GET /auth/me');
    await expect(page.locator('#login-error-banner')).toBeHidden();
    await signIn(page);
    await expect(page).toHaveURL(/\/dashboard\.html$/);
    await expect(page.locator('[data-user-name]')).toHaveText('Test Person');
    await expect(page.getByRole('link',{name:'User Management'})).toHaveCount(role==='admin'?1:0);
  });
}

test('an existing production session skips the login form',async({page})=>{
  await productionApi(page,{signedIn:true});
  await page.goto('/login.html');
  await expect(page).toHaveURL(/\/dashboard\.html$/);
});

test('a wrong password stays on the login screen with the server message',async({page})=>{
  await productionApi(page);
  await page.goto('/login.html');
  await signIn(page,'wrong-password');
  await expect(page.locator('#login-error-banner')).toContainText('Incorrect email or password');
  await expect(page).toHaveURL(/\/login\.html$/);
});

test('only a missing route falls back; other failures are still reported',async({page})=>{
  const api=await productionApi(page,{signedIn:true,overrides:{'GET /auth/platform-access':[503,{detail:'Database is unavailable'}]}});
  await page.goto('/login.html');
  await expect(page.locator('#login-error-banner')).toContainText('Database is unavailable');
  expect(api.calls).not.toContain('GET /auth/me');
});

test('Super Admin sign-in explains that the production API does not offer it',async({page})=>{
  await productionApi(page,{role:'admin'});
  await page.goto('/platform-admin/login.html');
  await page.getByLabel('Email').fill('person@example.com');
  await page.getByLabel('Password').fill('correct-password');
  await page.getByRole('button',{name:'Continue securely'}).click();
  await expect(page.locator('#admin-login-error')).toContainText('not available on this server');
});

test('User Management lists and invites people through the production API',async({page})=>{
  const api=await productionApi(page,{role:'admin',signedIn:true});
  await page.goto('/users.html');
  await expect(page.getByRole('cell',{name:'person@example.com'})).toBeVisible();
  await page.getByRole('button',{name:'Invite User'}).click();
  const dialog=page.getByRole('dialog');
  await dialog.getByLabel('Full Name').fill('New Person');
  await dialog.getByLabel('Email').fill('new@example.com');
  await dialog.getByRole('button',{name:'Send Invitation'}).click();
  await expect.poll(()=>api.invited).toMatchObject({name:'New Person',email:'new@example.com',role_id:3});
  expect(api.calls.filter(call=>call.includes('/team/'))).toEqual([]);
});

test('Subscription is hidden and explained when the production API has no plans',async({page})=>{
  const api=await productionApi(page,{role:'admin',signedIn:true});
  await page.goto('/subscription.html');
  await expect(page.getByText('does not use subscription plans')).toBeVisible();
  await expect(page.getByRole('link',{name:'Subscription'})).toHaveCount(0);
  expect(api.calls.filter(call=>/subscription|organizations/.test(call))).toEqual([]);
});

test('accounts stay manageable while notifications and the audit log are unreachable',async({page})=>{
  await productionApi(page,{role:'admin',signedIn:true,blocked:['/notifications','/audit-logs']});
  await page.goto('/users.html');
  await expect(page.getByRole('cell',{name:'person@example.com'})).toBeVisible();
  await expect(page.getByText('Audit log unavailable')).toBeVisible();
  await expect(page.locator('.desktop-connection-status')).not.toHaveClass(/visible/);
});
for(const path of ['/notifications','/search'])test(`${path} is requested without a trailing slash`,async({page})=>{
  const api=await productionApi(page,{role:'admin',signedIn:true,overrides:{'GET /search':[200,{}]}});
  await page.goto('/notifications.html');
  if(path==='/search')await page.getByRole('searchbox').fill('acme');
  await expect.poll(()=>api.calls).toContain('GET '+path);
  await expect(page.locator('.desktop-connection-status')).not.toHaveClass(/visible/);
});
