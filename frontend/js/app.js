import {initWorkspaceSwitcher} from './workspace_switcher.js';
import {FRAME_KEY,checkAuth,logout} from './auth.js';
import {apiGet,apiPost} from './api.js';
import {esc,icon,toast,showError,setDisplayTimezone} from './ui.js';
import {isAdmin,isManagerOrAdmin,isSingleWorkspace,getRoleDisplayName} from './rbac.js';
import {initGlobalSearch} from './search.js';
export let workspace={currency:'USD',timezone:'UTC',name:'CRM Pro'};
const NAV=[['Dashboard','/dashboard','grid'],['Leads','/leads','chart'],['Contacts','/contacts','users'],['Companies','/companies','company'],['Deals','/deals','deal'],['Tasks','/tasks','task'],['Calendar','/calendar','calendar'],['Automations','/automations','bolt',true],['Notifications','/notifications','bell'],['Analytics','/analytics','chart'],['Reports','/reports','download'],['Team','/team','users',true],['User Management','/users','users',true],['Subscription','/subscription','deal',true],['Settings','/settings','settings']];
// Remembers only the workspace name and which menu entries were shown, to keep the menu steady between
// screens. It grants nothing: the server checks every request, and the menu is redrawn once it answers.
function storedFrame(){let saved;try{saved=JSON.parse(sessionStorage.getItem(FRAME_KEY));}catch{}return {name:typeof saved?.name==='string'?saved.name:workspace.name,extra:Array.isArray(saved?.extra)?saved.extra:[]};}
const navLinks=(active,extra)=>NAV.filter(([name,,,limited])=>!limited||extra.includes(name)).map(([name,url,i])=>`<a class="nav-link ${name===active?'active':''}" href="${url}"${name===active?' aria-current="page"':''}>${icon(i)}<span>${name}</span></a>`).join('');
function drawFrame(active,frame){
  document.getElementById('app').innerHTML=`<a class="skip-link" href="#main-content">Skip to content</a><div class="mobile-overlay" id="mobile-nav-overlay"></div><aside class="sidebar" id="sidebar" aria-label="Workspace sidebar"><a href="/dashboard" class="brand"><span class="brand-mark">CP</span><span><span data-workspace-name>${esc(frame.name)}</span><small>Enterprise Workspace</small></span></a><div id="workspace-selector"></div><nav aria-label="Primary navigation" data-extra="${esc(String(frame.extra))}">${navLinks(active,frame.extra)}</nav><div class="sidebar-footer"><span class="avatar" aria-hidden="true"></span><div class="identity"><strong data-user-name></strong><small data-user-role></small></div></div></aside><div class="workspace"><header class="topbar"><div class="topbar-left"><button class="icon-button menu-toggle" id="mobile-menu-btn" aria-label="Open navigation" aria-expanded="false" aria-controls="sidebar">${icon('menu')}</button><span class="breadcrumb">Workspace / ${esc(active)}</span></div><div class="topbar-actions"><div class="search-wrap"><label for="global-search" hidden>Search CRM records</label>${icon('search')}<input id="global-search" data-global-search type="search" placeholder="Search CRM…" autocomplete="off" aria-label="Search CRM records"/></div><a href="/notifications" class="icon-button relative" aria-label="Notifications">${icon('bell')}<span id="unread-count" class="notification-badge" hidden></span></a><button data-action="logout" class="icon-button" aria-label="Sign out">${icon('logout')}</button></div></header><main id="main-content" tabindex="-1"><div class="page-placeholder" role="status" aria-label="Loading ${esc(active.toLowerCase())}"><span></span><span></span><span></span></div></main></div>`;
  const sidebar=document.getElementById('sidebar'),overlay=document.getElementById('mobile-nav-overlay'),toggle=document.getElementById('mobile-menu-btn');
  const mq=matchMedia('(max-width:767px)');const sync=()=>{sidebar.inert=mq.matches&&!sidebar.classList.contains('open');};sync();mq.addEventListener('change',sync);
  function close(){sidebar.classList.remove('open');overlay.classList.remove('open');toggle.setAttribute('aria-expanded','false');sync();toggle.focus();}
  toggle.onclick=()=>{sidebar.classList.add('open');overlay.classList.add('open');toggle.setAttribute('aria-expanded','true');sync();sidebar.querySelector('a').focus();};overlay.onclick=close;document.addEventListener('keydown',e=>{if(e.key==='Escape'&&sidebar.classList.contains('open'))close();});
  document.querySelector('[data-action=logout]').onclick=async e=>{const button=e.currentTarget;button.disabled=true;try{await logout();}catch(error){toast(error.message);button.disabled=false;}};
}
export async function initApp(active='Dashboard'){
  // The frame is drawn before the server answers, so the window is never blank while it waits.
  let frame=storedFrame();drawFrame(active,frame);const main=document.getElementById('main-content');
  let user;try{user=await checkAuth();}catch(error){showError(main,error);return null;}if(!user)return null;
  try{workspace=await apiGet('/workspace');}catch(error){showError(main,error);return null;}
  setDisplayTimezone(user.preferences?.timezone||workspace.timezone||'UTC');
  frame={name:workspace.name,extra:[...(isManagerOrAdmin()?['Automations','Team']:[]),...(isAdmin()?['User Management']:[]),...(isSingleWorkspace()?[]:['Subscription'])]};
  sessionStorage.setItem(FRAME_KEY,JSON.stringify(frame));
  document.title=active+' · '+workspace.name;
  document.body.classList.toggle('compact',!!user.preferences?.compact_view);
  const nav=document.querySelector('#sidebar nav');
  if(nav.dataset.extra!==String(frame.extra)){nav.innerHTML=navLinks(active,frame.extra);nav.dataset.extra=String(frame.extra);}
  document.querySelector('[data-workspace-name]').textContent=workspace.name;
  document.querySelector('.sidebar-footer .avatar').textContent=user.name?.slice(0,1)||'';
  document.querySelector('[data-user-name]').textContent=user.name;
  document.querySelector('[data-user-role]').textContent=getRoleDisplayName(user.role.name);
  if(!isSingleWorkspace())initWorkspaceSwitcher(user).catch(()=>{});initGlobalSearch();refreshNotifications().catch(()=>{});return user;
}
export async function refreshNotifications(){const list=await apiGet('/notifications',{},{quiet:true});const unread=list.filter(n=>!n.is_read).length;const badge=document.getElementById('unread-count');if(badge){badge.hidden=!unread;badge.textContent=unread>99?'99+':unread;badge.setAttribute('aria-hidden','true');badge.parentElement.setAttribute('aria-label',`Notifications${unread?`, ${unread} unread`:''}`);}}
