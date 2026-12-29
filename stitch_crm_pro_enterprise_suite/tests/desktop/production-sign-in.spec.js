import {test,expect} from '@playwright/test';
import {productionApi} from '../fixtures/production-api.js';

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
