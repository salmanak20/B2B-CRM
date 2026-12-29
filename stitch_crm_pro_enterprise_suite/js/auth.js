import { apiFetch,apiGet,apiPost,setSessionRedirect } from './api.js';
import { TOKEN_KEY,USER_KEY } from './config.js';
let currentUser=null;
// Remove obsolete plaintext browser storage without trusting its contents.
localStorage.removeItem(TOKEN_KEY);localStorage.removeItem(USER_KEY);
sessionStorage.removeItem(TOKEN_KEY);sessionStorage.removeItem(USER_KEY);
// A page restored by the Back button keeps its old content, so check the session again.
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
export const getCurrentUser=()=>currentUser;
export async function fetchCurrentUser(){currentUser=await apiGet('/auth/me');return currentUser;}
export async function login(email,password,remember=false){
  let data;
  try{data=await apiFetch('/auth/login?remember='+remember,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({username:email,password})});}
  catch(error){const fields=error.data?.detail;if(Array.isArray(fields))error.message=fields.map(f=>f.msg).join('. ')+'.';throw error;}
  currentUser=data.user||await fetchCurrentUser();return currentUser;
}
export async function checkAuth(){try{return await fetchCurrentUser();}catch(e){// apiFetch has already sent a signed-out visitor to the sign-in page.
  if(e.status===401)return null;throw e;}}
export async function logout(){setSessionRedirect(false);try{await apiPost('/auth/logout');currentUser=null;location.assign('/login');}catch(error){setSessionRedirect(true);throw error;}}
