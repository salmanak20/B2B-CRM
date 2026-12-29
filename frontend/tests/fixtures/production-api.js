// Mirrors the deployed single-workspace API (hotfix/desktop-cors-production):
// it has no /auth/platform-access, /auth/invitations, /auth/organizations,
// /auth/onboarding or /auth/platform/* routes, so those return FastAPI's 404.
const API='https://b2-b-crm.vercel.app/api/v1';
const userWithRole=role=>({id:1,name:'Test Person',email:'person@example.com',role:{id:1,name:role,description:null},is_active:true,created_at:'2026-01-01T00:00:00Z',preferences:{},auth_linked:true});

export async function productionApi(page,{role='sales_rep',signedIn=false,overrides={},blocked=[]}={}){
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
