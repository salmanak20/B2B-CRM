import {checkAuth} from './auth.js';
import {getDashboard} from './rbac.js';
import '../css/app.css';
try{const user=await checkAuth();if(user)location.replace(getDashboard(user.role.name).path);}catch{document.body.textContent='Unable to reach CRM Pro. Please reload when your connection is restored.';}
