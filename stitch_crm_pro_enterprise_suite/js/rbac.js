import {getCurrentUser} from './auth.js';
export const ROLES={ADMIN:'admin',MANAGER:'sales_manager',REP:'sales_rep',VIEWER:'viewer'};
export const getUserRole=()=>getCurrentUser()?.role?.name;
export const isAdmin=()=>getUserRole()===ROLES.ADMIN;
export const isManagerOrAdmin=()=>[ROLES.ADMIN,ROLES.MANAGER].includes(getUserRole());
export const canCreateOrEdit=()=>[ROLES.ADMIN,ROLES.MANAGER,ROLES.REP].includes(getUserRole());
export const canDelete=()=>isManagerOrAdmin();
export const getRoleDisplayName=role=>({admin:'Administrator',sales_manager:'Sales Manager',sales_rep:'Sales Representative',viewer:'Viewer'})[role]||role;
// Every role uses the one /dashboard page. The API decides whose records it returns, so
// there is no separate address through which one role could open another role's dashboard.
const DASHBOARDS={
  admin:{description:'All workspace records and account administration.',links:[['Manage users','/users'],['Team performance','/team'],['Workspace settings','/settings']]},
  sales_manager:{description:'Records and results for the whole sales team.',links:[['Team performance','/team'],['Automations','/automations'],['Deals','/deals']]},
  sales_rep:{description:'Your own leads, deals and assigned tasks.',links:[['My leads','/leads'],['My deals','/deals'],['My tasks','/tasks']]},
  viewer:{description:'Read-only view of workspace records.',links:[['Reports','/reports'],['Companies','/companies'],['Deals','/deals']]},
};
export const getDashboard=role=>({path:'/dashboard',title:DASHBOARDS[role]?getRoleDisplayName(role)+' Dashboard':'Dashboard',description:'',links:[],...DASHBOARDS[role]});
export function applyRoleUI(){}
