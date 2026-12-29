import {test,expect} from '@playwright/test';
import {authenticate,email,loginUI} from '../fixtures/live-api.js';

const submit=page=>page.locator('#login-form [type=submit]');
const banner=page=>page.locator('#login-error-banner');
async function fill(page,address,password){await page.goto('/login');await page.getByLabel(/^Email/).fill(address);await page.getByLabel(/^Password/).fill(password);}

for(const [role,name,link] of [['admin','Administrator','Manage users'],['sales_manager','Sales Manager','Team performance'],['sales_rep','Sales Representative','My leads'],['viewer','Viewer','Reports']]){
  test(`${name} signs in to the ${name} Dashboard`,async({page})=>{
    await loginUI(page,role);
    await expect(page.getByRole('heading',{level:1})).toHaveText(name+' Dashboard');
    await expect(page.locator('main').getByRole('link',{name:link,exact:true})).toBeVisible();
    await expect(page.getByRole('navigation').getByRole('link',{name:'User Management'})).toHaveCount(role==='admin'?1:0);
    // Typing an address cannot widen access: the page explains and the API refuses.
    if(role!=='admin'){await page.goto('/users');await expect(page.getByRole('alert')).toContainText('Administrator access');expect((await page.request.get('/api/v1/users')).status()).toBe(403);}
    if(role==='sales_rep'||role==='viewer'){await page.goto('/team');await expect(page.getByRole('alert')).toContainText('Sales Manager or Administrator');}
  });
}
test('unknown email gets the same message as a wrong password',async({page})=>{await fill(page,'nobody@qa.example.com','incorrect-password');await submit(page).click();await expect(banner(page)).toHaveText('Incorrect email or password');});
test('repeated clicks send one sign-in request',async({page})=>{
  let requests=0;await page.route('**/api/v1/auth/login*',async route=>{requests++;await new Promise(r=>setTimeout(r,600));await route.continue();});
  await fill(page,email(),process.env.E2E_PASSWORD);
  await page.evaluate(()=>{const form=document.getElementById('login-form');for(let i=0;i<4;i++)form.requestSubmit();});
  await expect(submit(page)).toBeDisabled();await expect(submit(page)).toHaveText('Signing in…');
  await expect(page).toHaveURL(/\/dashboard$/);expect(requests).toBe(1);
});
test('network failure and unavailable server are explained and can be retried',async({page})=>{
  await fill(page,email(),process.env.E2E_PASSWORD);
  await page.route('**/api/v1/auth/login*',route=>route.abort());await submit(page).click();
  await expect(banner(page)).toContainText('Unable to reach the server');await expect(submit(page)).toBeEnabled();
  await page.unroute('**/api/v1/auth/login*');await page.route('**/api/v1/auth/login*',route=>route.fulfill({status:502,contentType:'text/html',body:'<h1>Bad gateway</h1>'}));
  await submit(page).click();await expect(banner(page)).toContainText('temporarily unavailable');
  await page.unroute('**/api/v1/auth/login*');await submit(page).click();await expect(page).toHaveURL(/\/dashboard$/);
});
test('an ended session is explained but a first visit is not',async({page,context})=>{
  await page.goto('/leads');await expect(page).toHaveURL(/\/login$/);await expect(banner(page)).toBeHidden();
  await authenticate(page);const cookie=(await context.cookies()).find(c=>c.name==='crm_session');
  await context.addCookies([{...cookie,value:'no-longer-valid'}]);
  await page.goto('/leads');await expect(page).toHaveURL(/\/login\?expired=1$/);await expect(banner(page)).toContainText('session expired');
});
test('Back after signing out does not show the dashboard',async({page})=>{await loginUI(page);await page.getByRole('button',{name:'Sign out',exact:true}).click();await expect(page).toHaveURL(/\/login$/);await page.goBack();await expect(page).toHaveURL(/\/login/);await expect(page.locator('[data-kpi]')).toHaveCount(0);});
