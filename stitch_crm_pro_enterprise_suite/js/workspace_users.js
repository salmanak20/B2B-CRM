import {apiGet,apiPost,apiPut} from './api.js';
import {getRoleDisplayName} from './rbac.js';
import {esc,heading,button,field,modal,table,empty,showError,toast,badge,date} from './ui.js';
// Account management for the single-workspace API, which has /users and /roles
// instead of the organization-scoped /team routes.
export async function startWorkspaceUsers(main){
  let roles,auth;try{[roles,auth]=await Promise.all([apiGet('/roles'),apiGet('/auth/config')]);}catch(error){showError(main,error);return;}
  async function load(){try{const [users,logs]=await Promise.all([apiGet('/users',{limit:100}),apiGet('/audit-logs/',{limit:100})]);main.innerHTML=heading('User Management','Manage real workspace accounts and review important changes.',button(auth.provider==='supabase'?'Invite User':'Add User','create',true))+`<section class="card">${table(['Name','Email','Role','Status','Actions'],users.map(u=>`<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${esc(getRoleDisplayName(u.role.name))}</td><td>${badge(u.is_active?'active':'inactive')}</td><td><button data-user-edit="${u.id}">Edit user</button></td></tr>`))}<p class="subtle card-body">Showing up to 100 accounts.</p></section><section class="card card-body section-gap"><h2>Audit log</h2>${logs.length?table(['Time','Actor','Action','Entity','Description'],logs.map(l=>`<tr><td>${date(l.timestamp)}</td><td>${esc(users.find(u=>u.id===l.user_id)?.name||'User #'+l.user_id)}</td><td>${esc(l.action)}</td><td>${esc(l.entity||'—')}</td><td>${esc(l.description||'—')}</td></tr>`)):empty('No audit entries','Important account and CRM changes appear here.')}</section>`;
    main.querySelector('[data-action=create]').onclick=()=>modal({id:'user-modal',title:auth.provider==='supabase'?'Invite User':'Add User',save:auth.provider==='supabase'?'Send Invitation':'Create User',body:field('name','Full Name','text','',{required:true})+field('email','Email','email','',{required:true})+field('role_id','Role','select',roles.find(r=>r.name==='sales_rep')?.id||'',{required:true,choices:roles.map(r=>[r.id,getRoleDisplayName(r.name)])})+(auth.provider==='legacy'?field('password','Initial Password','password','',{required:true,help:'Development only. At least 12 characters.',autocomplete:'new-password'}):'<p class="subtle">The identity provider will email a secure account setup link.</p>'),onSave:async values=>{await apiPost('/users',{...values,role_id:Number(values.role_id)});toast('User account created.');await load();}});
    main.querySelectorAll('[data-user-edit]').forEach(b=>b.onclick=()=>{const u=users.find(u=>u.id===Number(b.dataset.userEdit));modal({id:'user-modal',title:'Edit User',save:'Save User',body:field('name','Full Name','text',u.name,{required:true})+field('role_id','Role','select',u.role.id,{required:true,choices:roles.map(r=>[r.id,getRoleDisplayName(r.name)])})+field('is_active','Status','select',String(u.is_active),{choices:[['true','Active'],['false','Inactive']]}),onSave:async values=>{await apiPut('/users/'+u.id,{name:values.name,role_id:Number(values.role_id),is_active:values.is_active==='true'});toast('User access saved.');await load();}});});
    if(auth.provider==='supabase')main.querySelectorAll('[data-user-edit]').forEach(edit=>{
      const account=users.find(u=>u.id===Number(edit.dataset.userEdit));
      if(account.auth_linked||!account.is_active)return;
      const invite=document.createElement('button');invite.textContent='Set up sign-in';edit.before(invite);
      invite.onclick=()=>modal({id:'identity-modal',title:'Set up existing account',save:'Set up sign-in',
        body:`<p class="subtle">Send a setup invitation to ${esc(account.email)}, preserving this account’s role and customer ownership. If a verified Supabase Auth account already exists for this email, enter its user ID instead.</p>`+field('auth_user_id','Existing verified Auth user ID (optional)'),
        onSave:async values=>{await apiPost(`/users/${account.id}/invite`,values.auth_user_id?values:{});toast('Sign-in setup completed.');await load();}});
    });
  }catch(error){showError(main,error);}}
  await load();
}
