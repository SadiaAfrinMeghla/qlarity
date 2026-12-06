{
/* ---------- helpers ---------- */
const LS='aiqa-proto-v1';
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ic=n=>`<i data-lucide="${n}"></i>`;
const NEWT=()=>document.documentElement.classList.contains('theme-new'); // the full new theme, in preview (?theme=new)
const LIVE=()=>NEWT()||document.documentElement.classList.contains('theme-live'); // the new sidebar and Projects page, for everyone
const now=()=>new Date().toISOString()
/* today's date in the user's own timezone (toISOString() is UTC and can be a day behind) */
const today=()=>{const d=new Date();return new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,10)};
const clone=o=>JSON.parse(JSON.stringify(o));
const uid=()=>Math.random().toString(36).slice(2,9);
const fd=d=>d?new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):'—';
const fdt=d=>d?new Date(d).toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'—';
const ids=s=>String(s||'').split(',').map(x=>x.trim()).filter(Boolean);
const nextId=(list,pre,w=3)=>pre+String(list.reduce((m,x)=>Math.max(m,parseInt(String(x.id).replace(/\D/g,''))||0),0)+1).padStart(w,'0');
const DOCS={overview:['Project Overview','Project Overview'],analysis:['Requirement Analysis Report','Requirement Analysis'],plan:['QA Test Plan','QA Test Plan'],scen:['Test Scenario Document','Test Scenarios'],tc:['Detailed Test Cases','Test Cases'],rtm:['Requirement Traceability Matrix','RTM']};
const DOC_ORDER=['overview','analysis','plan','scen','tc','rtm'];
const TC_STAT=['Not tested','Passed','Passed with notes','Partial passed','Failed','Blocked'];
const TABS=[['overview','Overview','layout-dashboard'],['requirements','Requirements','file-search'],['clarify','Clarifications','message-circle-question'],['plan','QA Plan','clipboard-list'],['scen','Test Scenarios','list-tree'],['tc','Test Cases','list-checks'],['rtm','RTM','grid-3x3'],['docs','Documents','folder-open']];
const BADGE={Approved:'ok',Passed:'ok',Completed:'ok',Covered:'ok',Answered:'ok',Confirmed:'ok',Ready:'ok',Success:'ok','Passed with notes':'ok','Fully covered':'ok',
 Failed:'bad','Not Covered':'bad',Blocked:'warn','Needs Review':'warn','Needs clarification':'warn',Vague:'warn','Partially Covered':'warn','Partial passed':'warn',Open:'warn',High:'bad',
 'In Progress':'prog',Draft:'pend','Not Started':'pend','Not tested':'pend',Superseded:'pend','On Hold':'pend',Medium:'warn',Low:'pend',Positive:'ok',Negative:'bad',Boundary:'prog','Edge Case':'rev',
 'In Review':'rev',Functional:'prog','Non-functional':'rev',Assumption:'rev','Rule-based':'pend',AI:'ai',Yes:'ok',No:'pend',Candidate:'prog','No text found':'warn'};
const kpi=(label,val,icon,o={})=>`<div class="card kpi"><span class="ki ${o.tone||''}">${ic(icon)}</span><b class="mono"${o.red?' style="color:var(--bad)"':''}>${val}</b><span class="kl" title="${label}">${label}</span>${o.extra||''}</div>`;
const badge=t=>`<span class="badge b-${BADGE[t]||'pend'}">${esc(t)}</span>`;

/* ---------- sample packs ---------- */
const PACK={
apex:{
 source:'Apex_Checkout_BRD_v3.pdf + checkout-user-stories.txt',
 overview:{objective:'Let signed-in customers buy the items in their cart through a guided, secure checkout.',functions:['Cart management: add, update and remove products','Discount coupons','Checkout entry','Delivery address selection','Payment'],summary:'The BRD and 7 user stories describe the journey from cart to payment. Quantity limits, coupon rules and payment methods are missing, one performance statement is vague, and guest checkout conflicts with the account rule.'},
 reqs:[
  ['REQ-001','Cart','Add product to cart','User can add products to the shopping cart from the product page.','Functional','Confirmed','BRD §3.1, Story CHK-01'],
  ['REQ-002','Cart','Update product quantity','User can update product quantities in the cart.','Functional','Needs clarification','BRD §3.2, Story CHK-02'],
  ['REQ-003','Cart','Remove product from cart','User can remove products from the cart.','Functional','Confirmed','BRD §3.3, Story CHK-03'],
  ['REQ-004','Coupon','Apply discount coupon','User can apply a discount coupon to the order.','Functional','Needs clarification','BRD §4.1, Story CHK-05'],
  ['REQ-005','Checkout','Proceed to checkout','User can proceed to checkout from the cart.','Functional','Needs clarification','BRD §5.1, Story CHK-12'],
  ['REQ-006','Delivery','Select delivery address','User can select a delivery address from saved addresses.','Functional','Confirmed','BRD §5.2, Story CHK-07'],
  ['REQ-007','Payment','Complete payment','User can complete payment for the order.','Functional','Needs clarification','BRD §6.1, Story CHK-09'],
  ['REQ-008','Payment','Payment response time','Payment should be processed quickly.','Non-functional','Vague','BRD §6.4']],
 missing:[['REQ-002','Maximum quantity per product, and what happens when stock is lower than the requested quantity.'],['REQ-004','Whether more than one coupon can be used per order, and whether coupons apply to sale items.'],['REQ-007','Supported payment methods (cards, cash on delivery, wallets) are not listed.'],['—','Error message wording for cart, coupon and payment failures.']],
 vague:[['REQ-008','"Payment should be processed quickly" has no measurable target or test conditions.'],['—','BRD §3: "The cart should be user-friendly" cannot be tested as written.']],
 conflicts:[['REQ-005','BRD §2.3 says every order must belong to a registered account, but Story CHK-12 asks for guest checkout.']],
 edges:[['REQ-001','Product goes out of stock while it is in the cart.'],['REQ-004','Coupon expires between applying it and paying.'],['REQ-006','Selected address is outside the delivery area.'],['REQ-007','User double-clicks Pay or the payment gateway times out.'],['REQ-002','Price changes while the user is in checkout.']],
 qs:[
  ['Q-01','REQ-002','Cart','What is the maximum quantity per product, and what should happen when the requested quantity is higher than available stock?','Missing limit. Boundary test cases cannot be written without it.','Maximum 10 per product. If stock is lower, show "Only N left" and cap the quantity.'],
  ['Q-02','REQ-004','Coupon','Can more than one coupon be applied to an order, and can coupons be used on items already on sale?','Coupon rules are not defined in the BRD.','One coupon per order. Coupons do not apply to sale items.'],
  ['Q-03','REQ-005','Checkout','Is guest checkout allowed, or must users log in before checkout?','Conflict: BRD §2.3 requires an account; Story CHK-12 asks for guest checkout.','Login is required. Guests are redirected to log in and their cart is kept.'],
  ['Q-04','REQ-007','Payment','Which payment methods must be supported?','Payment methods are missing from the BRD.','Visa and Mastercard cards, and cash on delivery.'],
  ['Q-05','REQ-008','Payment','What does "processed quickly" mean as a measurable target, and under which conditions?','Vague statement with no target.','Payment result is shown within 5 seconds on a 4G connection for 95% of attempts.']],
 scen:[
  ['TS-001','REQ-001','Cart','Add an in-stock product to the cart','Customer adds a product from the product page and sees it in the cart.','Positive','High'],
  ['TS-002','REQ-001','Cart','Try to add an out-of-stock product','The add action is blocked for products with no stock.','Negative','Medium'],
  ['TS-003','REQ-002','Cart','Update quantity within the limit','Quantity changes update the line total and subtotal.','Positive','High'],
  ['TS-004','REQ-002','Cart','Quantity boundaries 0, 1, 10 and 11','Check the minimum and the maximum of 10 per product from Q-01.','Boundary','High'],
  ['TS-005','REQ-003','Cart','Remove a product from the cart','Customer removes a product and the subtotal updates.','Positive','Medium'],
  ['TS-006','REQ-004','Coupon','Apply a valid coupon','A valid coupon reduces the order total.','Positive','High'],
  ['TS-007','REQ-004','Coupon','Invalid, expired or second coupon','Coupon errors and the one-coupon rule from Q-02.','Negative','High'],
  ['TS-008','REQ-005','Checkout','Signed-in user proceeds to checkout','A logged-in customer moves from cart to the delivery step.','Positive','High'],
  ['TS-009','REQ-005','Checkout','Guest is asked to log in','Per Q-03, a guest is redirected to log in and keeps the cart.','Edge Case','Medium'],
  ['TS-010','REQ-006','Delivery','Select a saved delivery address','Customer selects one of their saved addresses.','Positive','High'],
  ['TS-011','REQ-006','Delivery','Address outside the delivery area','Customer selects an address the store cannot deliver to.','Edge Case','Medium'],
  ['TS-012','REQ-007','Payment','Pay successfully by card','Payment by Visa or Mastercard completes the order.','Positive','High'],
  ['TS-013','REQ-007','Payment','Declined card keeps the cart','A declined payment shows an error and keeps the cart.','Negative','High'],
  ['TS-014','REQ-007','Payment','Double-click on Pay','Two clicks on Pay create one order and one charge.','Edge Case','High']],
 tc:[
  ['REQ-001','TS-001','Add an in-stock product from the product page','1. Open product "Wireless Mouse"\n2. Click Add to cart','Cart badge shows 1; item listed at 1,200','Yes'],
  ['REQ-001','TS-001','Adding the same product twice increases quantity','1. Add "Wireless Mouse"\n2. Add it again','One line item with quantity 2','Yes'],
  ['REQ-001','TS-002','Add to cart is blocked for an out-of-stock product','1. Open an out-of-stock product','Add to cart is disabled and "Out of stock" is shown','Yes'],
  ['REQ-002','TS-003','Increase quantity from 1 to 3','1. Open cart\n2. Change quantity to 3','Line total = 3 x unit price; subtotal updates without reload','Yes'],
  ['REQ-002','TS-004','Quantity upper boundary 10 and 11','1. Set quantity to 10\n2. Set quantity to 11','10 is accepted; 11 is rejected with "Maximum 10 per product"','Yes'],
  ['REQ-002','TS-004','Quantity lower boundary 0','1. Set quantity to 0','Remove confirmation is shown','Yes'],
  ['REQ-003','TS-005','Remove a product from the cart','1. Click Remove on an item\n2. Confirm','Item is removed and subtotal is updated','Yes'],
  ['REQ-004','TS-006','Apply a valid 10% coupon','1. Cart total 2,000\n2. Apply SAVE10','Discount 200 shown; total 1,800','Candidate'],
  ['REQ-004','TS-007','Apply an expired coupon','1. Apply EXPIRED25','Error "This coupon has expired"; total unchanged','Yes'],
  ['REQ-004','TS-007','Apply a second coupon','1. Apply SAVE10\n2. Apply FLAT100','Second coupon is rejected: one coupon per order','No'],
  ['REQ-005','TS-008','Signed-in user proceeds to checkout','1. Log in\n2. Open cart\n3. Click Checkout','Delivery step opens with the user\'s saved details','Yes'],
  ['REQ-005','TS-009','Guest is redirected to log in','1. As a guest, open cart\n2. Click Checkout\n3. Log in','Login page opens; cart is kept after login','No'],
  ['REQ-006','TS-010','Select a saved delivery address','1. On delivery step, choose the second saved address','Selected address shows on the order summary','Yes'],
  ['REQ-007','TS-012','Pay with a valid Visa test card','1. Enter Visa test card\n2. Click Pay','Payment succeeds; order number is shown','Yes'],
  ['REQ-007','TS-013','Declined card keeps the cart','1. Enter decline test card\n2. Click Pay','"Payment declined" with Retry; cart unchanged','Yes'],
  ['REQ-007','TS-014','Double-click on Pay creates one order','1. Enter valid card\n2. Double-click Pay','One charge and one order are created','No']],
 plan:{env:'- Staging: staging.apex-shop.test with the payment gateway in sandbox mode\n- Browsers: Chrome, Safari and Firefox (latest), desktop and tablet\n- Test accounts: 2 customers with saved addresses, 1 new customer',
  data:'- Products: in stock, out of stock, on sale, low stock (3 left)\n- Coupons: SAVE10 (10%), FLAT100 (fixed), EXPIRED25 (expired)\n- Cards: Visa and Mastercard sandbox cards, a decline card\n- Addresses: inside and outside the delivery area',
  risks:'| Risk | Mitigation |\n|---|---|\n| Payment sandbox downtime blocks payment scenarios | Agree a sandbox support contact; run payment tests early |\n| Coupon rules change after approval | Changes trigger Needs Review on linked documents |\n| Delivery-area data not ready | Request the area list before test execution starts |',
  effort:'| Activity | Effort |\n|---|---|\n| Test design and review | 1.5 days |\n| Test execution | 3 days |\n| Regression | 1 day |\n| Total | 5.5 days |',
  dep:'- Delivery-area list from the operations team.\n- Payment sandbox credentials from the payments team.'}
},
seller:{
 source:'Seller_Onboarding_SRS_v1.docx',
 overview:{objective:'Let new sellers register, get verified and set up their store without manual back-office work.',functions:['Seller registration','Document verification','Admin approval','Store setup'],summary:'The SRS describes 4 requirements across 3 modules. Two gaps on file rules and notifications were answered by the product owner.'},
 reqs:[
  ['REQ-001','Registration','Register as a seller','Seller registers with a business email and phone number.','Functional','Confirmed','SRS §2.1'],
  ['REQ-002','Verification','Upload trade licence','Seller uploads a trade licence for review.','Functional','Confirmed','SRS §3.1'],
  ['REQ-003','Verification','Approve or reject application','Admin approves or rejects an application with a reason.','Functional','Confirmed','SRS §3.2'],
  ['REQ-004','Store setup','Set up store profile','Approved seller sets the store name and logo.','Functional','Confirmed','SRS §4.1']],
 missing:[['REQ-002','Accepted file types and maximum file size.'],['REQ-003','How the seller is notified about the decision.']],
 vague:[],conflicts:[],edges:[['REQ-001','Seller registers twice with the same email.'],['REQ-002','Upload fails half way on a slow connection.']],
 qs:[['Q-01','REQ-002','Verification','Which file types and maximum size are allowed for the trade licence?','Missing file rules.','PDF, JPG or PNG up to 5 MB.'],
  ['Q-02','REQ-003','Verification','How is the seller notified of approval or rejection?','Missing notification rule.','By email, including the rejection reason.']],
 scen:[['TS-001','REQ-001','Registration','Register with valid details','New seller completes registration.','Positive','High'],
  ['TS-002','REQ-001','Registration','Duplicate email is rejected','Registering with an existing email is blocked.','Negative','High'],
  ['TS-003','REQ-002','Verification','Licence file size boundary','Upload files at 5 MB and just over 5 MB.','Boundary','Medium'],
  ['TS-004','REQ-003','Verification','Admin rejects with a reason','Rejection reason reaches the seller by email.','Positive','High'],
  ['TS-005','REQ-004','Store setup','Set store name and logo after approval','Approved seller completes the store profile.','Positive','Medium']],
 tc:[['REQ-001','TS-001','Register with valid email and phone','1. Fill the form\n2. Submit','Account created; verification email sent','Yes'],
  ['REQ-001','TS-002','Register with an existing email','1. Use a registered email\n2. Submit','Error "Email already registered"','Yes'],
  ['REQ-002','TS-003','Upload a 5 MB PDF licence','1. Upload 5 MB PDF','Upload accepted','Yes'],
  ['REQ-002','TS-003','Upload a 5.1 MB licence','1. Upload 5.1 MB PDF','Error "Maximum file size is 5 MB"','Yes'],
  ['REQ-003','TS-004','Reject an application with a reason','1. Admin opens application\n2. Reject with reason','Status Rejected; email with reason sent','No'],
  ['REQ-004','TS-005','Set store name and logo','1. Log in as approved seller\n2. Save name and logo','Store profile shows the new name and logo','Candidate']],
 plan:{env:'- Staging seller portal and admin console\n- Email sandbox inbox for notifications',data:'- New and existing seller emails\n- Licence files: 1 MB PDF, 5 MB PDF, 5.1 MB PDF, a JPG and an unsupported .exe',
  risks:'| Risk | Mitigation |\n|---|---|\n| Email sandbox delays | Check inbox with a 2-minute wait rule |',effort:'| Activity | Effort |\n|---|---|\n| Test design and review | 1 day |\n| Test execution | 1.5 days |\n| Total | 2.5 days |',dep:'- Admin test account from the operations team.'}
}};

/* ---------- state ---------- */
const mkProject=o=>Object.assign({id:uid(),name:'',desc:'',client:'',type:'Web application',start:today(),status:'Not Started',pack:'apex',updated:now(),files:[],features:[],upFeat:[],pasted:'',analysis:null,reqs:[],qs:[],reqApproved:false,docs:{},plan:[],scen:[],tc:[],nr:{}},o);
/* UI project <-> API project */
const toApi=o=>({name:o.name,description:o.desc,client:o.client,project_type:o.type,start_date:o.start||null,status:o.status,workflow_mode:o.mode||'flexible',test_case_format_id:o.fmt||null});
const fromApi=r=>({id:r.id,name:r.name,desc:r.description,client:r.client,type:r.project_type,start:r.start_date||'',status:r.status,mode:r.workflow_mode||'flexible',fmt:r.test_case_format_id||null,tool:r.tool||null,srvStatus:r.status,created:r.created_at,updated:r.updated_at});
const fmtSize=b=>{const kb=b/1024;return kb>1024?(kb/1024).toFixed(1)+' MB':Math.max(1,Math.round(kb))+' KB'};
const fileFromApi=f=>({id:f.id,name:f.filename,type:f.file_type,date:f.created_at,status:f.status,size:fmtSize(f.size_bytes),features:f.feature_ids||[]});
const flex=p=>p.mode!=='guided'; // flexible: the server warns and the person decides; guided: the server blocks
/* "Built from": what an output was made from, and what a new one would be made from */
const BF={requirements:b=>`Requirements (${b.approved?'approved':'not approved'})`,plan:b=>`QA plan v${b.version} (${b.approved?'approved':'draft'})`,scenarios:b=>`Scenarios v${b.version} (${b.approved?'approved':'draft'})`,test_cases:b=>`Test cases v${b.version} (${b.approved?'approved':'draft'})`};
const builtText=l=>(l||[]).map(b=>BF[b.type](b)).join(' · ');
const builtNote=info=>info&&info.built&&info.built.length?`<p class="note built">${ic('link')}<span>Built from: ${esc(builtText(info.built))}</span></p>`:'';
const inputsNote=(p,k)=>{const i=p.inputs&&p.inputs[k];if(!i||!i.can_create||p.tool)return '';return `<p class="note built">${ic('git-branch')}<span>A new version would be built from: ${esc(builtText(i.built_from))}.${i.warnings.length?` Not ready: ${esc(i.warnings.join(' '))} You will be asked to confirm.`:''}</span></p>`};
let inputsTimer=null;
const scheduleInputs=()=>{clearTimeout(inputsTimer);inputsTimer=setTimeout(refreshInputs,350)}; // after any change, ask the server what a new output would use
async function refreshInputs(){
  const p=S&&S.projects&&S.projects.length?P():null;if(!p||!Number.isInteger(p.id))return;
  try{const [plan,scenarios,cases]=await Promise.all(['plan','scenarios','test-cases'].map(o=>api.inputs(p.id,o)));
    const next={plan,scenarios,'test-cases':cases};
    if(JSON.stringify(next)!==JSON.stringify(p.inputs)){p.inputs=next;render()}
  }catch(e){} // a hint only: never an error message
}
const featName=(p,id)=>(p.features.find(x=>x.id===id)||{name:'?'}).name;
async function loadFeatures(p){p.features=await api.listFeatures(p.id);p.files=(await api.listFiles(p.id)).map(fileFromApi);p.upFeat=(p.upFeat||[]).filter(id=>p.features.some(f=>f.id===id));p.anaFeat=(p.anaFeat||[]).filter(id=>p.features.some(f=>f.id===id))} // features and the files' features change together
const hasReqText=p=>p.files.some(f=>f.status==='Ready')||!!p.pasted.trim();
/* The workflow changes a project's status in the browser (e.g. Not Started -> In Progress).
   Send any such change to the server so it survives a reload. */
function syncStatuses(){S.projects.forEach(p=>{if(p.srvStatus===undefined||p.status===p.srvStatus)return;const s=p.status;p.srvStatus=s;
  api.updateProject(p.id,{status:s}).catch(err=>toast(`Could not save the status of ${p.name}: ${err.message}`,'bad'))})}
let S,U={q:{},modal:null,busy:null,editPlan:null,view:'cards',drag:false};
const P=id=>S.projects.find(p=>String(p.id)===String(id||S.cur))||REAL()[0]||S.projects[0];
const REAL=()=>S.projects.filter(p=>!p.tool); // projects; tool runs live in their tool's history instead
/* The sidebar tools, each usable on its own: [name, icon, what it gives, the workspace tab with the result, steps] */
const TOOLS={
  analysis:['Requirement Analysis','file-search','Find the requirements, gaps, vague points and open questions in a document.','requirements','Reads the requirements. 1 AI request.'],
  clarify:['Clarifications','message-circle-question','Get the questions to ask the BA or client about a document, ready to send by email or Excel.','clarify','Reads the requirements and lists the questions. 1 AI request.'],
  plan:['QA Test Plan','clipboard-list','Write a test plan (scope, approach, risks, schedule and effort) straight from a requirements document.','plan','Reads the requirements, then writes the plan. 2 AI requests.'],
  scenarios:['Test Scenarios','list-tree','Get test scenarios, linked to each requirement, from a requirements document.','scen','Reads the requirements, then writes scenarios. 2 AI requests.'],
  test_cases:['Test Cases','list-checks','Get step-by-step test cases from a requirements document, in your own test case format.','tc','Reads the requirements, writes scenarios, then test cases. 3 AI requests or more (one per 8 scenarios).'],
  rtm:['RTM','grid-3x3','Get test cases and a traceability matrix showing which requirement each test case covers.','rtm','Reads the requirements, writes scenarios and test cases, then builds the matrix. 3 AI requests or more.']};
const cur=(p,k)=>{const d=p.docs[k];return d&&d.versions.length?d.versions[d.versions.length-1]:null};
const st=(p,k)=>{const c=cur(p,k);return c?c.st:null};
const openQ=p=>p.qs.filter(q=>q.status!=='Answered').length;
const ME=()=>S.settings.name;
function log(p,kind,txt){S.activity.unshift({id:uid(),d:now(),pid:p?p.id:null,kind,txt});S.activity=S.activity.slice(0,60)}
function newVersion(p,k,by){
  if(!p.docs[k])p.docs[k]={id:uid(),versions:[]};
  const d=p.docs[k];d.versions.forEach(v=>{if(v.st!=='Superseded')v.st='Superseded'});
  const v={v:d.versions.length+1,st:'Draft',date:now(),by:by||'AI agent',appBy:'',content:toMd(p,k)};
  d.versions.push(v);p.updated=now();return v;
}

/* ---------- generators (simulated agents) ---------- */
function genAnalysis(p){
  const k=PACK[p.pack]||PACK.apex;
  p.analysis={objective:k.overview.objective,functions:k.overview.functions.slice(),summary:k.overview.summary,missing:clone(k.missing),vague:clone(k.vague),conflicts:clone(k.conflicts),edges:clone(k.edges),source:k.source};
  const manual=(p.reqs||[]).filter(r=>r.source==='Manual entry'),old=p.qs||[];
  p.reqs=k.reqs.map(r=>({id:r[0],module:r[1],title:r[2],desc:r[3],type:r[4],status:r[5],source:r[6]}));
  manual.forEach(m=>{if(p.reqs.some(r=>r.id===m.id))m.id=nextId(p.reqs,'REQ-');p.reqs.push(m)});
  p.qs=k.qs.map(q=>{const o=old.find(z=>z.q===q[3]);return {id:q[0],req:q[1],module:q[2],q:q[3],reason:q[4],sample:q[5],answer:o?o.answer:'',status:o&&o.answer?'Answered':'Open'}});
}
/* Real Requirement Analysis Agent: turn the server's result into the shapes the screens use */
/* What the next analysis will cover, in one plain sentence. Nothing ticked means every feature. */
function anaScopeNote(p){
  const ids=(p.anaFeat||[]).filter(id=>p.features.some(f=>f.id===id));
  if(!ids.length)return 'Nothing ticked: every feature is analysed.';
  return `Only ${ids.map(id=>featName(p,id)).join(', ')} will be read and analysed. The other features keep their requirements.`;
}
/* One plain line about what a re-analysis changed. Codes of requirements that came back are kept. */
function changesNote(c){
  if(!c||c.first)return '';
  const part=(n,w)=>n?`${n} ${w}`:'',codes=l=>l.map(x=>x.code).join(', ');
  const bits=[part(c.added.length,'new'),part(c.changed.length,'changed'),part(c.removed.length,'removed'),part(c.unchanged,'unchanged')].filter(Boolean);
  const detail=[c.added.length?`New: ${codes(c.added)}.`:'',c.changed.length?`Changed: ${codes(c.changed)}.`:'',c.removed.length?`Removed: ${codes(c.removed)} (these codes are not reused).`:''].filter(Boolean).join(' ');
  return `Since the last analysis: ${bits.join(', ')||'nothing changed'}. ${detail}`.trim();
}
function applyAnalysis(p,r){
  const pairs=list=>(list||[]).map(f=>[f.req,f.text]);
  const used=p.files.filter(f=>f.status==='Ready').map(f=>f.name).concat(p.pasted.trim()?['pasted text']:[]);
  p.analysis={objective:r.objective,functions:r.functions||[],summary:r.summary,missing:pairs(r.missing),vague:pairs(r.vague),conflicts:pairs(r.conflicts),edges:pairs(r.edge_cases),source:used.join(' + ')||'—'};
  const manual=(p.reqs||[]).filter(x=>x.source==='Manual entry'),old=p.qs||[];
  p.reqs=r.requirements.map(x=>({id:x.id,module:x.module,title:x.title,desc:x.description,type:x.type,status:x.status,source:x.source,quote:x.quote||''}));
  manual.forEach(m=>{if(p.reqs.some(x=>x.id===m.id))m.id=nextId(p.reqs,'REQ-');p.reqs.push(m)});
  const mod=id=>(p.reqs.find(x=>x.id===id)||{}).module||'General';
  p.qs=r.questions.map(q=>{const o=old.find(z=>z.q===q.question);return {id:q.id,req:q.req,module:mod(q.req),q:q.question,reason:q.reason,sample:q.suggested_answer,answer:o?o.answer:'',status:o&&o.answer?'Answered':'Open'}});
}
/* Requirements, questions and approval live on the server; this copies them into the project shown on screen */
const reqFromApi=r=>({feature:r.feature_id,id:r.code,module:r.module,title:r.title,desc:r.description,type:r.type,status:r.status,source:r.source,quote:r.quote||'',ref:r.external_ref||''});
/* The feature a requirement belongs to, and requirement codes with their Jira key, for tables and exports */
const featOf=(p,r)=>r.feature==null?'—':featName(p,r.feature);
/* Scenarios and test cases can be made for one feature at a time: the Feature filter on those tabs also picks what is generated */
const pickedFeat=(p,key)=>p.features.length>1?p.features.find(f=>f.name===U.q[key])||null:null;
const featPick=(p,key)=>p.features.length>1?sel(key,p.features.map(f=>f.name),'Feature'):'';
const withRef=(p,codes)=>ids(codes).map(c=>{const r=p.reqs.find(x=>x.id===c);return r&&r.ref?`${c} (${r.ref})`:c}).join(', ');
async function loadWorkspace(p,makeDocs=true){
  const ap=await api.approvalStatus(p.id);
  if(!ap.requirements)return; // not analysed on the server yet: leave what is on screen alone
  const [reqs,qs,an]=await Promise.all([api.listRequirements(p.id),api.listQuestions(p.id),api.latestAnalysis(p.id).catch(()=>null)]);
  if(an){applyAnalysis(p,an.result);p.changes=an.changes||null}
  const drafts=new Map((p.qs||[]).map(q=>[q.id,q.answer]));
  p.reqs=reqs.map(reqFromApi);
  const mod=id=>(p.reqs.find(x=>x.id===id)||{}).module||'General';
  p.qs=qs.map(q=>({id:q.code,req:q.requirement_code,module:mod(q.requirement_code),q:q.question,reason:q.reason,sample:q.suggested_answer,answer:q.answer||(q.status==='Open'&&drafts.get(q.code))||'',status:q.status}));
  if(ap.approved)p.reqs.forEach(r=>{const q=p.qs.find(z=>z.req===r.id&&z.answer);if(q)r.note=q.answer});
  p.reqApproved=ap.approved;
  if(makeDocs&&!cur(p,'analysis')){newVersion(p,'overview');newVersion(p,'analysis');if(ap.approved){cur(p,'analysis').st='Approved';cur(p,'overview').st='Approved'}}
}
/* QA Test Plan: the server stores every version; the screen shows the current one */
function applyPlan(p,r){
  p.plan=r.sections.map(s=>({k:s.key,t:s.title,b:s.body}));
  p.planInfo={built:r.built_from,version:r.version,status:r.status,warnings:r.warnings,provider:r.provider,model:r.model};
  p.planNotes=r.notes;p.nr.plan=r.needs_review;p.planReasons=r.review_reasons||[];
}
async function loadPlan(p){
  const versions=await api.planVersions(p.id); // an empty list (not a 404) when there is no plan yet
  if(!versions.length)return;
  const r=await api.getPlan(p.id);applyPlan(p,r);
  if(!cur(p,'plan'))newVersion(p,'plan');
  if(r.status==='Approved')cur(p,'plan').st='Approved';
}
/* Flexible mode: the server answers 409 with warnings; the person can accept them and the call is repeated */
const askAccept=(err,title,again)=>{if(!(err&&err.can_accept))return false;confirmBox(title,`${err.warnings.join(' ')} It will be saved with a note that it was built from input that was not ready.`,'Go ahead',again);return true};
async function runPlan(p,accept){
  const t0=Date.now();U.busy={pid:p.id,k:'plan'};render();
  try{
    const r=await api.generatePlan(p.id,p.planNotes,accept);
    applyPlan(p,r);newVersion(p,'plan');
    const v=cur(p,'plan');log(p,'gen',`QA Planning Agent drafted QA Test Plan v${v.v} for ${p.name}`);
    S.runs.unshift({id:uid(),agent:AGENT.plan,pid:p.id,date:now(),status:'Success',doc:DOCS.plan[0],v:v.v,dur:((Date.now()-t0)/1000).toFixed(1)+' s',model:`${r.provider} · ${r.model}`});
    U.busy=null;save();render();
    toast(`${DOCS.plan[0]} v${v.v} generated as Draft. Review it before approving.`+(r.warnings.length?' Check the warnings at the top.':''),r.warnings.length?'warn':undefined);
  }catch(err){U.busy=null;render();if(!askAccept(err,'Create the plan anyway?',()=>runPlan(p,true)))toast(err.message,'bad')}
}
/* Test Scenarios: the server keeps every version and checks each requirement link */
function applyScen(p,r){
  p.scen=r.scenarios.map(s=>({id:s.code,req:s.requirements.map(l=>l.code).join(', '),module:s.module,title:s.title,desc:s.description,type:s.type,pri:s.priority,links:s.requirements,feat:s.feature_id}));
  p.scenInfo={built:r.built_from,version:r.version,status:r.status,warnings:r.warnings,uncovered:r.uncovered,reasons:r.review_reasons,provider:r.provider,model:r.model};
  p.nr.scen=r.needs_review;
  if(p.tcInfo)api.getTestCases(p.id).then(t=>{applyTc(p,t);render()}).catch(()=>{}); // a scenario change can put test cases in review
}
async function loadScen(p){
  const versions=await api.scenarioVersions(p.id); // an empty list (not a 404) when there are no scenarios yet
  if(!versions.length)return;
  const r=await api.getScenarios(p.id);applyScen(p,r);
  if(!cur(p,'scen'))newVersion(p,'scen');
  if(r.status==='Approved')cur(p,'scen').st='Approved';
}
async function runScen(p,accept){
  const t0=Date.now();U.busy={pid:p.id,k:'scen'};render();
  try{
    const f=pickedFeat(p,'sfeat'),r=await api.generateScenarios(p.id,accept,f&&f.id);
    applyScen(p,r);newVersion(p,'scen');
    const v=cur(p,'scen');log(p,'gen',f?`Test Scenario Agent generated ${p.scen.filter(s=>s.feat===f.id).length} scenarios for ${f.name} in ${p.name}`:`Test Scenario Agent generated ${p.scen.length} scenarios for ${p.name}`);
    S.runs.unshift({id:uid(),agent:AGENT.scen,pid:p.id,date:now(),status:'Success',doc:DOCS.scen[0],v:v.v,dur:((Date.now()-t0)/1000).toFixed(1)+' s',model:`${r.provider} · ${r.model}`});
    U.busy=null;save();render();
    const gaps=r.warnings.length;toast(f?`${p.scen.filter(s=>s.feat===f.id).length} test scenarios generated for ${f.name} as Draft. The other features' scenarios are unchanged.`:`${p.scen.length} test scenarios generated as Draft.`+(gaps?' Check the coverage warnings at the top.':''),gaps?'warn':undefined);
  }catch(err){U.busy=null;render();if(!askAccept(err,'Create the scenarios anyway?',()=>runScen(p,true)))toast(err.message,'bad')}
}
/* Test Cases: the server keeps every version; a tester's result never changes the version or the approval */
function applyTc(p,r){
  p.tc=r.test_cases.map(t=>({id:t.code,req:t.requirement_codes.join(', '),ts:t.scenario.code,title:t.title,pre:t.preconditions,data:t.test_data,steps:t.steps,exp:t.expected_result,pri:t.priority,auto:t.automation,act:t.actual_result,st:t.execution_status,bug:t.bug_ticket,com:t.comment,link:t.scenario,feat:t.feature_id,did:t.display_id||t.code,fields:t.fields||{}}));
  p.tcFormat=r.format||null;
  p.tcInfo={built:r.built_from,version:r.version,status:r.status,warnings:r.warnings,uncovered:r.uncovered,reasons:r.review_reasons,results:r.results,provider:r.provider,model:r.model};
  p.nr.tc=r.needs_review;
  if(p.planInfo)api.getPlan(p.id).then(t=>{applyPlan(p,t);render()}).catch(()=>{}); // the plan is built from the test cases, so a change can put it in review
}
async function loadTc(p){
  const versions=await api.testCaseVersions(p.id); // an empty list (not a 404) when there are no test cases yet
  if(!versions.length)return;
  const r=await api.getTestCases(p.id);applyTc(p,r);
  if(!cur(p,'tc'))newVersion(p,'tc');
  if(r.status==='Approved')cur(p,'tc').st='Approved';
}
async function runTc(p,accept){
  const t0=Date.now();U.busy={pid:p.id,k:'tc'};render();
  try{
    const f=pickedFeat(p,'tfeat'),r=await api.generateTestCases(p.id,accept,f&&f.id);
    applyTc(p,r);newVersion(p,'tc');newVersion(p,'rtm','RTM agent (rule-based)');
    const mine=f?p.tc.filter(t=>t.feat===f.id):p.tc,v=cur(p,'tc');
    log(p,'gen',`Test Case Generation Agent generated ${mine.length} test cases${mine.length?` (${mine[0].id} to ${mine[mine.length-1].id})`:''} for ${f?f.name+' in ':''}${p.name}`);
    S.runs.unshift({id:uid(),agent:AGENT.tc,pid:p.id,date:now(),status:'Success',doc:DOCS.tc[0],v:v.v,dur:((Date.now()-t0)/1000).toFixed(1)+' s',model:`${r.provider} · ${r.model}`});
    if(p.status==='Not Started')p.status='In Progress';
    U.busy=null;save();render();
    const gaps=r.uncovered.length;toast(f?`${mine.length} test cases generated for ${f.name} as Draft. The other features' test cases are unchanged.`:`${p.tc.length} test cases generated as Draft.`+(gaps?' Check the coverage warnings at the top.':''),gaps?'warn':undefined);
  }catch(err){U.busy=null;render();if(!askAccept(err,'Create the test cases anyway?',()=>runTc(p,true)))toast(err.message,'bad')}
}
async function runAnalyze(p){
  const t0=Date.now();U.busy={pid:p.id,k:'analyze'};render();
  try{
    const res=await api.runAnalysis(p.id,p.pasted,p.anaFeat,p.anaTemplate,p.anaNotes);
    applyAnalysis(p,res.result);p.changes=res.changes||null;await loadWorkspace(p,false);p.reqApproved=false;newVersion(p,'overview');newVersion(p,'analysis');
    await loadFeatures(p).catch(()=>{}); // the requirement counts per feature changed
    const flagged=await refreshReview(p);
    if(flagged.length)log(p,'warn',`Requirements re-analysed in ${p.name}: ${flagged.map(x=>DOCS[x][1]).join(', ')} need review`);
    log(p,'gen',`Requirement Analysis Agent found ${p.reqs.length} requirements and ${p.qs.length} clarification questions in ${p.name}`);
    const v=cur(p,'analysis');S.runs.unshift({id:uid(),agent:AGENT.analyze,pid:p.id,date:now(),status:'Success',doc:DOCS.analysis[0],v:v.v,dur:((Date.now()-t0)/1000).toFixed(1)+' s',model:`${res.provider} · ${res.model}`});
    if(p.status==='Not Started')p.status='In Progress';
    U.busy=null;save();render();toast(`${DOCS.analysis[0]} v${v.v} generated as Draft. Review it before approving.`);
  }catch(err){U.busy=null;render();toast(err.message,'bad')}
}
function genPlan(p){
  const k=(PACK[p.pack]||PACK.apex).plan,fn=p.reqs.filter(r=>r.type==='Functional'),nf=p.reqs.filter(r=>r.type!=='Functional');
  const mods=[...new Set(fn.map(r=>r.module))],av=cur(p,'analysis');
  const ans=p.qs.filter(q=>q.answer).map(q=>`- ${q.req}: ${q.answer}`).join('\n');
  return [
  ['Introduction',`This plan defines how QA will verify ${p.name} before release. It is based on Requirement Analysis v${av?av.v:1}, approved by ${ME()}, and covers ${p.reqs.length} approved requirements (${p.reqs[0].id} to ${p.reqs[p.reqs.length-1].id}).`],
  ['Project Overview',`${p.analysis.objective}\n\nModules: ${mods.join(', ')}.`],
  ['Testing Objectives','- Confirm every approved requirement works as specified, including the answered clarifications.\n- Find defects in boundaries, error handling and hand-offs between modules before release.\n- Keep a traceable link from each requirement to its scenarios and test cases.'],
  ['Scope of Testing',mods.map(m=>`- ${m}: ${fn.filter(r=>r.module===m).map(r=>r.id).join(', ')}`).join('\n')+(ans?`\n\nConfirmed clarifications in scope:\n${ans}`:'')],
  ['Out of Scope',(nf.length?`- ${nf.map(r=>r.id).join(', ')}: the non-functional target is recorded, but load and performance testing is planned for a later version.\n`:'')+'- Test execution tracking, Jira updates, automation and API testing (later versions).'],
  ['Testing Types','- Functional (positive)\n- Negative and error handling\n- Boundary value analysis\n- Edge cases\n- UI and cross-browser\n- Regression before release'],
  ['Testing Approach','Scenarios are derived per module from approved requirements, then expanded into detailed test cases using equivalence partitioning and boundary values. Every test case references its REQ ID and scenario ID. High-priority scenarios are designed and executed first.'],
  ['Test Environment',k.env],['Test Data Requirements',k.data],
  ['Entry Criteria','- Requirements approved with all clarifications answered\n- Build deployed to staging and smoke-tested\n- Test data and accounts available'],
  ['Exit Criteria','- 100% of high-priority test cases executed\n- No open Critical or High defects\n- RTM shows every in-scope requirement covered'],
  ['Risks and Mitigation',k.risks],
  ['Roles and Responsibilities',`- ${ME()} (${S.settings.role}): test design, execution and defect reporting\n- QA Lead: reviews the plan and the sign-off\n- Product Owner: answers clarifications and accepts results\n- Developers: fix defects and keep unit tests green`],
  ['Estimated QA Effort',k.effort],
  ['Assumptions and Dependencies','- Estimates assume one QA engineer and a stable staging build.\n'+k.dep]].map(s=>({t:s[0],b:s[1]}));
}
function genScen(p){p.scen=(PACK[p.pack]||PACK.apex).scen.map(s=>({id:s[0],req:s[1],module:s[2],title:s[3],desc:s[4],type:s[5],pri:s[6]}))}
function genTc(p){
  p.tc=[];(PACK[p.pack]||PACK.apex).tc.forEach(t=>{p.tc.push({id:nextId(p.tc,'TC-'),req:t[0],ts:t[1],title:t[2],steps:t[3],exp:t[4],act:'',st:'Not tested',bug:'',auto:t[5],com:''})});
}

/* ---------- coverage (rule-based, never AI) ---------- */
function coverage(p){
  const rows=p.reqs.map(r=>{
    const tcs=p.tc.filter(t=>ids(t.req).includes(r.id)),sc=p.scen.filter(s=>ids(s.req).includes(r.id));
    const gap=sc.filter(s=>!p.tc.some(t=>t.ts===s.id));
    const status=!tcs.length?'Not Covered':gap.length?'Partially Covered':'Covered';
    return {r,tcs:tcs.map(t=>t.id),gap:gap.map(s=>s.id),status};
  });
  const c=rows.filter(x=>x.status==='Covered').length,pa=rows.filter(x=>x.status==='Partially Covered').length,n=rows.length;
  return {rows,total:n,covered:c,partial:pa,none:n-c-pa,pct:n?Math.round((c+pa*0.5)/n*100):0};
}

/* ---------- markdown ---------- */
const cell=s=>String(s||'').replace(/\|/g,'/').replace(/\n/g,'<br>');
const mdTable=(h,rows)=>`| ${h.join(' | ')} |\n|${h.map(()=>'---').join('|')}|\n`+rows.map(r=>`| ${r.map(cell).join(' | ')} |`).join('\n');
function toMd(p,k){
  const a=p.analysis;
  if(k==='overview')return `# Project Overview: ${p.name}\n\n**Objective:** ${a.objective}\n\n## Main functionalities\n${a.functions.map(f=>'- '+f).join('\n')}\n\n## Identified modules\n${[...new Set(p.reqs.map(r=>r.module))].map(m=>`- ${m}: ${p.reqs.filter(r=>r.module===m).map(r=>r.id).join(', ')}`).join('\n')}\n\n## Summary\n${a.summary}\n\nSource: ${a.source}`;
  if(k==='analysis')return `# Requirement Analysis Report: ${p.name}\n\nSource: ${a.source}\n\n## Requirement Inventory\n${mdTable(['REQ ID','Jira key','Feature','Module','Requirement Title','Description','Type','Status','Source'],p.reqs.map(r=>[r.id,r.ref||'—',featOf(p,r),r.module,r.title,r.desc,r.type,r.status,r.source]))}\n\n## Missing Information\n${a.missing.map(x=>`- ${x[0]}: ${x[1]}`).join('\n')||'- None found'}\n\n## Vague Statements\n${a.vague.map(x=>`- ${x[0]}: ${x[1]}`).join('\n')||'- None found'}\n\n## Conflicting Requirements\n${a.conflicts.map(x=>`- ${x[0]}: ${x[1]}`).join('\n')||'- None found'}\n\n## Edge Cases Not Covered\n${a.edges.map(x=>`- ${x[0]}: ${x[1]}`).join('\n')||'- None found'}\n\n## Clarification Questions\n${mdTable(['ID','REQ ID','Question','Answer','Status'],p.qs.map(q=>[q.id,q.req,q.q,q.answer||'—',q.status]))}`;
  if(k==='plan')return `# QA Test Plan: ${p.name}\n\n`+p.plan.map((s,i)=>`## ${i+1}. ${s.t}\n\n${s.b}`).join('\n\n');
  if(k==='scen'){const mods=[...new Set(p.scen.map(s=>s.module))];return `# Test Scenarios: ${p.name}\n\n`+mods.map(m=>`## ${m}\n\n${mdTable(['Scenario ID','REQ ID','Title','Description','Test Type','Priority'],p.scen.filter(s=>s.module===m).map(s=>[s.id,s.req,s.title,s.desc,s.type,s.pri]))}`).join('\n\n')}
  if(k==='tc')return `# Detailed Test Cases: ${p.name}\n\n`+mdTable(['Testcase ID','Stories covered','Test scenario','Test case','Test Steps','Expected res','Actual result','Status','Bug tickets','Automation','Comment'],p.tc.map(t=>[t.id,withRef(p,t.req),t.ts,t.title,t.steps,t.exp,t.act,t.st,t.bug,t.auto,t.com]));
  if(k==='rtm'){const c=coverage(p);return `# Requirement Traceability Matrix: ${p.name}\n\nCoverage: ${c.pct}% · ${c.covered} covered, ${c.partial} partially covered, ${c.none} not covered of ${c.total}.\n\n`+mdTable(['REQ ID','Jira key','Feature','Requirement','Module','Related Test Case IDs','Coverage Status'],c.rows.map(x=>[x.r.id,x.r.ref||'—',featOf(p,x.r),x.r.title,x.r.module,x.tcs.join(', ')||'—',x.status]))}
  return '';
}
function mdHtml(md){
  const inl=s=>esc(s).replace(/&lt;br&gt;/g,'<br>').replace(/\*\*(.+?)\*\*/g,'<b>$1</b>');
  const L=String(md||'').split('\n');let o='',i=0;
  while(i<L.length){const l=L[i];
    if(l.startsWith('|')){const b=[];while(i<L.length&&L[i].startsWith('|'))b.push(L[i++]);const rows=b.filter(r=>!/^\|[\s\-|:]+\|$/.test(r)).map(r=>r.slice(1,-1).split('|').map(c=>c.trim()));
      o+=`<div class="tw"><table><thead><tr>${rows[0].map(c=>`<th>${inl(c)}</th>`).join('')}</tr></thead><tbody>${rows.slice(1).map(r=>`<tr>${r.map(c=>`<td>${inl(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;continue}
    if(/^#{1,3} /.test(l)){const n=l.match(/^#+/)[0].length;o+=`<h${n}>${inl(l.slice(n+1))}</h${n}>`;i++;continue}
    if(/^- /.test(l)){o+='<ul>';while(i<L.length&&/^- /.test(L[i]))o+=`<li>${inl(L[i++].slice(2))}</li>`;o+='</ul>';continue}
    if(/^\d+\. /.test(l)){o+='<ol>';while(i<L.length&&/^\d+\. /.test(L[i]))o+=`<li>${inl(L[i++].replace(/^\d+\. /,''))}</li>`;o+='</ol>';continue}
    if(l.trim())o+=`<p>${inl(l)}</p>`;i++;
  }return o;
}

/* ---------- seed ---------- */
function seed(){
  const d=s=>new Date(s).toISOString();
  const apex=mkProject({id:'apex',name:'Apex Checkout',desc:'Cart, coupon, checkout, delivery and payment flow for the Apex web store.',client:'Apex Retail Ltd.',type:'E-commerce web application',start:'2026-11-24',status:'In Progress',pack:'apex',updated:d('2026-11-30T10:20:00'),
    files:[{id:uid(),name:'Apex_Checkout_BRD_v3.pdf',type:'PDF',date:d('2026-11-30T10:12:00'),status:'Ready',size:'1.2 MB'},{id:uid(),name:'checkout-user-stories.txt',type:'TXT',date:d('2026-11-30T10:14:00'),status:'Ready',size:'6 KB'}]});
  const sel=mkProject({id:'seller',name:'Seller Onboarding Portal',desc:'Registration, licence verification and store setup for marketplace sellers.',client:'Apex Retail Ltd.',type:'Web portal',start:'2026-11-10',status:'Completed',pack:'seller',updated:d('2026-11-26T16:40:00'),
    files:[{id:uid(),name:'Seller_Onboarding_SRS_v1.docx',type:'DOCX',date:d('2026-11-12T09:00:00'),status:'Ready',size:'410 KB'}]});
  const wish=mkProject({id:'wish',name:'Mobile Wishlist',desc:'Save-for-later wishlist in the customer mobile app.',client:'Apex Retail Ltd.',type:'Mobile application',start:'2026-12-08',status:'Not Started',updated:d('2026-11-29T12:00:00')});
  S={v:1,settings:{name:'Meghla',role:'QA Engineer',email:'meghla@apexretail.test',excel:true},projects:[apex,sel,wish],runs:[],activity:[],cur:'apex',r:{page:'dashboard',tab:'overview'},side:false};
  genAnalysis(sel);sel.qs.forEach(q=>{q.answer=q.sample;q.status='Answered'});sel.reqApproved=true;sel.plan=genPlan(sel);genScen(sel);genTc(sel);
  sel.tc[0].act='Account created, email received';sel.tc[0].st='Passed';sel.tc[2].st='Passed';
  const sd=(k,vs)=>{sel.docs[k]={id:uid(),versions:vs.map((v,i)=>({v:i+1,st:v[0],date:d(v[1]),by:v[2],appBy:v[3]||'',content:toMd(sel,k)}))}};
  sd('overview',[['Approved','2026-11-12T09:20:00','AI agent','Meghla']]);
  sd('analysis',[['Approved','2026-11-12T09:21:00','AI agent','Meghla']]);
  sd('plan',[['Approved','2026-11-14T11:00:00','AI agent','Meghla']]);
  sd('scen',[['Approved','2026-11-18T15:10:00','AI agent','Meghla']]);
  sd('tc',[['Superseded','2026-11-20T10:00:00','AI agent','Meghla'],['Approved','2026-11-25T14:30:00','AI agent','Meghla']]);
  sd('rtm',[['In Review','2026-11-26T16:40:00','RTM agent (rule-based)']]);
  const R=(a,pid,dt,stt,doc,v,dur)=>S.runs.push({id:uid(),agent:a,pid,date:d(dt),status:stt,doc,v,dur});
  R('Requirement Analysis Agent','seller','2026-11-12T09:20:00','Success','Requirement Analysis Report',1,'14 s');
  R('QA Planning Agent','seller','2026-11-14T10:55:00','Success','QA Test Plan',1,'22 s');
  R('Test Scenario Agent','seller','2026-11-18T15:05:00','Success','Test Scenario Document',1,'11 s');
  R('Test Case Generation Agent','seller','2026-11-20T09:58:00','Success','Detailed Test Cases',1,'31 s');
  R('Test Case Generation Agent','seller','2026-11-25T14:10:00','Success','Detailed Test Cases',2,'29 s');
  R('RTM & Traceability Agent','seller','2026-11-26T16:40:00','Success','Requirement Traceability Matrix',1,'<1 s');
  S.runs.reverse();
  [['seller','ok','Meghla approved Detailed Test Cases v2','2026-11-25T14:30:00'],['seller','gen','RTM recalculated: 4 of 4 requirements covered','2026-11-26T16:40:00'],['wish','info','Project Mobile Wishlist created','2026-11-29T12:00:00'],['apex','info','2 requirement files uploaded to Apex Checkout','2026-11-30T10:14:00']]
    .forEach(a=>S.activity.unshift({id:uid(),pid:a[0],kind:a[1],txt:a[2],d:d(a[3])}));
}
let warned=false;
function save(){syncStatuses();scheduleInputs();try{localStorage.setItem(LS,JSON.stringify(S))}catch(e){if(!warned){warned=true;setTimeout(()=>toast('This browser is not saving data. Changes will be lost when you refresh.','warn'),0)}}}
function load(){try{const s=JSON.parse(localStorage.getItem(LS));if(s&&s.v===1&&s.projects){S=s;return}}catch(e){}seed()}

/* ---------- gates ---------- */
function gate(p,k){
  if(k==='analyze')return hasReqText(p)?'':'Upload a readable requirement file or paste requirement text first.';
  if(k==='approveReq'){if(!p.analysis)return 'Run Requirement Analysis first.';if(p.reqApproved)return 'Requirements are already approved.';const o=openQ(p);return o?`${o} clarification question${o>1?'s are':' is'} still open. Answer every question before approving requirements.`:''}
  if(k==='plan')return flex(p)?(p.reqs.length?'':'QA Planning needs requirements. Run Requirement Analysis first.'):p.reqApproved?'':'QA Planning requires approved requirements. Answer all clarifications and approve requirements first.';
  if(k==='scen')return flex(p)?(p.reqs.length?'':'Test Scenarios need requirements. Run Requirement Analysis first.'):p.reqApproved?'':'Test Scenario generation requires approved requirements. Answer all clarifications and approve requirements first.';
  if(k==='tc')return flex(p)?(p.scen.length?'':'Test Cases need test scenarios. Generate them first.'):st(p,'scen')==='Approved'?'':'Test Case generation requires approved Test Scenarios.';
  if(k==='rtm')return p.reqs.length&&p.tc.length?'':'The RTM needs requirements and test cases.';
  return '';
}
const reviewGate=(p,k)=>{const s=st(p,k);return !s?'Generate the document first.':s==='Draft'?'':'Only Draft documents can be sent for review.'};
const UP={plan:p=>p.reqApproved?'':'Approve the requirements again first.',scen:p=>p.reqApproved?'':'Approve the requirements again first.',tc:p=>st(p,'scen')==='Approved'?'':'Approve the Test Scenarios first.',rtm:p=>st(p,'tc')==='Approved'?'':'Approve the Test Cases first.'};
const approveGate=(p,k)=>{const s=st(p,k),u=!flex(p)&&UP[k]&&UP[k](p);if(u&&s==='In Review')return u;return s==='In Review'?'':s==='Approved'?'This version is already approved.':'Send for review first. Documents move Draft → In Review → Approved.'};
function steps(p){
  const ds=k=>p.nr[k]?'Needs Review':st(p,k)==='Approved'?'Completed':cur(p,k)?'In Progress':'Not Started';
  return [['Upload Requirements',hasReqText(p)?'Completed':'Not Started','requirements'],
   ['Analyze',U.busy&&U.busy.pid===p.id&&U.busy.k==='analyze'?'In Progress':p.analysis?'Completed':'Not Started','requirements'],
   ['Clarify',p.reqApproved?'Completed':p.analysis?'In Progress':'Not Started','clarify'],
   ['QA Plan',ds('plan'),'plan'],['Test Scenarios',ds('scen'),'scen'],['Test Cases',ds('tc'),'tc'],
   ['RTM',p.nr.tc?'Needs Review':st(p,'tc')==='Approved'&&p.tc.length?'Completed':p.tc.length?'In Progress':'Not Started','rtm']];
}
const progress=p=>Math.round(steps(p).filter(s=>s[1]==='Completed').length/7*100);
function nextStep(p){
  const N=(tab,msg,act)=>({tab,msg,act});
  if(!hasReqText(p))return N('requirements','Add the requirement documents',{a:'tab',x:'requirements',l:'Upload requirements',icon:'upload'});
  if(!p.analysis)return N('requirements','Analyze the requirements',{a:'run',x:'analyze',l:'Analyze Requirements',cls:'ai',icon:'sparkles'});
  if(!p.reqApproved){const o=openQ(p);return o?N('clarify',`Answer ${o} clarification question${o>1?'s':''}`,{a:'tab',x:'clarify',l:'Answer questions',icon:'message-circle-question'}):N('clarify','Approve the requirements',{a:'approveReq',l:'Approve requirements',cls:'ok',icon:'badge-check'})}
  if(!cur(p,'plan'))return N('plan','Write QA Test Plan v1: scope, approach, risks and an effort estimate from the requirements',{a:'run',x:'plan',l:'Generate QA Test Plan',cls:'ai',icon:'sparkles'});
  if(p.nr.plan&&st(p,'tc')==='Approved')return N('plan','Update the QA Test Plan with the real number of test cases',{a:'tab',x:'plan',l:'Open QA Test Plan',icon:'refresh-cw'}); // the moment before execution
  for(const [k,l,g] of [['plan','QA Test Plan','plan'],['scen','Test Scenarios','scen'],['tc','Test Cases','tc']]){
    if(k==='plan'&&p.nr.plan)continue; // a plan made on estimates is updated once the test cases are approved (above)
    const c=cur(p,k);
    if(!c)return N(k,`Generate the ${l}`,{a:'run',x:g,l:'Generate '+l,cls:'ai',icon:'sparkles'});
    if(p.nr[k]&&c.st==='Approved')return N(k,`Check the ${l}: what it was built from changed after approval`,{a:'tab',x:k,l:'Review '+l,icon:'eye'});
    if(c.st==='Draft')return N(k,`Review the ${l} draft, then send it for review`,{a:'review',x:k,l:'Send for review',icon:'send',tab:true});
    if(c.st==='In Review')return N(k,`Approve the ${l}`,{a:'approve',x:k,l:'Approve '+l,cls:'ok',icon:'badge-check',tab:true});
  }
  const b=broken(p);if(b.tc.length||b.scen.length)return N('tc',`Fix ${b.tc.length+b.scen.length} item${b.tc.length+b.scen.length>1?'s':''} with broken links`,{a:'tab',x:b.tc.length?'tc':'scen',l:'Show items',icon:'unlink'});
  const c=coverage(p);if(c.none||c.partial)return N('rtm',`${c.none+c.partial} requirement${c.none+c.partial>1?'s are':' is'} not fully covered`,{a:'tab',x:'rtm',l:'Open RTM',icon:'grid-3x3'});
  return N('docs','All documents approved. Export the final set.',{a:'tab',x:'docs',l:'Open documents',icon:'folder-open'});
}
/* ---------- toasts, modal ---------- */
function toast(msg,kind='ok'){const el=document.createElement('div');el.className='toast '+kind;el.innerHTML=ic(kind==='ok'?'circle-check':kind==='bad'?'circle-alert':'triangle-alert')+`<div>${esc(msg)}</div>`;const tl=$('toasts');tl.appendChild(el);while(tl.children.length>3)tl.firstElementChild.remove();icons();setTimeout(()=>el.remove(),4200);
  if(kind==='ok'&&/approved/i.test(msg)){const r=el.getBoundingClientRect();burst(r.left+22,r.top+r.height/2)}}
function confirmBox(title,body,ok,fn,danger){U.modal={kind:'confirm',title,body,ok,fn,danger};renderModal()}
function closeModal(){U.modal=null;renderModal()}

/* ---------- actions ---------- */
const MSG={analyze:'Analyzing requirements and identifying potential gaps…',plan:'Drafting the QA Test Plan: real numbers for features with approved test cases, estimates for the rest…',scen:'Generating test scenarios grouped by module…',tc:'Generating detailed test cases from approved scenarios…'};
const AGENT={analyze:'Requirement Analysis Agent',plan:'QA Planning Agent',scen:'Test Scenario Agent',tc:'Test Case Generation Agent'};
function runAgent(p,k){
  if(U.busy||gate(p,k))return;
  const dk=k==='analyze'?'analysis':k,prev=cur(p,dk);
  const go=()=>{
    if(k==='analyze')return runAnalyze(p);
    if(k==='plan')return runPlan(p);
    if(k==='scen')return runScen(p);
    if(k==='tc')return runTc(p);
    U.busy={pid:p.id,k};render();
    const t0=Date.now();
    setTimeout(()=>{
      if(k==='analyze'){
        const changed=p.reqApproved||cur(p,'plan');
        genAnalysis(p);p.reqApproved=false;newVersion(p,'overview');newVersion(p,'analysis');
        if(changed){['plan','scen','tc'].forEach(x=>{if(cur(p,x))p.nr[x]=true});log(p,'warn',`Requirements re-analysed in ${p.name}: linked documents marked Needs Review`)}
        log(p,'gen',`Requirement Analysis Agent found ${p.reqs.length} requirements and ${p.qs.length} clarification questions in ${p.name}`);
      }else if(k==='plan'){p.plan=genPlan(p);newVersion(p,'plan');p.nr.plan=false;log(p,'gen',`QA Planning Agent drafted QA Test Plan v${cur(p,'plan').v} for ${p.name}`)}
      else if(k==='scen'){genScen(p);newVersion(p,'scen');p.nr.scen=false;log(p,'gen',`Test Scenario Agent generated ${p.scen.length} scenarios for ${p.name}`)}
      else if(k==='tc'){p.retired=[];genTc(p);newVersion(p,'tc');p.nr.tc=false;newVersion(p,'rtm','RTM agent (rule-based)');log(p,'gen',`Test Case Generation Agent generated ${p.tc.length} test cases (${p.tc[0].id} to ${p.tc[p.tc.length-1].id}) for ${p.name}`);
        S.runs.unshift({id:uid(),agent:'RTM & Traceability Agent',pid:p.id,date:now(),status:'Success',doc:DOCS.rtm[0],v:cur(p,'rtm').v,dur:'<1 s'})}
      const v=cur(p,dk);S.runs.unshift({id:uid(),agent:AGENT[k],pid:p.id,date:now(),status:'Success',doc:DOCS[dk][0],v:v.v,dur:((Date.now()-t0)/1000).toFixed(1)+' s (simulated)'});
      if(p.status==='Not Started')p.status='In Progress';
      U.busy=null;save();render();toast(`${DOCS[dk][0]} v${v.v} generated as Draft. Review it before approving.`);
    },1700);
  };
  const sf=k==='scen'?pickedFeat(p,'sfeat'):null;
  if(sf&&!p.reqs.some(r=>r.feature===sf.id))return toast(`${sf.name} has no requirements yet. Upload its file and analyse it first.`,'warn');
  if(k==='tc'&&p.scenInfo){const f=pickedFeat(p,'tfeat'),mine=f?p.scen.filter(s=>s.feat===f.id):p.scen,n=Math.ceil(mine.length/8);
    if(!mine.length)return toast(`${f.name} has no test scenarios yet. Generate its scenarios first.`,'warn');
    const done=p.tc.filter(t=>t.st!=='Not tested'&&(!f||t.feat===f.id)).length,others=f?p.tc.filter(t=>t.feat!==f.id).length:0;
    return confirmBox(f?`${prev?'Regenerate':'Generate'} test cases for ${f.name}?`:prev?'Regenerate test cases?':'Generate test cases?',`This uses ${n} AI request${n>1?'s':''} (one for every 8 scenarios)${n>3?' and can take a few minutes':''}.`+(prev?` The current version is kept in version history, and the new test cases become a new Draft version.`:'')+(others?` The other features' ${others} test case${others>1?'s are':' is'} copied unchanged, with their results.`:'')+(done?` The ${done} recorded result${done>1?'s':''} ${f?'for '+f.name+' ':''}${done>1?'stay':'stays'} in the current version and ${done>1?'are':'is'} not copied to the new one.`:''),prev?'Regenerate':'Generate',go)}
  if(prev&&(prev.st==='Approved'||prev.st==='In Review'))confirmBox(sf?`Regenerate the scenarios for ${sf.name}?`:`Regenerate ${DOCS[dk][0]}?`,`v${prev.v} is ${prev.st.toLowerCase()} and will be kept in version history as Superseded. The new output becomes v${prev.v+1} (Draft).${sf?` Only ${sf.name}'s scenarios are replaced; the other features' scenarios are copied unchanged.`:''}${k==='tc'?' Manual edits to test cases will be replaced.':''}${k==='analyze'?' Requirements will need approval again, and linked documents will be marked Needs Review.':''}`,'Regenerate',go);
  else go();
}
function sendReview(p,k){const g=k==='analysis'?(st(p,k)==='Draft'?'':'Only Draft documents can be sent for review.'):reviewGate(p,k);if(g)return toast(g,'warn');const c=cur(p,k);c.st='In Review';c.date=now();p.updated=now();log(p,'info',`${DOCS[k][0]} v${c.v} sent for review in ${p.name}`);save();render();toast(`${DOCS[k][0]} v${c.v} sent for review.`)}
function approveDoc(p,k){
  if(k==='analysis')return approveReq(p);
  const g=approveGate(p,k);if(g)return toast(g,'warn');const c=cur(p,k);
  confirmBox(`Approve ${DOCS[k][0]} v${c.v}?`,`You are approving as ${ME()}. Only a person can approve QA documents; the AI only drafts them.`,'Approve',async()=>{
    const call=ok=>k==='plan'&&p.planInfo?api.approvePlan(p.id,ok).then(r=>applyPlan(p,r)):k==='scen'&&p.scenInfo?api.approveScenarios(p.id,ok).then(r=>applyScen(p,r)):k==='tc'&&p.tcInfo?api.approveTestCases(p.id,ok).then(r=>applyTc(p,r)):Promise.resolve();
    const finish=()=>{c.st='Approved';c.appBy=ME();c.date=now();p.nr[k]=false;p.updated=now();
      if(k==='tc'&&cur(p,'rtm')){const r=cur(p,'rtm');r.content=toMd(p,'rtm')}
      if(steps(p).every(s=>s[1]==='Completed'))p.status='Completed';
      log(p,'ok',`${ME()} approved ${DOCS[k][0]} v${c.v} in ${p.name}`);save();render();toast(`${DOCS[k][0]} v${c.v} approved.`)};
    try{await call(false)}catch(err){
      if(askAccept(err,'Approve anyway?',async()=>{try{await call(true)}catch(e){return toast(e.message,'bad')}finish()}))return;
      return toast(err.message,'bad')}
    finish()});
}
function approveReq(p){
  const g=gate(p,'approveReq');if(g)return toast(g,'warn');
  confirmBox('Approve requirements?',`All ${p.qs.length} clarification questions are answered. Approving as ${ME()} locks the answers into Requirement Analysis v${cur(p,'analysis').v} and unlocks QA Planning.`,'Approve requirements',async()=>{
    try{await api.approveRequirements(p.id);await loadWorkspace(p);await refreshReview(p)}catch(err){return toast(err.message,'bad')}
    const a=cur(p,'analysis');a.content=toMd(p,'analysis');a.st='Approved';a.appBy=ME();a.date=now();const o=cur(p,'overview');if(o&&o.st!=='Approved'){o.st='Approved';o.appBy=ME()}
    p.updated=now();log(p,'ok',`${ME()} approved requirements for ${p.name}`);save();render();toast('Requirements approved. QA Planning is unlocked.')});
}
/* Needs Review is decided by the server (it compares each requirement's fingerprint), so after any requirement
   change ask it again instead of guessing here. Outputs that exist only in this browser keep the old local flag.
   Returns the outputs that need review. */
const INFO={plan:'planInfo',scen:'scenInfo',tc:'tcInfo'};
async function refreshReview(p){
  try{await loadPlan(p);await loadScen(p);await loadTc(p)}catch(e){} // a failed refresh leaves the last known state
  ['plan','scen','tc'].forEach(x=>{if(cur(p,x)&&!p[INFO[x]])p.nr[x]=true});
  return ['plan','scen','tc'].filter(x=>cur(p,x)&&p.nr[x]);
}
function reqChanged(p,why){
  const wasApproved=p.reqApproved;p.reqApproved=false;
  const a=cur(p,'analysis');if(a.st==='Approved'||a.st==='In Review')newVersion(p,'analysis',ME());else{a.content=toMd(p,'analysis');a.date=now();a.by=ME()}
  refreshReview(p).then(flagged=>{
    log(p,'warn',`${why} in ${p.name}${flagged.length?': '+flagged.map(x=>DOCS[x][1]).join(', ')+' need review':''}`);
    if(wasApproved||flagged.length)toast(`${flagged.length?flagged.map(x=>DOCS[x][1]).join(', ')+' need review. ':''}Approve the requirements again to continue.`,'warn');
    save();render();
  });
}
function touched(p,k){
  const c=cur(p,k);
  if(c.st==='Approved'||c.st==='In Review'){newVersion(p,k,ME());toast(`v${c.v} is kept unchanged. Your change is saved as v${c.v+1} (Draft).`,'warn')}
  else{c.content=toMd(p,k);c.date=now();c.by=ME()}
  if(k==='scen'&&cur(p,'tc'))p.nr.tc=true;
  if(k==='tc'||k==='scen'){const r=cur(p,'rtm');if(r){if(r.st==='Approved'||r.st==='In Review')newVersion(p,'rtm','RTM agent (rule-based)');else{r.content=toMd(p,'rtm');r.date=now()}}}
  p.updated=now();
}

/* ---------- exports ---------- */
let XL=null;
function loadXlsx(){return XL||(XL=new Promise((res,rej)=>{if(window.XLSX)return res(window.XLSX);const s=document.createElement('script');s.src='https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js';s.onload=()=>res(window.XLSX);s.onerror=()=>{XL=null;rej(new Error('load'))};document.head.appendChild(s)}))}
async function saveFile(name,data){
  try{
    if(window.claude&&window.claude.use){const dl=await window.claude.use('downloads');if(!dl){toast('File downloads are not available in this view. Use Copy Markdown instead.','warn');return}
      await dl.save({filename:name,data});toast(`Saved ${name}`);return}
    const url=URL.createObjectURL(new Blob([data]));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);toast(`Downloaded ${name}`);
  }catch(e){toast(e&&e.code==='declined'?'Download cancelled.':'The file could not be saved here.','bad')}
}
const slug=s=>s.replace(/[^a-z0-9]+/gi,'_');
function exportMd(p,k,v){const ver=v||cur(p,k);saveFile(`${slug(p.name)}_${slug(DOCS[k][0])}_v${ver.v}.md`,ver.content)}
function sheetRows(p,k){
  if(k==='tc')return [['Testcase ID','Stories covered','Test scenario','Test case','Test Steps','Expected res','Actual result','Status','Bug tickets','Automation','Comment'],...p.tc.map(t=>[t.id,withRef(p,t.req),t.ts,t.title,t.steps,t.exp,t.act,t.st,t.bug,t.auto,t.com])];
  if(k==='scen')return [['Scenario ID','REQ ID','Module','Title','Description','Test Type','Priority'],...p.scen.map(s=>[s.id,withRef(p,s.req),s.module,s.title,s.desc,s.type,s.pri])];
  if(k==='rtm'){const c=coverage(p);return [['REQ ID','Jira key','Feature','Requirement','Module','Related Test Case IDs','Coverage Status'],...c.rows.map(x=>[x.r.id,x.r.ref,featOf(p,x.r),x.r.title,x.r.module,x.tcs.join(', '),x.status]),[],['Coverage',c.pct+'%'],['Covered',c.covered],['Partially Covered',c.partial],['Not Covered',c.none]]}
  if(k==='analysis')return [['REQ ID','Jira key','Feature','Module','Requirement Title','Description','Type','Status','Source'],...p.reqs.map(r=>[r.id,r.ref,featOf(p,r),r.module,r.title,r.desc,r.type,r.status,r.source])];
  return null;
}
async function exportXlsx(p,k){
  if(k==='tc'&&p.tcInfo){window.location.href=api.testCasesExcelUrl(p.id);toast(ownFmt(p)?`Downloading the test cases in your format (${p.tcFormat.name}).`:'Downloading the test cases as Excel.');return}
  try{const X=await loadXlsx();const wb=X.utils.book_new();const rows=sheetRows(p,k);const ws=X.utils.aoa_to_sheet(rows);ws['!cols']=rows[0].map((h,i)=>({wch:Math.min(48,Math.max(10,...rows.map(r=>String(r[i]==null?'':r[i]).split('\n')[0].length)))}));
    X.utils.book_append_sheet(wb,ws,DOCS[k][1].slice(0,30));const out=X.write(wb,{bookType:'xlsx',type:'array'});
    await saveFile(`${slug(p.name)}_${slug(DOCS[k][1])}_v${cur(p,k).v}.xlsx`,out);
  }catch(e){toast('The Excel library could not load. Check the connection and try again.','bad')}
}
function copyText(t,msg){try{navigator.clipboard.writeText(t).then(()=>toast(msg||'Copied'),()=>toast('Copy was blocked by the browser.','bad'))}catch(e){toast('Copy was blocked by the browser.','bad')}}

/* ---------- small UI pieces ---------- */
const btn=(label,a,o={})=>{const dis=o.why?'disabled':'';const b=`<button class="btn ${o.cls||''}" data-a="${a}" ${o.x!=null?`data-x="${esc(o.x)}"`:''} ${dis} ${!label&&o.tip?`aria-label="${esc(o.tip)}"`:''}>${o.icon?ic(o.icon):''}${label||(o.tip?`<span class="sr">${esc(o.tip)}</span>`:'')}</button>`;return o.why||o.tip?`<span class="tip" data-tip="${esc(o.why||o.tip)}" tabindex="${o.why?0:-1}">${b}</span>`:b};
const gateBox=(msg,kind='')=>`<div class="gate ${kind}">${ic(kind==='info'?'info':kind==='okk'?'circle-check':kind==='red'?'circle-alert':'lock')}<div>${msg}</div></div>`;
const empty=(icon,title,text,action='')=>`<div class="empty"><div class="ei">${ic(icon)}</div><h3>${title}</h3><p>${text}</p>${action}</div>`;
const loading=p=>U.busy&&U.busy.pid===p.id?`<div class="load"><div class="spin"></div><div><b>${AGENT[U.busy.k]} is working</b><div>${MSG[U.busy.k]}</div></div></div>`:'';
const searchBox=(key,ph)=>`<div class="search">${ic('search')}<input id="s-${key}" data-q="${key}" value="${esc(U.q[key]||'')}" placeholder="${ph}" aria-label="${ph}"></div>`;
const sel=(key,opts,label)=>`<select id="f-${key}" data-q="${key}" aria-label="${label}"><option value="">${label}: All</option>${opts.map(o=>`<option ${U.q[key]===o?'selected':''}>${esc(o)}</option>`).join('')}</select>`;
const match=(obj,key)=>{const q=(U.q[key]||'').toLowerCase();return !q||Object.values(obj).join(' ').toLowerCase().includes(q)};
function lifeBtn(p,k){
  const c=cur(p,k);if(!c)return '';
  if(k==='analysis')return p.reqApproved?'':btn('Approve requirements','approve',{cls:'ok',x:k,icon:'badge-check',why:gate(p,'approveReq')});
  if(c.st==='Draft')return btn('Send for review','review',{x:k,icon:'send',tip:'Step 1 of 2: a reviewer checks the draft'});
  if(c.st==='In Review')return btn('Approve','approve',{cls:'ok',x:k,icon:'badge-check',why:approveGate(p,k)});
  return '';
}
function docActions(p,k,o={}){
  const c=cur(p,k);if(!c)return '';
  return `<div class="ch-meta">${badge(c.st)}${p.nr[k]?badge('Needs Review'):''}<span class="note">v${c.v} · ${fdt(c.date)}</span></div>
  <div class="ch-act push">${o.extra||''}${lifeBtn(p,k)}${btn('','doc',{cls:'sec only',x:k,icon:'history',tip:'Open with version history'})}${btn('','md',{cls:'sec only',x:k,icon:'file-down',tip:'Export Markdown'})}${sheetRows(p,k)?btn('','xlsx',{cls:'sec only',x:k,icon:'sheet',tip:'Export Excel'}):''}</div>`;
}
/* broken links: things pointing at deleted requirements or scenarios */
function broken(p){
  const R=new Set(p.reqs.map(r=>r.id)),T=new Set(p.scen.map(s=>s.id));
  return {scen:p.scen.filter(s=>ids(s.req).some(x=>!R.has(x))).map(s=>s.id),tc:p.tc.filter(t=>(t.ts&&!T.has(t.ts))||ids(t.req).some(x=>!R.has(x))).map(t=>t.id)};
}
const tsCell=t=>t.link&&t.link.state==='none'?'<span class="note" title="Imported: not linked to a scenario yet">Not linked</span>':esc(t.ts);
const brokenBadge='<span class="badge b-bad" title="Links to a deleted requirement or scenario">Broken link</span>';
/* ---------- sidebar & frame ---------- */
function sidebar(){
  const r=S.r,run=r.page==='ws'&&P()&&P().tool;
  const item=(lbl,icon,page,tab,cnt)=>{const on=tab?r.page===page&&r.tab===tab||run===tab:page==='projects'?r.page==='projects'||(r.page==='ws'&&['overview','docs'].includes(r.tab)):r.page===page;
    return `<button class="nav" data-a="go" data-x="${page}${tab?':'+tab:''}" aria-current="${on}" title="${lbl}">${ic(icon)}<span>${lbl}</span>${cnt?`<em class="cnt">${cnt}</em>`:''}</button>`};
  return `<aside class="side"><div class="logo"><div class="mark">${ic('shield-check')}</div><span>Qlarity</span>${LIVE()?'<img class="lg-full" src="assets/img/logo-full.png" alt="Qlarity"><img class="lg-q" src="assets/img/logo-q.png" alt="Qlarity">':''}</div>
  <div class="grp"><h4>Workspace</h4>${item('Dashboard','layout-dashboard','dashboard')}${item('Projects','folder-kanban','projects')}</div>
  <div class="grp"><h4>QA Tools · use on their own</h4>${Object.entries(TOOLS).map(([k,t])=>item(t[0],t[1],'tool',k,S.projects.filter(q=>q.tool===k).length||'')).join('')}</div>
  <div class="grp"><h4>AI Workspace</h4>${item('AI Agents','bot','agents')}${item('Agent History','history','history')}</div>
  <div class="grp"><h4>Documentation</h4>${item('Document Library','library','library')}${item('Templates','layout-template','templates')}</div>
  <div class="grp"><h4>Other</h4>${item('Settings','settings','settings')}${item('Help & Support','life-buoy','help')}</div>
  <div class="me"><div class="av">${esc(ME().slice(0,1))}</div><div><b>${esc(ME())}</b><small>${esc(S.settings.role)}</small><br><button data-a="go" data-x="settings">Profile settings</button></div></div></aside>`;
}
const PAGES={tool:'QA Tools',dashboard:'Dashboard',projects:'Projects',agents:'AI Agents',history:'Agent History',library:'Document Library',templates:'Templates',settings:'Settings',help:'Help & Support'};
function crumbs(){
  const r=S.r,p=P();
  if(r.page==='tool')return `<span>QA Tools</span>${ic('chevron-right')}<b>${TOOLS[r.tab]?TOOLS[r.tab][0]:''}</b>`;
  if(r.page==='ws'&&p.tool)return `<button data-a="go" data-x="tool:${p.tool}">${TOOLS[p.tool][0]}</button>${ic('chevron-right')}<span>${esc(p.name)}</span>${ic('chevron-right')}<b>${TABS.find(t=>t[0]===r.tab)[1]}</b>`;
  if(r.page==='ws')return `<button data-a="go" data-x="projects">Projects</button>${ic('chevron-right')}<button data-a="go" data-x="ws:overview">${esc(p.name)}</button>${ic('chevron-right')}<b>${TABS.find(t=>t[0]===r.tab)[1]}</b>`;
  const grp={dashboard:'Workspace',projects:'Workspace',agents:'AI Workspace',history:'AI Workspace',library:'Documentation',templates:'Documentation',settings:'Other',help:'Other'}[r.page];
  return `<span>${grp}</span>${ic('chevron-right')}<b>${PAGES[r.page]}</b>`;
}

/* ---------- pages ---------- */
const V={};
V.dashboard=()=>{
  const ps=REAL(),all=ps.flatMap(p=>DOC_ORDER.map(k=>cur(p,k)).filter(Boolean));
  const h=new Date().getHours(),greet=h<12?'Good morning':h<17?'Good afternoon':'Good evening';
  const k=[['Total Projects',ps.length,'folder-kanban'],['Active Projects',ps.filter(p=>p.status==='In Progress').length,'activity'],['Total Requirements',ps.reduce((a,p)=>a+p.reqs.length,0),'file-text'],['Total Test Cases',ps.reduce((a,p)=>a+p.tc.length,0),'list-checks'],['Open Clarifications',ps.reduce((a,p)=>a+openQ(p),0),'message-circle-question'],['Docs Awaiting Approval',all.filter(v=>v.st==='In Review').length,'hourglass']];
  const act=S.activity.slice(0,6),gen=S.activity.filter(a=>a.kind==='gen').slice(0,5),apr=S.activity.filter(a=>a.kind==='ok').slice(0,5);
  const li=a=>`<li><span class="dot ${a.kind==='gen'?'gen':a.kind==='ok'?'ok':a.kind==='warn'?'warn':''}"></span><span>${esc(a.txt)}</span><time>${fdt(a.d)}</time></li>`;
  return `<div class="ph"><div><h1>${greet}, ${esc(ME())}</h1><p class="sub">${new Date().toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long',year:'numeric'})} · Here is where your QA documentation stands.</p></div>${btn('Create New Project','newProject',{icon:'plus'})}</div>
  <div class="kpis" style="--n:6">${k.map(x=>kpi(x[0],x[1],x[2],{tone:x[0]==='Open Clarifications'&&x[1]?'warn':''})).join('')}</div>
  <div class="grid2"><div class="stack">
   <div class="card"><div class="card-h"><h2>Projects</h2><button class="lnk push" data-a="go" data-x="projects">View all</button></div>${ps.map(projectRow).join('')}</div>
   <div class="card"><div class="card-h"><h2>Recent activity</h2></div><ul class="list">${act.map(li).join('')||'<li class="note">No activity yet.</li>'}</ul></div>
  </div><div class="stack">
   <div class="card"><div class="card-h"><h2>Quick actions</h2></div><div class="qa">
    <button data-a="newProject">${ic('folder-plus')}Create Project</button><button data-a="go" data-x="ws:requirements">${ic('upload')}Upload Requirements</button>
    <button data-a="go" data-x="ws:requirements">${ic('sparkles')}Analyze Requirements</button><button data-a="go" data-x="ws:plan">${ic('clipboard-list')}Generate Test Plan</button></div></div>
   <div class="card"><div class="card-h"><h2>Recently generated</h2></div><ul class="list">${gen.map(li).join('')||'<li class="note">Nothing generated yet. Run an agent from a project.</li>'}</ul></div>
   <div class="card"><div class="card-h"><h2>Recent approvals</h2></div><ul class="list">${apr.map(li).join('')||'<li class="note">No approvals yet.</li>'}</ul></div>
  </div></div><p class="foot-note">Prototype with sample data. AI agents are simulated; nothing is sent to a model.</p>`;
};
function projectCard(p){
  const done=DOC_ORDER.filter(k=>st(p,k)==='Approved').length;
  return `<div class="card pcard"><div class="row" style="justify-content:space-between;flex-wrap:nowrap"><h3>${esc(p.name)}</h3>${badge(p.status)}</div><p>${esc(p.desc)}</p>
  <div class="meta"><span><b>${p.reqs.length}</b> requirements</span><span><b>${p.tc.length}</b> test cases</span><span><b>${done}/6</b> docs approved</span></div>
  <div><div class="prog-l"><span>Lifecycle progress</span><span class="mono">${progress(p)}%</span></div><div class="bar"><div style="width:${progress(p)}%"></div></div></div>
  <div class="foot"><span class="note">Updated ${fd(p.updated)}</span><span class="row" style="gap:6px;flex-wrap:nowrap">${btn('','delProject',{cls:'danger sm only',x:p.id,icon:'trash-2',tip:'Delete project'})}${btn('Open Project','open',{cls:'sec sm',x:p.id,icon:'arrow-right'})}</span></div></div>`;
}
function projectRow(p){
  const done=DOC_ORDER.filter(k=>st(p,k)==='Approved').length;
  return `<div class="prow"><div><div class="ph-t"><h3>${esc(p.name)}</h3>${badge(p.status)}</div><p>${esc(p.desc)}</p><div class="meta" style="margin-top:6px"><span><b>${p.reqs.length}</b> requirements</span><span><b>${p.tc.length}</b> test cases</span><span><b>${done}/6</b> docs approved</span></div></div>
  <div><div class="prog-l"><span>Progress</span><span class="mono">${progress(p)}%</span></div><div class="bar"><div style="width:${progress(p)}%"></div></div><div class="note" style="margin-top:6px">Updated ${fd(p.updated)}</div></div>
  <div class="row" style="gap:6px;flex-wrap:nowrap">${btn('','delProject',{cls:'danger sm only',x:p.id,icon:'trash-2',tip:'Delete project'})}${btn('Open Project','open',{cls:'sec sm',x:p.id,icon:'arrow-right'})}</div></div>`;
}
/* New theme: the Projects page, calm and simple. A card per project: an icon in the project's colour, its resources
   (requirements, test cases, documents waiting for review), QA progress and when it changed. The list view shows the same in one row */
const pcol=p=>[...String(p.id)].reduce((h,c)=>(h*31+c.charCodeAt(0))%997,7)%7+1;
const PICON=[[/mobile|ios|android/i,'smartphone'],[/api|backend|service/i,'server'],[/commerce|shop/i,'shopping-cart'],[/portal/i,'layout-panel-left'],[/web/i,'monitor'],[/desktop|enterprise/i,'boxes']];
const picon=p=>(PICON.find(x=>x[0].test(p.type||''))||[0,'folder'])[1];
const preview=p=>DOC_ORDER.filter(k=>st(p,k)==='In Review').length;
function ago(d){if(!d)return '—';const m=Math.round((Date.now()-new Date(d))/60000);if(m<1)return 'just now';if(m<60)return `${m} minute${m===1?'':'s'} ago`;
  const h=Math.round(m/60);if(h<24)return `${h} hour${h===1?'':'s'} ago`;const dd=Math.round(h/24);return dd===1?'yesterday':dd<7?`${dd} days ago`:fd(d)}
const ptile=p=>`<span class="ptile" aria-hidden="true">${ic(picon(p))}</span>`;
const pname=p=>`<div class="pname"><button class="lnk" data-a="open" data-x="${p.id}" title="${esc(p.name)}">${esc(p.name)}</button><span>${esc(p.type||'Project')}${p.client?' · '+esc(p.client):''}</span></div>`;
const pbar=(p,i)=>`<div class="pbar" role="progressbar" aria-label="QA progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${progress(p)}"><div style="width:${progress(p)}%;--i:${i}"></div></div>`;
const pbin=p=>btn('','delProject',{cls:'sm only pdel',x:p.id,icon:'trash-2',tip:'Delete project'});
function projectCardNew(p,i){
  const k=pcol(p);
  return `<article class="card pc" style="--pc:var(--c${k});--pt:var(--t${k});--i:${i}">
   <div class="pc-top">${ptile(p)}${pname(p)}${badge(p.status)}</div>
   <div class="pc-res"><h4>Project resources</h4>
    <div><span>Requirements</span><b>${p.reqs.length}</b></div><div><span>Test cases</span><b>${p.tc.length}</b></div><div><span>Pending reviews</span><b>${preview(p)}</b></div></div>
   <div class="pc-prog"><div><h4>QA progress</h4><b>${progress(p)}%</b></div>${pbar(p,i)}</div>
   <div class="pc-foot"><span>Updated ${ago(p.updated)}</span><span class="pc-act">${pbin(p)}<button class="lnk pview" data-a="open" data-x="${p.id}">View project <span aria-hidden="true">→</span></button></span></div></article>`;
}
function projectLineNew(p,i){
  const k=pcol(p);
  return `<div class="card pl" data-a="open" data-x="${p.id}" style="--pc:var(--c${k});--pt:var(--t${k});--i:${i}">${ptile(p)}${pname(p)}<div class="pl-st">${badge(p.status)}</div>
   <div class="pl-n"><span>Requirements</span><b>${p.reqs.length}</b></div><div class="pl-n"><span>Test cases</span><b>${p.tc.length}</b></div><div class="pl-n"><span>Pending reviews</span><b>${preview(p)}</b></div>
   <div class="pl-prog"><div><h4>QA progress</h4><b>${progress(p)}%</b></div>${pbar(p,i)}</div>${pbin(p)}</div>`;
}
function projectsNew(list){
  return `<div class="ph"><div><span class="eyebrow">QA workspace</span><h1>Projects</h1><p class="sub">Manage your projects and keep quality work moving.</p></div>${btn('Create New Project','newProject',{icon:'plus'})}</div>
  <div class="tools">${searchBox('proj','Search projects')}${sel('pst',['Not Started','In Progress','On Hold','Completed'],'Status')}
  <div class="seg push"><button data-a="view" data-x="cards" aria-pressed="${U.view==='cards'}" title="Card view" aria-label="Card view">${ic('layout-grid')}</button><button data-a="view" data-x="list" aria-pressed="${U.view==='list'}" title="List view" aria-label="List view">${ic('list')}</button></div></div>
  <p class="pcount">Showing ${list.length} project${list.length===1?'':'s'}</p>
  ${!list.length?`<div class="card">${empty('search-x','No projects match','Try another search or clear the status filter.')}</div>`:U.view==='cards'?`<div class="pgrid">${list.map(projectCardNew).join('')}</div>`:`<div class="plist">${list.map(projectLineNew).join('')}</div>`}`;
}
V.projects=()=>{
  const list=REAL().filter(p=>match({n:p.name,d:p.desc,c:p.client},'proj')&&(!U.q.pst||p.status===U.q.pst));
  if(LIVE())return projectsNew(list);
  return `<div class="ph"><div><h1>Projects</h1><p class="sub">${REAL().length} projects · each has its own requirements, documents and history.</p></div>${btn('Create New Project','newProject',{icon:'plus'})}</div>
  <div class="tools">${searchBox('proj','Search projects')}${sel('pst',['Not Started','In Progress','On Hold','Completed'],'Status')}
  <div class="seg push"><button data-a="view" data-x="cards" aria-pressed="${U.view==='cards'}" title="Card view">${ic('layout-grid')}</button><button data-a="view" data-x="list" aria-pressed="${U.view==='list'}" title="List view">${ic('list')}</button></div></div>
  ${!list.length?`<div class="card">${empty('search-x','No projects match','Try another search or clear the status filter.')}</div>`:U.view==='cards'?`<div class="grid3">${list.map(projectCard).join('')}</div>`:
  `<div class="card"><div class="tw"><table><thead><tr><th>Project</th><th>Client</th><th>Type</th><th>Status</th><th>Requirements</th><th>Test cases</th><th>Progress</th><th>Last updated</th><th></th></tr></thead><tbody>
  ${list.map(p=>`<tr><td><b>${esc(p.name)}</b><div class="note">${esc(p.desc)}</div></td><td>${esc(p.client)}</td><td>${esc(p.type)}</td><td>${badge(p.status)}</td><td class="mono">${p.reqs.length}</td><td class="mono">${p.tc.length}</td><td class="nw">${progress(p)}%</td><td class="nw">${fd(p.updated)}</td><td class="act">${btn('Open','open',{cls:'sec sm',x:p.id})}${btn('','delProject',{cls:'danger sm only',x:p.id,icon:'trash-2',tip:'Delete project'})}</td></tr>`).join('')}</tbody></table></div></div>`}`;
};
/* New theme: the 7 steps as a journey. Each step has its own colour and icon, a plain-words hint, and the next one is marked */
const STEP_ICON=['upload','sparkles','message-circle-question','clipboard-list','list-tree','list-checks','grid-3x3'];
const STEP_HINT=['Add your requirement files','The AI reads and sorts them','Answer the open questions','Plan the scope and effort','Decide what to test','Write how to test it','Check nothing is missed'];
const STEP_WORD={Completed:'Done','In Progress':'In progress','Not Started':'To do','Needs Review':'Check again'};
function journey(p){
  const s=steps(p),done=s.filter(x=>x[1]==='Completed').length,nx=s.findIndex(x=>x[1]!=='Completed');
  return `<div class="card jr"><div class="jr-h"><div><b>Your progress</b><span>${done===7?'All 7 steps done. Nice work!':`${done} of 7 steps done${nx>=0?` · next: ${s[nx][0]}`:''}`}</span></div>
   <div class="jr-bar" role="progressbar" aria-label="Steps done" aria-valuemin="0" aria-valuemax="7" aria-valuenow="${done}"><div style="width:${done/7*100}%;background-size:${done?700/done:100}% 100%"></div></div></div>
   <ol class="jr-list">${s.map((x,i)=>{const now=i===nx,c=x[1]==='Completed'?'c':x[1]==='Needs Review'?'r':now?'now':x[1]==='In Progress'?'p':'';
    const word=now&&x[1]!=='Needs Review'?'Next up':STEP_WORD[x[1]];
    return `<li><button class="js ${c}" style="--c:var(--c${i+1});--ct:var(--t${i+1})" data-a="tab" data-x="${x[2]}" aria-label="Step ${i+1}, ${x[0]}: ${word}"><span class="ji">${ic(x[1]==='Completed'?'check':x[1]==='Needs Review'?'triangle-alert':STEP_ICON[i])}</span><small>Step ${i+1}</small><b>${x[0]}</b><em>${STEP_HINT[i]}</em><span class="jst">${word}</span></button></li>`}).join('')}</ol></div>`;
}
const dropArt=()=>NEWT()?`<svg class="drop-ants" aria-hidden="true"><defs><linearGradient id="dropg" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#2F8CEB"/><stop offset=".5" stop-color="#5B4BE0"/><stop offset="1" stop-color="#EF4B5F"/></linearGradient></defs><rect x="1" y="1" rx="17"/></svg><div class="drop-art" aria-hidden="true"><span class="fc f1"><i>PDF</i></span><span class="fc f2"><i>DOCX</i></span><span class="fc f3"><i>TXT</i></span><span class="up">${ic('arrow-up')}</span></div>`:ic('upload-cloud');
function nextBar(p){
  if(U.busy&&U.busy.pid===p.id)return '';
  const n=nextStep(p),a=n.act,g=a.a==='run'?gate(p,a.x):a.a==='approveReq'?gate(p,'approveReq'):a.a==='approve'?approveGate(p,a.x):'';
  const k=NEWT()?({requirements:hasReqText(p)||p.analysis?1:0,clarify:2,plan:3,scen:4,tc:5,rtm:6}[n.tab]??0):0;
  return `<div class="next"${NEWT()?` style="--c:var(--c${k+1});--ct:var(--t${k+1})"`:''}>${NEWT()?`<span class="nx-i">${ic(STEP_ICON[k])}</span>`:''}<div><span class="lbl">Next step${NEWT()?` · step ${k+1} of 7`:''}</span><b>${esc(n.msg)}</b></div>${a.tab&&S.r.tab!==n.tab?btn('Open','tab',{cls:'sec',x:n.tab}):''}${a.a==='tab'&&a.x===S.r.tab&&S.r.page==='ws'?'<span class="lbl">You are here</span>':btn(a.l,a.a,{cls:a.cls||'',x:a.x,icon:a.icon,why:g})}</div>`;
}
V.ws=()=>{
  const p=P(),t=S.r.tab;
  return `<div class="ph"><div><div class="ph-t"><h1>${esc(p.name)}</h1>${badge(p.status)}</div><p class="sub">${esc(p.desc)}</p>
   <div class="meta"><span>${esc(p.client)}</span><span>${esc(p.type)}</span><span>Started ${fd(p.start)}</span><span>Last updated ${fdt(p.updated)}</span></div></div>
   ${btn('Project settings','editProject',{cls:'sec',icon:'settings-2'})}</div>
  ${p.tool?`<div class="gate" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">${ic(TOOLS[p.tool][1])}<span>Made with the <b>${TOOLS[p.tool][0]}</b> tool. It is kept in that tool's history, not in Projects. Everything here works as in a project: edit, export, or go on to the next step.</span><span class="push row" style="gap:8px">${btn('Back to '+TOOLS[p.tool][0],'go',{cls:'sec sm',x:'tool:'+p.tool,icon:'arrow-left'})}${btn('Move into a project','toolMove',{cls:'sm',x:p.id,icon:'folder-input'})}</span></div>`:''}
  ${NEWT()&&!p.tool?journey(p):''}<div class="card" ${p.tool||NEWT()?'style="display:none"':''}><div class="steps">${steps(p).map((s,i)=>`<button class="st ${s[1]==='Completed'?'c':s[1]==='In Progress'?'p':s[1]==='Needs Review'?'r':''}" data-a="tab" data-x="${s[2]}"><span class="n">${s[1]==='Completed'?ic('check'):s[1]==='Needs Review'?'!':i+1}</span><b>${s[0]}</b><small>${s[1]}</small></button>`).join('')}</div></div>
  ${p.tool?'':nextBar(p)}
  <div class="tabs" role="tablist">${TABS.map(x=>`<button class="tab" role="tab" aria-selected="${t===x[0]}" data-a="tab" data-x="${x[0]}">${ic(x[2])}${x[1]}${x[0]==='clarify'&&openQ(p)?` <span class="badge b-warn">${openQ(p)}</span>`:''}${['plan','scen','tc'].includes(x[0])&&p.nr[x[0]]?` <span class="badge b-warn">!</span>`:''}</button>`).join('')}</div>
  ${T[t](p)}`;
};
const T={};
T.overview=p=>{
  return `<div class="grid2"><div class="stack">
  <div class="card"><div class="card-h"><h2>Documents</h2></div><div class="tw"><table><thead><tr><th>Document</th><th>Version</th><th>Status</th><th>Last updated</th></tr></thead><tbody>
  ${DOC_ORDER.map(k=>{const c=cur(p,k);return `<tr><td>${c?`<button class="lnk" data-a="doc" data-x="${k}">${DOCS[k][0]}</button>`:DOCS[k][0]}</td><td>${c?'v'+c.v:'—'}</td><td>${c?badge(c.st)+(p.nr[k]?' '+badge('Needs Review'):''):badge('Not Started')}</td><td class="nw">${c?fdt(c.date):'—'}</td></tr>`}).join('')}</tbody></table></div></div></div>
  <div class="stack"><div class="card"><div class="card-h"><h2>Summary</h2></div><div class="pad" style="display:grid;gap:10px">
  ${[['Requirements',p.reqs.length],['Open clarifications',openQ(p)],['Test scenarios',p.scen.length],['Test cases',p.tc.length],['RTM coverage',p.tc.length?coverage(p).pct+'%':'—']].map(x=>`<div class="row" style="justify-content:space-between"><span class="why">${x[0]}</span><b class="mono">${x[1]}</b></div>`).join('')}</div></div>
  <div class="card"><div class="card-h"><h2>Source documents</h2><button class="lnk push" data-a="tab" data-x="requirements">Manage</button></div><ul class="list files">${p.files.map(f=>`<li>${ic('file-text')}<span>${esc(f.name)}</span><time>${esc(f.type)}</time></li>`).join('')||'<li class="note">No files uploaded yet.</li>'}${p.pasted.trim()?`<li>${ic('clipboard')}<span>Pasted requirement text</span><time>${p.pasted.trim().split(/\s+/).length} words</time></li>`:''}</ul></div></div></div>`;
};
function featuresBox(p){
  const n=p.features.length;
  return `<div><div class="row" style="justify-content:space-between;margin-bottom:6px"><b>Features</b><span class="note">Group files and requirements by feature. A file can cover several.</span></div>
   <ul class="list feats">${p.features.map((f,i)=>`<li><span>${esc(f.name)}</span><span class="note">${f.file_count} file${f.file_count===1?'':'s'} · ${f.requirement_count} requirement${f.requirement_count===1?'':'s'}</span>
    <span class="push row">${btn('','featUp',{cls:'sec sm',x:f.id,icon:'arrow-up',tip:'Move up',why:i===0?'Already first.':''})}${btn('','featDown',{cls:'sec sm',x:f.id,icon:'arrow-down',tip:'Move down',why:i===n-1?'Already last.':''})}${btn('Rename','featEdit',{cls:'sec sm',x:f.id})}${btn('','featDel',{cls:'danger sm',x:f.id,icon:'trash-2',tip:'Delete feature',why:n<2?'A project keeps at least one feature.':''})}</span></li>`).join('')}</ul>
   <form id="featAddForm" class="row" style="margin-top:8px"><input id="featName" maxlength="80" placeholder="New feature, e.g. Payment" aria-label="New feature name" style="flex:1"><button class="btn sec" type="submit">${ic('plus')}Add feature</button></form>
   ${n>1?`<div class="field" style="margin-top:10px"><label>The next files you upload cover</label><div class="checks">${p.features.map(f=>`<label><input type="checkbox" name="upfeat" value="${f.id}" ${(p.upFeat||[]).includes(f.id)?'checked':''}>${esc(f.name)}</label>`).join('')}</div><span class="note">Nothing ticked: a new file goes into ${esc(p.features[0].name)}; a replaced file keeps its features.</span></div>`:''}</div>`}
T.requirements=p=>{
  const a=p.analysis;
  const up=`<div class="card"><div class="card-h"><h2>Requirement sources</h2><span class="note push">PDF, DOCX or TXT · or paste text</span></div><div class="pad" style="display:grid;gap:16px">
   ${featuresBox(p)}
   <div class="drop ${U.drag?'on':''}" id="drop">${dropArt()}<b style="color:var(--ink)">Drop requirement files here</b><span>or</span><label class="btn sec sm" style="margin:0">${ic('paperclip')}Choose files<input type="file" id="file" accept=".pdf,.docx,.txt" multiple hidden></label><span class="note">PDF, DOCX or TXT, up to 20 MB. The text is read on the server.</span></div>
   ${p.files.length?`<div class="tw" style="border:1px solid var(--line);border-radius:8px"><table><thead><tr><th>File name</th><th>Type</th><th>Features</th><th>Size</th><th>Uploaded</th><th>Status</th><th></th></tr></thead><tbody>${p.files.map(f=>`<tr><td>${ic('file-text')} ${esc(f.name)}</td><td>${esc(f.type)}</td><td>${f.features.map(id=>`<span class="chip">${esc(featName(p,id))}</span>`).join(' ')} <button class="lnk" data-a="fileFeat" data-x="${f.id}">Change</button></td><td class="nw">${esc(f.size)}</td><td class="nw">${fdt(f.date)}</td><td>${badge(f.status)}</td><td class="act">${btn('Remove','rmFile',{cls:'danger sm',x:f.id,icon:'trash-2'})}</td></tr>`).join('')}</tbody></table></div>`:''}
   <div><div class="row" style="justify-content:space-between;margin-bottom:6px"><label for="paste" style="margin:0">Paste requirement text</label><button class="lnk" data-a="sampleText">Load Apex sample text</button></div><textarea id="paste" data-bind="paste" rows="5" placeholder="Paste user stories, BRD sections or acceptance criteria">${esc(p.pasted)}</textarea></div>
   ${p.features.length>1?`<div class="field"><label>Analyse</label><div class="checks">${p.features.map(f=>`<label><input type="checkbox" name="anafeat" value="${f.id}" ${(p.anaFeat||[]).includes(f.id)?'checked':''}>${esc(f.name)}</label>`).join('')}</div><span class="note">${anaScopeNote(p)}</span></div>`:''}
   <div class="field"><label for="anaTpl">Template <span class="note">(optional · shared by all projects · <button type="button" class="lnk" data-a="go" data-x="templates">manage</button>)</span></label><select id="anaTpl" data-bind="anaTemplate"><option value="">No template</option>${(U.tpls||[]).map(t=>`<option value="${t.id}" ${p.anaTemplate===t.id?'selected':''}>${esc(t.name)}</option>`).join('')}</select>
    <label for="anaNotes" style="margin-top:8px">Notes for this analysis <span class="note">(optional)</span></label><textarea id="anaNotes" data-bind="anaNotes" rows="2" maxlength="4000" placeholder="For example: focus on the payment flow, or this is release 2 only.">${esc(p.anaNotes||'')}</textarea>
    <span class="note">Notes and the template guide the AI. They never replace the requirement text.</span></div>
   <div class="row">${btn(a?'Re-run Requirement Analysis':'Analyze Requirements','run',{cls:'ai',x:'analyze',icon:'sparkles',why:U.busy?'An agent is already running.':gate(p,'analyze')})}${a?'<span class="note">Re-running creates a new version and marks linked documents Needs Review.</span>':''}</div>
  </div></div>`;
  if(!a)return up+loading(p)+(U.busy?'':`<div class="card">${empty('file-search','No analysis yet','Upload the requirement documents, then run the Requirement Analysis Agent to get modules, an inventory, gaps and clarification questions.')}</div>`);
  const mods=[...new Set(p.reqs.map(r=>r.module))];
  const multi=p.features.length>1,list=p.reqs.filter(r=>match(r,'req')&&(!U.q.rmod||r.module===U.q.rmod)&&(!U.q.rst||r.status===U.q.rst)&&(!multi||!U.q.rfeat||featOf(p,r)===U.q.rfeat));
  const L=(arr,cls)=>arr.length?`<ul>${arr.map(x=>`<li><span class="tag">${esc(x[0])}</span>${esc(x[1])}</li>`).join('')}</ul>`:'<p class="note">None found.</p>';
  return loading(p)+`<div class="card"><div class="card-h"><h2>Requirement Analysis</h2>${docActions(p,'analysis',{})}</div>
  <div class="blk"><h3>${ic('target')}A. Project Overview</h3><p><b>Objective:</b> ${esc(a.objective)}</p><div class="grid3" style="margin-top:10px;gap:12px"><div><h4>Main functionalities</h4><ul>${a.functions.map(f=>`<li>${esc(f)}</li>`).join('')}</ul></div><div><h4>Identified modules</h4><ul>${mods.map(m=>`<li>${esc(m)} <span class="note">(${p.reqs.filter(r=>r.module===m).length})</span></li>`).join('')}</ul></div><div><h4>Summary</h4><p class="why">${esc(a.summary)}</p><p class="note" style="margin-top:6px">Source: ${esc(a.source)}</p></div></div></div>
  ${changesNote(p.changes)?`<p class="note" role="status" style="padding:12px var(--cx) 0">${esc(changesNote(p.changes))}</p>`:''}<div class="blk"><div class="blk-h"><h3>${ic('list')}B. Requirement Inventory</h3>${btn('Add requirement','editReq',{cls:'sec sm',icon:'plus'})}</div>
   <div class="tools" style="margin-bottom:12px">${searchBox('req','Search requirements or Jira keys')}${multi?sel('rfeat',p.features.map(f=>f.name),'Feature'):''}${sel('rmod',mods,'Module')}${sel('rst',['Confirmed','Needs clarification','Vague','Assumption'],'Status')}</div>
   <div class="tw"><table><thead><tr><th>REQ ID</th>${multi?'<th>Feature</th>':''}<th>Module</th><th>Requirement Title</th><th>Description</th><th>Type</th><th>Status</th><th>Source</th><th></th></tr></thead><tbody>
   ${list.map(r=>`<tr><td class="nw"><b>${r.id}</b>${r.ref?`<br><span class="chip" title="Jira key">${esc(r.ref)}</span>`:''}</td>${multi?`<td>${esc(featOf(p,r))}</td>`:''}<td>${esc(r.module)}</td><td>${esc(r.title)}</td><td>${esc(r.desc)}${r.quote?`<blockquote class="quote" title="Exact text from the source document">${esc(r.quote)}</blockquote>`:''}${r.note?`<div class="note">Clarified: ${esc(r.note)}</div>`:''}</td><td>${badge(r.type)}</td><td>${badge(r.status)}</td><td class="note">${esc(r.source)}</td><td class="act">${btn('Edit','editReq',{cls:'sec sm',x:r.id,icon:'pencil'})}</td></tr>`).join('')||`<tr><td colspan="${multi?9:8}">${empty('search-x','No requirements match','Clear the search or filters.')}</td></tr>`}</tbody></table></div>
   <p class="note" style="margin-top:8px">Confirmed = stated in the source. Needs clarification / Vague = linked to a question below. The agent never adds requirements that are not in the source; open points become questions, not assumptions.</p></div>
  <div class="blk"><h3>${ic('circle-help')}C. Missing Information</h3>${L(a.missing)}</div>
  <div class="blk"><h3>${ic('cloud-fog')}D. Vague Statements</h3>${L(a.vague)}</div>
  <div class="blk"><h3>${ic('git-compare')}E. Conflicting Requirements</h3>${L(a.conflicts)}</div>
  <div class="blk"><h3>${ic('triangle-alert')}F. Edge Cases Not Covered (risks)</h3>${L(a.edges)}</div>
  <div class="blk"><div class="blk-h"><h3>${ic('message-circle-question')}G. Clarification Questions</h3>${btn(`Answer ${openQ(p)?openQ(p)+' open questions':'questions'}`,'tab',{cls:'sec sm',x:'clarify',icon:'arrow-right'})}</div>
   <ul>${p.qs.map(q=>`<li><span class="tag">${q.id} · ${q.req}</span>${esc(q.q)} ${badge(q.status)}</li>`).join('')}</ul></div></div>`+up;
};
T.clarify=p=>{
  if(!p.analysis)return `<div class="card">${empty('message-circle-question','No clarification questions yet','Questions appear after the Requirement Analysis Agent runs.',btn('Go to Requirements','tab',{x:'requirements',icon:'arrow-right'}))}</div>`;
  const n=p.qs.length,o=openQ(p),list=p.qs.filter(q=>(!U.q.qst||q.status===U.q.qst)&&match(q,'qq'));
  return `<div class="kpis" style="--n:4">${kpi('Total Questions',n,'message-circle-question')}${kpi('Answered',n-o,'circle-check',{tone:'ok'})}${kpi('Remaining',o,'circle-dashed',{tone:o?'warn':''})}${kpi('Progress',(n?Math.round((n-o)/n*100):0)+'%','gauge',{extra:`<div class="bar"><div style="width:${n?(n-o)/n*100:0}%;background:var(--ok)"></div></div>`})}</div>
  ${n?`<div class="row" style="justify-content:flex-end;gap:8px;margin:12px 0 4px">${btn('Export to Excel','exportQs',{cls:'sec sm',icon:'file-spreadsheet'})}${btn('Copy as email','emailQs',{cls:'sec sm',icon:'mail'})}</div>`:''}
  ${p.reqApproved?gateBox(`Requirements were approved. Answers are locked. <button class="lnk" data-a="reopenReq">Reopen requirements</button> to change them; linked documents are marked Needs Review only if something actually changes.`,'okk'):o?gateBox(`QA Planning is blocked: ${o} question${o>1?'s are':' is'} still open. Answer every question, then approve the requirements.`):gateBox('All questions are answered. Approve the requirements to unlock QA Planning.','info')}
  <div class="card"><div class="toolbar">${searchBox('qq','Search questions')}${sel('qst',['Open','Answered'],'Status')}<span class="push">${btn('Approve Requirements','approveReq',{cls:'ok',icon:'badge-check',why:gate(p,'approveReq')})}</span></div>
  ${list.map(q=>{const lock=p.reqApproved||q.status==='Answered';return `<div class="qcard"><div class="qh"><div class="row"><b>${q.id}</b><span class="tag">${q.req}</span><span class="tag">${esc(q.module)}</span></div>${badge(q.status)}</div>
   <p><b>${esc(q.q)}</b></p><p class="why">Reason: ${esc(q.reason)}</p>
   <label for="ans-${q.id}">Answer</label><textarea id="ans-${q.id}" data-bind="ans" data-x="${q.id}" rows="2" ${lock?'disabled':''} placeholder="Record the confirmed answer from the client or developer">${esc(q.answer)}</textarea>
   <div class="row">${p.reqApproved?'':q.status==='Answered'?btn('Edit answer','editAns',{cls:'sec sm',x:q.id,icon:'pencil'}):`${btn('Save answer','markAns',{cls:'sm',x:q.id,icon:'check'})}${q.sample?`<button class="lnk" data-a="sampleAns" data-x="${q.id}" style="font-size:13px">Use suggested answer</button>`:''}`}</div></div>`}).join('')||empty('search-x','No questions match','Clear the filter to see all questions.')}</div>`;
};
T.plan=p=>{
  const c=cur(p,'plan'),g=gate(p,'plan'),ed=U.editPlan&&U.editPlan.pid===p.id;
  const warn=p.planInfo&&p.planInfo.warnings.length?gateBox(`Check before approving: ${p.planInfo.warnings.map(esc).join(' ')}`):'';
  const notes=g||ed?'':`<div class="card" style="padding:16px var(--cx)"><label for="plan-notes"><b>Planning notes</b> <span class="note">(optional, used when the plan is generated)</span></label>
    <textarea id="plan-notes" data-bind="planNotes" rows="3" style="width:100%;margin-top:6px" placeholder="Team size, environments and URLs, browsers and devices, release date, effort. Anything not given here is written as 'To be confirmed'.">${esc(p.planNotes||'')}</textarea></div>`;
  const top=`${g?gateBox(g):p.nr.plan?gateBox(`<b>This plan is out of date.</b><ul style="margin:6px 0 8px 18px">${(p.planReasons||[]).map(t=>`<li>${esc(t)}</li>`).join('')}</ul>Update the plan: regenerating it makes a new version with the latest numbers and a "Changes since" section. The old version stays in the history.`,'red'):''}${warn}${builtNote(p.planInfo)}${inputsNote(p,'plan')}${notes}`;
  if(!c)return top+loading(p)+`<div class="card">${U.busy?'':empty('clipboard-list','No QA Test Plan yet','Write v1 as soon as the requirements are approved: scope, approach, risks and an effort estimate from the requirements of each feature. Once test cases are approved, update it: the new version uses the real number of test cases and lists what changed since the previous version.',btn('Generate QA Test Plan','run',{cls:'ai',x:'plan',icon:'sparkles',why:U.busy?'An agent is already running.':g}))}</div>`;
  return top+loading(p)+`<div class="card"><div class="card-h"><h2>QA Test Plan</h2>${docActions(p,'plan',{extra:ed?'':btn('Edit plan','editPlan',{cls:'sec',icon:'pencil'})+btn('Regenerate','run',{cls:'ai',x:'plan',icon:'sparkles',why:U.busy?'An agent is already running.':g})})}</div>
  ${ed?`<div class="gate info" style="margin:16px var(--cx) 0">${ic('pencil')}<div>Editing ${c.st==='Approved'||c.st==='In Review'?`v${c.v} is ${c.st.toLowerCase()}, so saving creates v${c.v+1} (Draft).`:`v${c.v} (Draft). Saving updates this draft.`}</div></div>`:''}
  ${(ed?U.editPlan.s:p.plan).map((s,i)=>`<div class="plan-s"><h3><span class="note mono" style="font-weight:600;margin-right:6px">${String(i+1).padStart(2,'0')}</span>${esc(s.t)}</h3>${ed?`<textarea data-bind="plan" data-x="${i}" aria-label="${esc(s.t)}" rows="${Math.min(10,s.b.split('\n').length+2)}">${esc(s.b)}</textarea>`:`<div class="md">${mdHtml(s.b)}</div>`}</div>`).join('')}
  ${ed?`<div class="mf">${btn('Cancel','cancelPlan',{cls:'sec'})}${btn('Save Draft','savePlan',{icon:'save'})}</div>`:''}</div>`;
};
T.scen=p=>{
  const c=cur(p,'scen'),g=gate(p,'scen'),pf=pickedFeat(p,'sfeat');
  const info=p.scenInfo,review=info&&p.nr.scen?gateBox(`<b>These scenarios need review.</b><ul style="margin:6px 0 8px 18px">${info.reasons.map(t=>`<li>${esc(t)}</li>`).join('')}</ul>Open each scenario with a changed link, check it, and save it. Then ${btn('Mark as reviewed','reviewScen',{cls:'sec sm',icon:'check'})}`,'red'):'';
  const gapList=info?[...info.uncovered.map(c=>`${c} has no scenario.`),...info.warnings.filter(w=>!/ has no scenario\./.test(w))]:[]; // uncovered is live; a stored "has no scenario" warning may be out of date
  const gaps=!review&&gapList.length?gateBox(`Check coverage: ${gapList.map(esc).join(' ')}`):'';
  const bk=broken(p).scen,top0=(g?gateBox(g):info?review+gaps:p.nr.scen?gateBox('Requirements changed after these scenarios were generated. Review and approve them again.','red'):'')+(!info&&bk.length?gateBox(`${bk.join(', ')} link${bk.length>1?'':'s'} to a deleted requirement. Edit ${bk.length>1?'them':'it'} to pick an existing REQ ID, or delete ${bk.length>1?'them':'it'}.`,'red'):'');
  const top=top0+builtNote(info)+inputsNote(p,'scenarios');
  if(!c)return top+loading(p)+`<div class="card">${U.busy?'':empty('list-tree','No test scenarios yet',`Scenarios are generated per module from the approved requirements${pf?' of '+pf.name:''}.${p.features.length>1?' Pick a feature to make scenarios for that feature only.':''}`,(p.features.length>1?`<div class="toolbar" style="justify-content:center;margin-bottom:10px">${featPick(p,'sfeat')}</div>`:'')+btn(pf?`Generate for ${pf.name}`:'Generate Test Scenarios','run',{cls:'ai',x:'scen',icon:'sparkles',why:U.busy?'An agent is already running.':g}))}</div>`;
  const mods=[...new Set(p.scen.map(s=>s.module))],list=p.scen.filter(s=>match(s,'sc')&&(!pf||s.feat===pf.id)&&(!U.q.smod||s.module===U.q.smod)&&(!U.q.styp||s.type===U.q.styp)),show=mods.filter(m=>list.some(s=>s.module===m));
  return top+loading(p)+`<div class="card"><div class="card-h"><h2>Test Scenarios <span class="note">(${pf?`${p.scen.filter(s=>s.feat===pf.id).length} in ${esc(pf.name)}, ${p.scen.length} in all`:p.scen.length})</span></h2>${docActions(p,'scen',{extra:btn(pf?`Generate for ${pf.name}`:'Regenerate','run',{cls:'ai',x:'scen',icon:'sparkles',why:U.busy?'An agent is already running.':g})})}</div>
  <div class="toolbar">${searchBox('sc','Search scenarios')}${featPick(p,'sfeat')}${sel('smod',mods,'Module')}${sel('styp',['Positive','Negative','Boundary','Edge Case'],'Type')}<span class="push">${btn('Add scenario','editScen',{cls:'sec',icon:'plus'})}</span></div>
  ${show.map(m=>`<div class="blk"><h3>${esc(m)} <span class="note" style="font-weight:400">${list.filter(s=>s.module===m).length} scenarios</span></h3><div class="tw"><table><thead><tr><th>Scenario ID</th><th>REQ ID</th><th>Title</th><th>Description</th><th>Test Type</th><th>Priority</th><th>Status</th><th></th></tr></thead><tbody>
  ${list.filter(s=>s.module===m).map(s=>`<tr><td class="nw"><b>${s.id}</b></td><td class="nw">${esc(s.req)}${(s.links||[]).filter(l=>l.state!=='ok').map(l=>`<br><span class="badge ${l.state==='missing'?'b-bad':'b-warn'}" title="${l.state==='missing'?esc(l.code)+' no longer exists':esc(l.code)+' was “'+esc(l.title)+'”, now “'+esc(l.current_title)+'”'}">${l.state==='missing'?esc(l.code)+' deleted':esc(l.code)+' changed'}</span>`).join('')}${!s.links&&bk.includes(s.id)?'<br>'+brokenBadge:''}</td><td>${esc(s.title)}</td><td>${esc(s.desc)}</td><td>${badge(s.type)}</td><td>${badge(s.pri)}</td><td>${badge(c.st)}</td><td class="act">${btn('','editScen',{cls:'sec sm only',x:s.id,icon:'pencil',tip:'Edit'})}${btn('','delScen',{cls:'danger sm only',x:s.id,icon:'trash-2',tip:'Delete'})}</td></tr>`).join('')}</tbody></table></div></div>`).join('')||empty('search-x','No scenarios match','Clear the search or filters.')}</div>`;
};
T.tc=p=>{
  const c=cur(p,'tc'),g=gate(p,'tc'),pf=pickedFeat(p,'tfeat');
  const info=p.tcInfo,review=info&&p.nr.tc?gateBox(`<b>These test cases need review.</b><ul style="margin:6px 0 8px 18px">${info.reasons.map(t=>`<li>${esc(t)}</li>`).join('')}</ul>Open each test case with a changed scenario, check it, and save it. Then ${btn('Mark as reviewed','reviewTc',{cls:'sec sm',icon:'check'})}`,'red'):'';
  const gapList=info?[...info.uncovered.map(c=>`${c} has no test case.`),...info.warnings.filter(w=>!/ has no test case\./.test(w))]:[]; // uncovered is live; a stored "has no test case" warning may be out of date
  const gaps=!review&&gapList.length?gateBox(`Check coverage: ${gapList.map(esc).join(' ')}`):'';
  const bk=broken(p).tc,top0=(g?gateBox(g):info?review+gaps:p.nr.tc?gateBox('Scenarios or requirements changed after these test cases were generated. Review them and approve again.','red'):'')+(!info&&bk.length?gateBox(`${bk.join(', ')} point${bk.length>1?'':'s'} to a deleted scenario or requirement. Edit or delete ${bk.length>1?'them':'it'}.`,'red'):'');
  const top=top0+builtNote(info)+inputsNote(p,'test-cases');
  if(!c)return top+loading(p)+`<div class="card">${U.busy?'':empty('list-checks','No test cases yet',`Detailed positive, negative, boundary and edge-case test cases are generated from approved scenarios${pf?' of '+pf.name:''}. IDs are assigned by the app, not the AI.${p.features.length>1?' Pick a feature to make test cases for that feature only.':''}`,(p.features.length>1?`<div class="toolbar" style="justify-content:center;margin-bottom:10px">${featPick(p,'tfeat')}</div>`:'')+btn(pf?`Generate for ${pf.name}`:'Generate Test Cases','run',{cls:'ai',x:'tc',icon:'sparkles',why:U.busy?'An agent is already running.':g})+`<p class="note" style="margin-top:14px">Already have test cases in Excel? ${impBtn('sm')}</p>`)}</div>`;
  const list=p.tc.filter(t=>match(t,'tcq')&&(!pf||t.feat===pf.id)&&(!U.q.tcs||t.ts===U.q.tcs)&&(!U.q.tst||t.st===U.q.tst)&&(!U.q.tauto||t.auto===U.q.tauto));
  return top+loading(p)+`<div class="card"><div class="card-h"><h2>Test Cases <span class="note">(${pf?`${p.tc.filter(t=>t.feat===pf.id).length} in ${esc(pf.name)}, ${p.tc.length} in all`:p.tc.length})</span></h2>${docActions(p,'tc',{extra:btn(pf?`Generate for ${pf.name}`:'Regenerate','run',{cls:'ai',x:'tc',icon:'sparkles',why:U.busy?'An agent is already running.':g})})}</div>
  <div class="toolbar">${searchBox('tcq','Search test cases')}${featPick(p,'tfeat')}${sel('tcs',p.scen.filter(s=>!pf||s.feat===pf.id).map(s=>s.id),'Scenario')}${sel('tst',TC_STAT,'Status')}${sel('tauto',['Yes','No','Candidate'],'Automation')}<span class="push row" style="gap:8px">${impBtn()}${btn('Add test case','editTc',{cls:'sec',icon:'plus'})}</span></div>
  ${ownFmt(p)?fmtTable(p,ownFmt(p),list,bk):`<div class="tw"><table><thead><tr>${['Testcase ID','Stories covered','Test scenario','Test case','Test Steps','Expected res','Actual result','Status','Bug tickets','Automation','Comment',''].map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>
  ${list.map(t=>`<tr><td class="nw"><b>${t.id}</b>${!t.link&&bk.includes(t.id)?'<br>'+brokenBadge:''}</td><td class="nw">${esc(t.req)}</td><td class="nw">${tsCell(t)}${t.link&&!['ok','none'].includes(t.link.state)?`<br><span class="badge ${t.link.state==='missing'?'b-bad':'b-warn'}" title="${t.link.state==='missing'?esc(t.ts)+' no longer exists':esc(t.ts)+' was “'+esc(t.link.title)+'”, now “'+esc(t.link.current_title)+'”'}">${esc(t.ts)} ${t.link.state==='missing'?'deleted':'changed'}</span>`:''}</td><td style="min-width:180px">${esc(t.title)}${t.pre?`<br><span class="note">Pre: ${esc(t.pre)}</span>`:''}${t.data?`<br><span class="note">Data: ${esc(t.data)}</span>`:''}</td><td class="pre">${esc(t.steps)}</td><td style="min-width:200px">${esc(t.exp)}</td><td>${esc(t.act)||'<span class="note">—</span>'}</td><td>${badge(t.st)}</td><td>${esc(t.bug)||'<span class="note">—</span>'}</td><td>${badge(t.auto)}</td><td>${esc(t.com)||'<span class="note">—</span>'}</td>
  <td class="act">${btn('','editTc',{cls:'sec sm only',x:t.id,icon:'pencil',tip:'Edit'})}${btn('','delTc',{cls:'danger sm only',x:t.id,icon:'trash-2',tip:'Delete (RTM updates)'})}</td></tr>`).join('')||`<tr><td colspan="12">${empty('search-x','No test cases match','Clear the search or filters.')}</td></tr>`}</tbody></table></div>`}
  <p class="note" style="padding:12px var(--cx);border-top:1px solid var(--line)">${info?fmtNote(p)+'Results: '+TC_STAT.filter(x=>info.results[x]).map(x=>`${badge(x)} ${info.results[x]}`).join(' &nbsp;')+' &nbsp;·&nbsp; Recording a result keeps the version and the approval.':'Test execution is out of scope for version 1. Status stays Not tested unless you edit it.'}</p></div>`;
};
T.rtm=p=>{
  const g=gate(p,'rtm');if(g)return gateBox(g)+`<div class="card">${empty('grid-3x3','No traceability yet','The RTM is built automatically from stored links between requirements, scenarios and test cases once test cases exist.')}</div>`;
  const c=coverage(p),list=c.rows.filter(x=>match({a:x.r.id,b:x.r.title,c:x.r.module,d:x.tcs.join(' ')},'rq')&&(!U.q.rcs||x.status===U.q.rcs));
  return `<div class="kpis" style="--n:5">${kpi('Total Requirements',c.total,'file-text')}${kpi('Covered',c.covered,'circle-check',{tone:'ok'})}${kpi('Partially Covered',c.partial,'circle-dot',{tone:c.partial?'warn':''})}${kpi('Uncovered',c.none,'circle-x',{tone:c.none?'bad':'',red:c.none})}${kpi('Overall Coverage',c.pct+'%','gauge')}</div>
  ${p.nr.tc?gateBox('Test cases need review, so this matrix may change.','red'):''}
  <div class="card"><div class="card-h"><h2>Requirement Traceability Matrix</h2>${docActions(p,'rtm',{})}</div>
  <div class="toolbar">${searchBox('rq','Search REQ or test case')}${sel('rcs',['Covered','Partially Covered','Not Covered'],'Coverage')}<span class="note push row" style="gap:6px">${ic('cpu')} Rule-based: computed from stored links, not by AI.</span></div>
  <div class="tw"><table><thead><tr><th>REQ ID</th>${p.features.length>1?'<th>Feature</th>':''}<th>Requirement</th><th>Module</th><th>Related Test Case IDs</th><th>Coverage Status</th></tr></thead><tbody>
  ${list.map(x=>`<tr class="${x.status==='Not Covered'?'miss':''}"><td class="nw"><b>${x.r.id}</b>${x.r.ref?`<br><span class="chip" title="Jira key">${esc(x.r.ref)}</span>`:''}</td>${p.features.length>1?`<td>${esc(featOf(p,x.r))}</td>`:''}<td>${esc(x.r.title)}${x.gap.length?`<div class="note">No test case yet for ${x.gap.join(', ')}</div>`:''}</td><td>${esc(x.r.module)}</td><td>${x.tcs.join(', ')||'<span class="note">—</span>'}</td><td>${badge(x.status)}</td></tr>`).join('')}</tbody></table></div>
  <p class="note" style="padding:12px var(--cx);border-top:1px solid var(--line)">Overall coverage counts partially covered requirements as half. Partially covered = at least one linked scenario has no test case.</p></div>`;
};
T.docs=p=>docTable(DOC_ORDER.filter(k=>cur(p,k)).map(k=>({p,k})),false)||`<div class="card">${empty('folder-open','No documents yet','Documents appear here as agents generate them.')}</div>`;
function docTable(rows,showProj,bar='',emptyHtml=''){
  if(!rows.length)return bar||emptyHtml?`<div class="card">${bar?`<div class="toolbar">${bar}</div>`:''}${emptyHtml}</div>`:'';
  return `<div class="card">${bar?`<div class="toolbar">${bar}</div>`:''}<div class="tw"><table><thead><tr><th>Document Name</th>${showProj?'<th>Project</th>':''}<th>Document Type</th><th>Version</th><th>Status</th><th>Last Updated</th><th>Approved By</th><th>Actions</th></tr></thead><tbody>
  ${rows.map(({p,k})=>{const c=cur(p,k),appr=[...p.docs[k].versions].reverse().find(v=>v.appBy);return `<tr><td><button class="lnk" data-a="doc" data-x="${k}" data-p="${p.id}">${DOCS[k][0]}</button></td>${showProj?`<td>${esc(p.name)}</td>`:''}<td>${DOCS[k][1]}</td><td>v${c.v}</td><td>${badge(c.st)}${p.nr[k]?' '+badge('Needs Review'):''}</td><td class="nw">${fdt(c.date)}</td><td>${appr?esc(appr.appBy)+` <span class="note">(v${appr.v})</span>`:'—'}</td>
   <td class="act">${btn('Open','doc',{cls:'sec sm',x:k,icon:'eye'}).replace('data-a="doc"',`data-a="doc" data-p="${p.id}"`)} ${btn('','md',{cls:'sec sm only',x:k,icon:'file-down',tip:'Export Markdown'}).replace('data-a="md"',`data-a="md" data-p="${p.id}"`)} ${sheetRows(p,k)?btn('','xlsx',{cls:'sec sm only',x:k,icon:'sheet',tip:'Export Excel'}).replace('data-a="xlsx"',`data-a="xlsx" data-p="${p.id}"`):`<span class="btn sm only" style="visibility:hidden"></span>`}</td></tr>`}).join('')}</tbody></table></div></div>`;
}
V.library=()=>{
  const rows=REAL().flatMap(p=>DOC_ORDER.filter(k=>cur(p,k)).map(k=>({p,k}))).filter(({p,k})=>match({a:DOCS[k][0],b:p.name},'lib')&&(!U.q.lt||DOCS[k][1]===U.q.lt)&&(!U.q.ls||cur(p,k).st===U.q.ls)&&(!U.q.lp||p.name===U.q.lp));
  return `<div class="ph"><div><h1>Document Library</h1><p class="sub">Every document across projects. AI output starts as Draft; only a person can approve. Lifecycle: Draft → In Review → Approved → Superseded.</p></div></div>
  ${docTable(rows,true,`${searchBox('lib','Search documents')}${sel('lt',DOC_ORDER.map(k=>DOCS[k][1]),'Type')}${sel('ls',['Draft','In Review','Approved'],'Status')}${sel('lp',REAL().map(p=>p.name),'Project')}<span class="note push">${rows.length} document${rows.length===1?'':'s'}</span>`,empty('library','No documents match','Change the filters, or generate documents from a project.'))}`;
};
V.agents=()=>{
  const p=P();
  const A=[['analyze','Requirement Analysis Agent','file-search','Turn requirement documents into a structured, questioned inventory.','Reads uploaded or pasted requirements, identifies modules, builds the REQ inventory and lists missing, vague and conflicting information as clarification questions.','Requirement files or pasted text','Project Overview, Requirement Analysis Report, clarification questions','None','requirements','AI'],
   ['plan','QA Planning Agent','clipboard-list','Write the QA Test Plan early, then keep it up to date.','Writes a 15-section plan covering scope, test types, environment, data, entry and exit criteria, risks and effort. v1 estimates effort from the requirements; later versions use the real number of approved test cases per feature and list what changed.','Approved requirements (and approved test cases when there are some)','QA Test Plan','QA Planning requires approved requirements.','plan','AI'],
   ['scen','Test Scenario Agent','list-tree','Derive high-level scenarios per feature and module.','Generates positive, negative, boundary and edge-case scenarios, each linked to one or more REQ IDs. Run it for one feature or for all; the other features keep their scenarios.','Approved requirements','Test Scenario Document','Test Scenario generation requires approved requirements.','scen','AI'],
   ['tc','Test Case Generation Agent','list-checks','Write detailed test cases in your column format.','Expands approved scenarios into step-by-step test cases, for one feature or for all. The app, not the model, assigns TC IDs, and an ID is never reused.','Approved scenarios and requirements','Detailed Test Cases (11 columns)','Test Case Generation requires approved Test Scenarios.','tc','AI'],
   ['rtm','RTM & Traceability Agent','grid-3x3','Compute requirement coverage.','Builds the matrix from stored links between requirements, scenarios and test cases. No AI call; it updates whenever test cases change.','Requirements and test cases','Requirement Traceability Matrix','RTM requires requirements and test cases.','rtm','Rule-based']];
  const status=a=>{const k=a[0];if(k==='rtm')return p.tc.length?'Completed':'Blocked';const dk=k==='analyze'?'analysis':k;if(U.busy&&U.busy.k===k&&U.busy.pid===p.id)return 'In Progress';if(cur(p,dk))return st(p,dk)==='Approved'?'Completed':'Ready';return gate(p,k)?'Blocked':'Ready'};
  const last=a=>{const r=S.runs.find(r=>r.agent===a[1]&&r.pid===p.id);return r?fdt(r.date):'Never'};
  return `<div class="ph"><div><h1>AI Agents</h1><p class="sub">Version 1 agents, all called through the QA Manager. Status shown for <b>${esc(p.name)}</b>.</p></div><div class="row"><label for="agp" style="margin:0;color:var(--mute)">Showing</label><select id="agp" data-a="pickProj">${REAL().map(x=>`<option value="${x.id}" ${x.id===p.id?'selected':''}>${esc(x.name)}</option>`).join('')}</select></div></div>
  <div class="grid3">${A.map(a=>`<div class="card agent"><div class="agent-h"><div class="row"><span class="ki">${ic(a[2])}</span><h3>${a[1]}</h3></div>${badge(a[9])}</div><p class="ag-p"><b>${a[3]}</b></p><p class="why ag-d">${a[4]}</p>
   <dl><dt>Inputs</dt><dd>${a[5]}</dd><dt>Output</dt><dd>${a[6]}</dd><dt>Status</dt><dd>${badge(status(a))}</dd><dt>Last run</dt><dd>${last(a)}</dd></dl>
   <p class="note dep">${ic('link')}<span>${a[7]==='None'?'No dependency: runs as soon as requirements are uploaded.':a[7]}</span></p>${btn('Open Agent','go',{cls:'sec',x:'ws:'+a[8],icon:'arrow-right'})}</div>`).join('')}
  <div class="card agent" style="background:var(--tint);border-color:#E9BCB9"><div class="agent-h"><div class="row"><span class="ki" style="background:#fff">${ic('workflow')}</span><h3>How they connect</h3></div></div>
   <p class="why">Each agent starts only when the previous document is approved by a person.</p>
   <ol class="flow"><li>Requirement Analysis</li><li>Clarifications answered and approved</li><li>QA Planning v1 (estimates)</li><li>Test Scenarios</li><li>Test Case Generation</li><li>QA Plan updated with real numbers</li><li>RTM (rule-based, automatic)</li></ol></div></div>
  <div class="sec-h"><div><h2>Coming later</h2><p>Planned for later versions. Not functional in this prototype.</p></div></div>
  <div class="grid3">${[['Bug Report Agent','bug','v2'],['Daily QA Reporting Agent','newspaper','v2'],['Playwright Automation Agent','code','v3'],['API Testing Agent','plug','v3'],['Performance Analysis Agent','gauge','v3'],['Release Sign-off Agent','flag','v3']].map(a=>`<div class="card agent later"><div class="agent-h"><div class="row"><span class="ki">${ic(a[1])}</span><h3>${a[0]}</h3></div><span class="badge b-pend">Planned · ${a[2]}</span></div></div>`).join('')}</div>`;
};
V.history=()=>{
  const agents=[...new Set(S.runs.map(r=>r.agent))];
  const list=S.runs.filter(r=>match({a:r.agent,b:(P(r.pid)||{}).name,c:r.doc},'hist')&&(!U.q.ha||r.agent===U.q.ha)&&(!U.q.hp||r.pid===S.projects.find(p=>p.name===U.q.hp)?.id));
  return `<div class="ph"><div><h1>Agent History</h1><p class="sub">Every agent run with the document version it produced.</p></div></div>
  <div class="card"><div class="toolbar">${searchBox('hist','Search runs')}${sel('ha',agents,'Agent')}${sel('hp',REAL().map(p=>p.name),'Project')}<span class="note push">${list.length} run${list.length===1?'':'s'}</span></div><div class="tw"><table><thead><tr><th>Agent</th><th>Project</th><th>Executed</th><th>Status</th><th>Generated document</th><th>Version</th><th></th></tr></thead><tbody>
  ${list.map(r=>`<tr><td>${esc(r.agent)}</td><td>${esc(P(r.pid).name)}</td><td class="nw">${fdt(r.date)}</td><td>${badge(r.status)}</td><td>${esc(r.doc)}</td><td>v${r.v}</td><td class="act">${btn('View details','run-detail',{cls:'sec sm',x:r.id,icon:'eye'})}</td></tr>`).join('')||`<tr><td colspan="7">${empty('history','No runs match','Clear the filters, or run an agent from a project.')}</td></tr>`}</tbody></table></div></div>`;
};
const TPL=[['QA Test Plan','clipboard-list','15 sections: Introduction to Assumptions and Dependencies.','plan'],['Detailed Test Cases','list-checks','Your 11-column format: Testcase ID, Stories covered, Test scenario, Test case, Test Steps, Expected res, Actual result, Status, Bug tickets, Automation, Comment.','tc'],['Requirement Analysis Report','file-search','Overview, inventory, missing information, vague statements, conflicts, edge cases and questions.','analysis'],['Requirement Traceability Matrix','grid-3x3','REQ ID, Requirement, Module, Related Test Case IDs, Coverage Status.','rtm']];
V.templates=()=>`<div class="ph"><div><h1>Templates</h1><p class="sub">Formats the agents fill, and your own guidance for the Requirement Analysis Agent.</p></div></div>
  ${fmtCard()}
  <div class="card"><div class="card-h"><h2>Your analysis templates</h2>${btn('New template','tplEdit',{cls:'sec sm',icon:'plus',x:''})}</div>
   <div class="pad">${(U.tpls||[]).length?`<div class="tw" style="border:1px solid var(--line);border-radius:8px"><table><thead><tr><th>Name</th><th>Guidance for the AI</th><th></th></tr></thead><tbody>${U.tpls.map(t=>`<tr><td class="nw"><b>${esc(t.name)}</b></td><td class="note">${esc(t.instructions.length>140?t.instructions.slice(0,140)+'…':t.instructions||'—')}</td><td class="nw">${btn('Edit','tplEdit',{cls:'sec sm',x:t.id})}${btn('','tplDel',{cls:'danger sm',x:t.id,icon:'trash-2',tip:'Delete'})}</td></tr>`).join('')}</tbody></table></div>`:empty('layout-template','No templates yet','A template is guidance you write once, for example what to focus on or which terms to use. Pick it when you run an analysis, in any project.')}
   <p class="note" style="margin-top:8px">Templates are shared by every project. They guide the AI; they never replace the requirement text.</p></div></div>
  <div class="grid3">${TPL.map((t,i)=>`<div class="card agent"><div class="agent-h"><div class="row"><span class="ki">${ic(t[1])}</span><h3>${t[0]}</h3></div>${badge('Approved')}</div><p class="why">${t[2]}</p><span class="note">Default template</span>${btn('Preview','tpl',{cls:'sec',x:i,icon:'eye'})}</div>`).join('')}
  <div class="card agent later"><div class="agent-h"><div class="row"><span class="ki">${ic('bug')}</span><h3>Bug Report</h3></div><span class="badge b-pend">Planned · v2</span></div><p class="why">Planned for version 2 with the Bug Report Agent.</p></div></div>`;
V.settings=()=>`<div class="ph"><div><h1>Settings</h1><p class="sub">Profile and prototype preferences. Saved in this browser.</p></div></div>
  <div class="grid2"><form class="card" id="setForm"><div class="card-h"><h2>Profile</h2></div><div class="pad"><div class="two">
   <div class="field"><label for="setName">Name</label><input id="setName" value="${esc(S.settings.name)}" required></div><div class="field"><label for="setRole">Role</label><input id="setRole" value="${esc(S.settings.role)}"></div></div>
   <div class="field"><label for="setEmail">Email</label><input id="setEmail" type="email" value="${esc(S.settings.email)}"></div>
   <p class="note" style="margin-bottom:14px">Your name is recorded as the approver on documents you approve.</p><button class="btn" type="submit">${ic('save')}Save profile</button></div></form>
  <div class="stack"><div class="card"><div class="card-h"><h2>AI model</h2><span class="push">${badge('AI')}</span></div><div class="pad"><p>Planned: Gemini free tier, called from a Python backend.</p><p class="note" style="margin-top:6px">In this prototype every agent response is simulated from sample data. No requirement text leaves your browser.</p></div></div>
  <div class="card"><div class="card-h"><h2>ID formats</h2></div><div class="pad" style="display:grid;gap:6px">${[['Requirements','REQ-001'],['Clarifications','Q-01'],['Scenarios','TS-001'],['Test cases','TC-001']].map(x=>`<div class="row" style="justify-content:space-between"><span class="why">${x[0]}</span><code>${x[1]}</code></div>`).join('')}<p class="note">IDs are assigned by the app in sequence and never reused within a project.</p></div></div>
  </div></div>`;
V.help=()=>`<div class="ph"><div><h1>Help & Support</h1><p class="sub">How the version 1 workflow fits together.</p></div>${btn('Go to Projects','go',{x:'projects',icon:'folder-kanban'})}</div>
  <div class="grid2 eq"><div class="card"><div class="card-h"><h2>The workflow</h2></div><div class="pad md">${mdHtml('1. Create a project and upload or paste the requirements.\n2. Run Requirement Analysis to get modules, an inventory, gaps and questions.\n3. Answer every clarification question, then approve the requirements (one feature at a time if you like).\n4. Write QA Test Plan v1: scope, approach, risks and an effort estimate from the requirements.\n5. Generate, review and approve Test Scenarios, for one feature or for all.\n6. Generate, review and approve Test Cases, for one feature or for all.\n7. Before testing starts, update the QA Test Plan: the new version uses the real number of test cases per feature.\n8. Check the RTM, which updates automatically, and export the documents as Markdown or Excel.\n\n**New functionality later:** add a feature, upload its file, analyse only that feature, make its scenarios and test cases, then update the plan. The new plan version has a \"Changes since\" section, and the old version stays in the history.')}</div></div>
  <div class="card"><div class="card-h"><h2>Workflow gates</h2></div><div class="pad md">${mdHtml('- The QA Test Plan needs approved requirements; features without approved test cases are planned on estimates.\n- Scenarios need approved requirements.\n- Test cases need approved scenarios.\n- RTM needs requirements and test cases.\n- AI output always starts as Draft; only a person approves.\n- Regenerating or editing an approved document creates a new version.\n- Changing requirements marks linked documents Needs Review.')}</div></div></div>
  <div class="card"><div class="card-h"><h2>FAQ</h2></div>
  <details><summary>Why is a button disabled?</summary><p>Hover or focus it: the tooltip and the banner on the tab say which earlier step is missing.</p></details>
  <details><summary>Does this prototype call an AI model?</summary><p>No. Agent outputs are predefined sample data, shown after a short simulated run.</p></details>
  <details><summary>Where is my data stored?</summary><p>Project details (name, client, status and dates) are saved in the Qlarity database. Files, documents and test cases are still kept in this browser's local storage for now.</p></details>
  <details><summary>Who do I contact for support?</summary><p>Support is not connected in the prototype. In the real product this would link to your QA lead or the tool's issue tracker.</p></details></div>`;

/* ---------- QA tools on their own: a document in, one result out ---------- */
V.tool=()=>{
  const k=TOOLS[S.r.tab]?S.r.tab:'plan',t=TOOLS[k],files=(U.toolFiles||{})[k]||[],busy=U.busy&&U.busy.k==='tool';
  const runs=S.projects.filter(p=>p.tool===k).sort((a,b)=>String(b.created).localeCompare(String(a.created)));
  const sum=p=>[p.reqs.length+' requirement'+(p.reqs.length===1?'':'s'),openQ(p)?openQ(p)+' open question'+(openQ(p)===1?'':'s'):'',p.planInfo?'plan v'+p.planInfo.version:'',p.scen.length?p.scen.length+' scenarios':'',p.tc.length?p.tc.length+' test cases':''].filter(Boolean).join(' · ');
  const fmtSel=['test_cases','rtm'].includes(k)?`<div class="field"><label for="toolFmt">Test case format</label><select id="toolFmt" style="width:100%"><option value="">Industry standard (built in)</option>${(U.fmts||[]).map(f=>`<option value="${f.id}" ${U.toolFmt===f.id?'selected':''}>${esc(f.name)}</option>`).join('')}</select><span class="note">Add your own on the <button type="button" class="lnk" data-a="go" data-x="templates">Templates</button> page.</span></div>`:'';
  return `<div class="ph"><div><div class="ph-t"><h1>${t[0]}</h1></div><p class="sub">${t[2]} On its own: no project, no approvals. For feature-by-feature work, use a project.</p></div></div>
  <div class="card"><div class="card-h"><h2>New ${t[0]}</h2></div><div class="pad">
   <div class="field"><label>Requirements document</label><div class="drop">${dropArt()}<label class="btn sec sm" style="margin:0">${ic('paperclip')}Choose files<input type="file" id="toolFile" accept=".pdf,.docx,.txt" multiple hidden></label><span class="note">PDF, DOCX or TXT, up to 10 files.</span></div>
   ${files.length?`<div class="row" style="gap:6px;flex-wrap:wrap;margin-top:8px">${files.map((f,i)=>`<span class="chip">${ic('file-text')}${esc(f.name)} <button type="button" class="lnk" data-a="toolRmFile" data-x="${i}" aria-label="Remove ${esc(f.name)}">${ic('x')}</button></span>`).join('')}</div>`:''}</div>
   <div class="field"><label for="toolPaste">Or paste the requirements</label><textarea id="toolPaste" rows="5" placeholder="Paste user stories, acceptance criteria or any requirement text">${esc(U.toolPaste||'')}</textarea></div>
   <div class="two"><div class="field"><label for="toolName">Name <span class="note">(optional)</span></label><input id="toolName" maxlength="110" value="${esc(U.toolName||'')}" placeholder="e.g. Checkout release 2.3"></div>${fmtSel}</div>
   <p class="note">${ic('info')} ${t[4]}</p>
   ${busy?`<div class="load"><div class="spin"></div><div><b>Working on your ${t[0]}…</b><div>This can take a minute. Keep this page open.</div></div></div>`:btn('Generate '+t[0],'toolRun',{cls:'ai',x:k,icon:'sparkles',why:U.busy?'An agent is already running.':''})}
  </div></div>
  <div class="card"><div class="card-h"><h2>History <span class="note">(${runs.length})</span></h2></div>
   ${runs.length?`<div class="tw"><table><thead><tr><th>Name</th><th>Made</th><th>Result</th><th></th></tr></thead><tbody>${runs.map(p=>`<tr><td><b>${esc(p.name)}</b><br><span class="note">${esc(p.desc)}</span></td><td class="nw">${fdt(p.created)}</td><td class="note">${esc(sum(p))}</td><td class="nw">${btn('Open','toolOpen',{cls:'sec sm',x:p.id,icon:'eye'})} ${btn('','toolMove',{cls:'sec sm only',x:p.id,icon:'folder-input',tip:'Move into a project'})} ${btn('','delProject',{cls:'danger sm only',x:p.id,icon:'trash-2',tip:'Delete'})}</td></tr>`).join('')}</tbody></table></div>`:`<div class="pad">${empty(t[1],'Nothing made yet','Upload or paste a requirements document above. Each result is kept here, so you can open, edit and export it later.')}</div>`}</div>`;
};
async function loadOne(p){p.files=(await api.listFiles(p.id)).map(fileFromApi);await loadFeatures(p);await loadWorkspace(p);await loadPlan(p);await loadScen(p);await loadTc(p)}
async function addRuns(){ // runs the server kept that this page does not know yet (e.g. after a failed later step)
  const have=new Set(S.projects.map(p=>p.id));
  for(const r of (await api.listProjects()).filter(r=>r.tool&&!have.has(r.id))){const p=Object.assign(mkProject({}),fromApi(r));S.projects.push(p);await loadOne(p)}
}
async function runTool(k){
  const files=(U.toolFiles||{})[k]||[],pasted=U.toolPaste||'';
  if(!files.length&&!pasted.trim())return toast('Choose a requirements file or paste the requirements first.','warn');
  if(U.busy)return toast('Wait for the agent to finish first.','warn');
  U.busy={k:'tool',pid:null};render();const t0=Date.now();
  try{
    const when=new Date().toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}).replace(',','');
    const name=(U.toolName||'').trim()||`${TOOLS[k][0]} · ${files.length?files.map(f=>f.name).join(', ').slice(0,50):'pasted text'} · ${when}`; // local time
    const r=await api.runTool(k,files,pasted,name,['test_cases','rtm'].includes(k)?U.toolFmt:null);
    const p=Object.assign(mkProject({}),fromApi(r.project));S.projects.push(p);await loadOne(p);
    S.runs.unshift({id:uid(),agent:TOOLS[k][0]+' tool',pid:p.id,date:now(),status:'Success',doc:TOOLS[k][0],v:1,dur:((Date.now()-t0)/1000).toFixed(1)+' s',model:''});
    U.busy=null;(U.toolFiles=U.toolFiles||{})[k]=[];U.toolPaste='';U.toolName='';S.cur=p.id;S.r={page:'ws',tab:TOOLS[k][3]};save();render();window.scrollTo(0,0);
    toast(`${TOOLS[k][0]} ready: ${p.name}. It is kept in the ${TOOLS[k][0]} history.`);
  }catch(err){U.busy=null;try{await addRuns()}catch(e){}save();render();toast(err.message,'bad')}
}

/* ---------- test case formats: the team's own layout ---------- */
const ROLE_LABEL={id:'Test case ID · app',feature:'Feature name · app',requirement:'Requirement IDs · app',scenario:'Scenario ID · app',title:'Title · AI',steps:'Steps · AI',expected:'Expected result · AI',preconditions:'Preconditions · AI',test_data:'Test data · AI',priority:'Priority · AI',automation:'Automation · AI',ai:'Extra column · AI fills it',actual:'Actual result · tester',status:'Status · tester',bug:'Bug ID · tester',comment:'Comments · tester',tester:'Extra column · tester fills it',fixed:'Same value on every row'};
const ownFmt=p=>p&&p.tcFormat&&p.tcFormat.id!=null?p.tcFormat:null; // null: the built-in industry-standard table
const colName=(F,role)=>{const c=F&&F.columns.find(c=>c.role===role);return c?c.name:''};
const stLabel=(F,s)=>{const m=(F&&F.status_map)||{};return Object.keys(m).find(k=>m[k]===s)||s};
const fmtBadge=(F,s)=>badge(s).replace(`>${esc(s)}<`,`>${esc(stLabel(F,s))}<`); // the colour of Qlarity's status, the team's word
function statusOptions(F,st){
  const m=(F&&F.status_map)||{},labels=Object.keys(m);
  if(!labels.length)return TC_STAT.map(o=>`<option ${o===st?'selected':''}>${o}</option>`).join('');
  const opts=[...(Object.values(m).includes('Not tested')?[]:[['Not tested','Not tested']]),...labels.map(l=>[l,m[l]])];
  if(!opts.some(o=>o[1]===st))opts.push([st,st]);
  let picked=false;return opts.map(([l,s])=>{const on=!picked&&s===st;if(on)picked=true;return `<option value="${esc(s)}" ${on?'selected':''}>${esc(l)}</option>`}).join('');
}
function extraInputs(F,t){
  if(!F)return '';const cols=F.columns.map((c,i)=>[c,i]).filter(([c])=>c.role==='ai'||c.role==='tester');if(!cols.length)return '';
  const f=t.fields||{};
  return `<div class="two">${cols.map(([c,i])=>`<div class="field"><label for="tf${i}">${esc(c.name)} <span class="note">(${c.role==='ai'?'written by the AI':'filled by the tester'})</span></label>${c.values.length?`<select id="tf${i}" style="width:100%"><option value=""></option>${c.values.map(o=>`<option ${o===f[c.name]?'selected':''}>${esc(o)}</option>`).join('')}${f[c.name]&&!c.values.includes(f[c.name])?`<option selected>${esc(f[c.name])}</option>`:''}</select>`:`<input id="tf${i}" maxlength="500" value="${esc(f[c.name]||'')}">`}</div>`).join('')}</div>`;
}
function extraValues(F){
  const out={ai:{},tester:{}};if(!F)return out;
  F.columns.forEach((c,i)=>{if((c.role==='ai'||c.role==='tester')&&$('tf'+i))out[c.role][c.name]=$('tf'+i).value.trim()});
  return out;
}
function fmtCell(p,F,c,t,bk){
  const f=t.fields||{},dash='<span class="note">—</span>',txt=s=>s?esc(s):dash;
  switch(c.role){
    case 'id':return `<td class="nw"><b>${esc(t.did)}</b>${t.did!==t.id?`<br><span class="note" title="The code the RTM and history use">${t.id}</span>`:''}${!t.link&&bk.includes(t.id)?'<br>'+brokenBadge:''}</td>`;
    case 'feature':return `<td>${esc((p.features.find(x=>x.id===t.feat)||{}).name||'')}</td>`;
    case 'requirement':return `<td class="nw">${txt(t.req)}</td>`;
    case 'scenario':return `<td class="nw">${tsCell(t)}${t.link&&!['ok','none'].includes(t.link.state)?`<br><span class="badge ${t.link.state==='missing'?'b-bad':'b-warn'}">${esc(t.ts)} ${t.link.state==='missing'?'deleted':'changed'}</span>`:''}</td>`;
    case 'title':return `<td style="min-width:180px">${esc(t.title)}</td>`;
    case 'steps':return `<td class="pre" style="min-width:220px">${esc(t.steps)}</td>`;
    case 'expected':return `<td style="min-width:180px">${esc(t.exp)}</td>`;
    case 'preconditions':return `<td>${txt(t.pre)}</td>`;
    case 'test_data':return `<td>${txt(t.data)}</td>`;
    case 'priority':return `<td>${badge(t.pri)}</td>`;
    case 'automation':return `<td>${badge(t.auto)}</td>`;
    case 'actual':return `<td>${txt(t.act)}</td>`;
    case 'status':return `<td>${fmtBadge(F,t.st)}</td>`;
    case 'bug':return `<td>${txt(t.bug)}</td>`;
    case 'comment':return `<td>${txt(t.com)}</td>`;
    case 'fixed':return `<td>${esc(c.value||'')}</td>`;
    default:return `<td>${txt(f[c.name])}</td>`;
  }
}
function fmtTable(p,F,list,bk){
  const head=F.columns.map(c=>`<th title="${esc(ROLE_LABEL[c.role]||'')}">${esc(c.name)}</th>`).join('');
  const split=F.numbering==='per_feature'&&new Set(list.map(t=>t.feat)).size>1; // IDs start again per feature, so say which feature a row is in
  const rows=list.map((t,n)=>{const prev=list[n-1],fname=(p.features.find(x=>x.id===t.feat)||{}).name||'No feature';
    return `${split&&(!prev||prev.feat!==t.feat)?`<tr><td colspan="${F.columns.length+1}" style="background:var(--bg)"><b>${esc(fname)}</b> <span class="note">· its own tab in the Excel export</span></td></tr>`:''}<tr>${F.columns.map(c=>{const val=(t.fields||{})[c.name];
      if(c.group&&c.role==='ai'&&prev&&prev.feat===t.feat&&val&&(prev.fields||{})[c.name]===val)return `<td class="note" title="${esc(val)} (same as the row above)">〃</td>`; // a merged group in the team's sheet
      return fmtCell(p,F,c,t,bk)}).join('')}<td class="act">${btn('','editTc',{cls:'sec sm only',x:t.id,icon:'pencil',tip:'Edit'})}${btn('','delTc',{cls:'danger sm only',x:t.id,icon:'trash-2',tip:'Delete (RTM updates)'})}</td></tr>`}).join('');
  return `<div class="tw"><table><thead><tr>${head}<th></th></tr></thead><tbody>${rows||`<tr><td colspan="${F.columns.length+1}">${empty('search-x','No test cases match','Clear the search or filters.')}</td></tr>`}</tbody></table></div>`;
}
const fmtNote=p=>{const F=p.tcFormat;if(!F)return '';return `Format: <b>${esc(F.name)}</b>${F.id==null?' (built in)':''}${F.numbering==='per_feature'?' · IDs start at '+esc(F.id_prefix)+'1'.padStart(F.id_digits,'0')+' in each feature':''} · change it in Project settings. &nbsp;·&nbsp; `};
async function fmtPreview(file,sheet){
  U.fmtFile=file;toast(`Reading ${file.name}…`);
  try{const r=await api.previewFormat(file,sheet);U.modal={kind:'fmt',f:r.format,sheets:r.sheets,sheet:r.sheet,rows:r.rows};renderModal()}
  catch(err){toast(err.message,'bad')}
}
function fmtRead(m){ // copy what is typed in the format form into m.f, so a redraw keeps it
  const d=m.f,val=id=>$(id)?$(id).value:null;if(!$('fname'))return;
  d.name=val('fname').trim();d.id_prefix=val('fpre');d.id_digits=Math.min(6,Math.max(1,+val('fdig')||3));d.numbering=val('fnum');
  d.columns=d.columns.map((c,i)=>{if(!$('fcn'+i))return c;const role=val('fcr'+i),raw=val('fcv'+i);
    return {...c,name:val('fcn'+i).trim(),role,values:role==='fixed'?[]:raw.split(',').map(s=>s.trim()).filter(Boolean),value:role==='fixed'?raw.trim():'',group:$('fcg'+i).checked}});
}
function fmtModal(m){
  const d=m.f,sw=d.style&&d.style.header_fill?`<span style="display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:-2px;background:#${esc(String(d.style.header_fill).slice(-6))}"></span> `:'';
  const roleSel=(c,i)=>`<select id="fcr${i}" aria-label="Who fills ${esc(c.name)}">${Object.keys(ROLE_LABEL).map(r=>`<option value="${r}" ${r===c.role?'selected':''}>${ROLE_LABEL[r]}</option>`).join('')}</select>`;
  return `<form class="modal wide" id="fmtForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${d.id?'Edit test case format':'New test case format'}</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb" style="max-height:66vh;overflow:auto">
   ${d.id?'':`<p class="note" style="margin-top:0">Read from <b>${esc(d.source)}</b>: ${m.rows} test case row${m.rows===1?'':'s'}. Nothing was sent to the AI. Check each column below, fix anything that is wrong, then save.</p>`}
   <div class="two"><div class="field"><label for="fname">Format name *</label><input id="fname" maxlength="80" value="${esc(d.name)}"></div>
   ${m.sheets&&m.sheets.length>1?`<div class="field"><label for="fsheet">Sheet to read <span class="note">(another sheet starts again)</span></label><select id="fsheet" style="width:100%">${m.sheets.map(s=>`<option ${s===m.sheet?'selected':''}>${esc(s)}</option>`).join('')}</select></div>`:'<div></div>'}</div>
   <div class="two"><div class="field"><label for="fpre">ID prefix</label><input id="fpre" maxlength="10" value="${esc(d.id_prefix)}"></div><div class="field"><label for="fdig">Digits</label><input id="fdig" type="number" min="1" max="6" value="${d.id_digits}"></div>
   <div class="field" style="grid-column:1/-1"><label for="fnum">Numbering</label><select id="fnum" style="width:100%"><option value="per_feature" ${d.numbering==='per_feature'?'selected':''}>Start again in each feature (one Excel tab per feature)</option><option value="project" ${d.numbering==='project'?'selected':''}>One numbering across the project (one Excel tab)</option></select></div></div>
   <div class="field"><label>Columns, in your sheet's order</label><span class="note">“Who fills it” decides where the value comes from. Extra columns the AI fills (like Module / Pages) are written in your style. <b>Group</b>: the cells are merged over a group of rows, like in your sheet.</span></div>
   <div class="tw" style="border:1px solid var(--line);border-radius:8px"><table><thead><tr><th>Column name</th><th>Who fills it</th><th>Allowed values <span class="note">(comma separated; empty: any text)</span></th><th>Group</th><th></th></tr></thead><tbody>
   ${d.columns.map((c,i)=>`<tr><td><input id="fcn${i}" maxlength="80" value="${esc(c.name)}" aria-label="Column ${i+1} name"></td><td>${roleSel(c,i)}</td><td><input id="fcv${i}" value="${esc(c.role==='fixed'?c.value:c.values.join(', '))}" placeholder="${c.role==='fixed'?'The value for every row':''}" aria-label="Allowed values for ${esc(c.name)}" style="width:100%"></td><td style="text-align:center"><input type="checkbox" id="fcg${i}" ${c.group?'checked':''} aria-label="Group ${esc(c.name)}"></td><td class="nw">${i?btn('','fmtColUp',{cls:'sec sm only',x:i,icon:'arrow-up',tip:'Move up'}):''}${btn('','fmtColDel',{cls:'danger sm only',x:i,icon:'trash-2',tip:'Remove column'})}</td></tr>`).join('')}
   </tbody></table></div>
   <div style="margin:8px 0 14px">${btn('Add column','fmtColAdd',{cls:'sec sm',icon:'plus'})}</div>
   ${(d.examples||[]).length?`<details><summary><b>${d.examples.length} example row${d.examples.length>1?'s':''}</b> the AI will copy for style (not content)</summary>${d.examples.map((r,n)=>`<div class="note" style="margin:8px 0;padding:8px;border:1px solid var(--line);border-radius:6px"><b>Example ${n+1}</b>${Object.entries(r).map(([k,v])=>`<div><b>${esc(k)}:</b> <span style="white-space:pre-wrap">${esc(v)}</span></div>`).join('')}</div>`).join('')}</details>`:'<p class="note">No example rows were found, so the AI follows the column names only.</p>'}
   ${d.style&&(d.style.title||d.style.header_fill)?`<p class="note">Excel look: ${sw}header ${d.style.header_fill?'#'+esc(String(d.style.header_fill).slice(-6)):''}${d.style.font?' · '+esc(d.style.font):''}${d.style.title?' · a title row above the header':''}. The Excel export uses it.</p>`:''}
   ${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div>
   <div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save format</button></div></form>`;
}
/* Import existing test cases from Excel: read the file (no AI, nothing saved), the person checks it, then import */
const impBtn=(sm='')=>`<label class="btn sec ${sm}" style="margin:0">${ic('upload')}Import from Excel<input type="file" id="tcImpFile" accept=".xlsx,.xlsm" hidden></label>`;
const IMP_ROLE={title:'Test case title',steps:'Steps',expected:'Expected result',preconditions:'Preconditions',test_data:'Test data',priority:'Priority',automation:'Automation',actual:'Actual result',status:'Status (the result)',bug:'Bug ID',comment:'Comment',requirement:'Requirement IDs (REQ or Jira key)',scenario:'Scenario ID (links the case)',id:'Original ID (kept as an extra column)',ai:'Extra column (kept by its name)',skip:'Do not import'};
async function tcImpPreview(file){
  const p=P();U.tcImpFile=file;toast(`Reading ${file.name}…`);
  try{const r=await api.previewTestCaseImport(p.id,file);
    U.modal={kind:'tcImp',pid:p.id,name:file.name,pv:r,sheets:r.sheets.map(s=>({...s,fsel:s.feature_id?String(s.feature_id):'new',replace:false})),cols:r.columns.map(c=>({...c,role:IMP_ROLE[c.role]?c.role:'ai'}))};renderModal()}
  catch(err){toast(err.message,'bad')}
}
function tcImpRead(m){ // copy the choices into m, so a redraw keeps them
  if(!$('tis0')&&m.sheets.length)return;
  m.sheets.forEach((s,i)=>{if(!$('tis'+i))return;s.include=$('tis'+i).checked;s.fsel=$('tif'+i).value;if($('tin'+i))s.new_feature=$('tin'+i).value.trim();s.replace=$('tir'+i)?$('tir'+i).value==='replace':false});
  m.cols.forEach((c,i)=>{if($('tic'+i))c.role=$('tic'+i).value});
}
function tcImpModal(m,p){
  const feats=m.pv.features,n=m.sheets.filter(s=>s.include).reduce((a,s)=>a+s.rows,0),title=m.cols.some(c=>c.role==='title');
  const fsel=(s,i)=>`<select id="tif${i}" aria-label="Feature for ${esc(s.sheet)}" style="width:100%">${feats.map(f=>`<option value="${f.id}" ${String(f.id)===s.fsel?'selected':''}>${esc(f.name)}</option>`).join('')}<option value="new" ${s.fsel==='new'?'selected':''}>New feature…</option></select>${s.fsel==='new'?`<input id="tin${i}" maxlength="80" value="${esc(s.new_feature)}" placeholder="New feature name" aria-label="New feature name for ${esc(s.sheet)}" style="margin-top:6px;width:100%">`:''}`;
  const had=s=>s.fsel!=='new'&&p.tc.some(t=>String(t.feat)===s.fsel&&t.link&&t.link.state==='none');
  const rows=m.sheets.map((s,i)=>`<tr><td style="text-align:center"><input type="checkbox" id="tis${i}" ${s.include?'checked':''} ${s.columns.length?'':'disabled'} aria-label="Import ${esc(s.sheet)}"></td><td><b>${esc(s.sheet)}</b>${s.samples.slice(0,2).map(x=>`<div class="note" title="${esc(x.title)}">${esc(x.title.length>90?x.title.slice(0,88)+'…':x.title)}</div>`).join('')}${s.warnings.map(w=>`<div class="note" style="color:var(--warn,#b45309)">${esc(w)}</div>`).join('')}</td><td class="nw">${s.rows}</td><td style="min-width:200px">${s.columns.length?fsel(s,i):'—'}</td><td style="min-width:170px">${had(s)?`<select id="tir${i}" aria-label="Earlier imports in this feature" style="width:100%"><option value="add">Keep them, add these</option><option value="replace" ${s.replace?'selected':''}>Replace them with these</option></select>`:'<span class="note">—</span>'}</td></tr>`).join('');
  const cols=m.cols.map((c,i)=>`<tr><td><b>${esc(c.name)}</b></td><td><select id="tic${i}" aria-label="${esc(c.name)} is imported as" style="width:100%">${Object.keys(IMP_ROLE).map(r=>`<option value="${r}" ${r===c.role?'selected':''}>${IMP_ROLE[r]}</option>`).join('')}</select></td></tr>`).join('');
  const sts=m.pv.statuses.map(s=>`<span class="nw">${esc(s.label)} → ${s.status?badge(s.status):'<b>unknown</b>, saved as Not tested'}</span>`).join(' &nbsp;·&nbsp; ');
  return `<form class="modal wide" id="tcImpForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">Import test cases</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb" style="max-height:66vh;overflow:auto">
   <p class="note" style="margin-top:0">Read from <b>${esc(m.name)}</b>. Nothing is saved yet and nothing is sent to the AI. Each sheet goes into one feature. The test cases come in as a <b>Draft</b>, not linked to scenarios, with their results; approve each feature when you have checked it. They get new IDs (TC-…); the original ID is kept.</p>
   <div class="field"><label>Sheets</label></div>
   <div class="tw" style="border:1px solid var(--line);border-radius:8px"><table><thead><tr><th>Import</th><th>Sheet</th><th>Test cases</th><th>Into feature</th><th>Earlier imports</th></tr></thead><tbody>${rows}</tbody></table></div>
   <div class="field" style="margin-top:16px"><label>Columns</label><span class="note">What each column holds. Change any guess that is wrong. Extra columns are kept on the test case under their own name.</span></div>
   <div class="tw" style="border:1px solid var(--line);border-radius:8px"><table><thead><tr><th>Column in your file</th><th>Imported as</th></tr></thead><tbody>${cols}</tbody></table></div>
   ${sts?`<p class="note" style="margin-top:12px"><b>Results:</b> ${sts}</p>`:''}
   ${title?'':'<div class="err">Pick the column that holds the test case title.</div>'}${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div>
   <div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit" ${m.busy||!n||!title?'disabled':''}>${m.busy?'Importing…':`Import ${n} test case${n===1?'':'s'}`}</button></div></form>`;
}
function fmtCard(){
  const list=U.fmts||[],used=id=>S.projects.filter(p=>p.fmt===id).map(p=>p.name);
  return `<div class="card"><div class="card-h"><h2>Test case formats</h2><label class="btn sec sm" style="margin:0">${ic('upload')}Upload your Excel<input type="file" id="fmtFile" accept=".xlsx,.xlsm" hidden></label></div>
   <div class="pad"><p class="note" style="margin-top:0">Upload a test case sheet your team already uses. Qlarity reads its columns, ID style, dropdowns and a few example rows (no AI), you check them, and the Test Case Agent then writes in that format. The Excel export uses the same layout. From Google Sheets: File &gt; Download &gt; Microsoft Excel (.xlsx).</p>
   <div class="tw" style="border:1px solid var(--line);border-radius:8px"><table><thead><tr><th>Format</th><th>Columns</th><th>IDs</th><th>Used by</th><th></th></tr></thead><tbody>
   ${list.map(f=>`<tr><td class="nw"><b>${esc(f.name)}</b>${f.source?`<br><span class="note">${esc(f.source)}</span>`:''}</td><td class="note">${f.columns.map(c=>esc(c.name)).join(' · ')}</td><td class="nw">${esc(f.id_prefix)}${'1'.padStart(f.id_digits,'0')}<br><span class="note">${f.numbering==='per_feature'?'per feature':'across the project'}</span></td><td class="note">${used(f.id).map(esc).join(', ')||'—'}</td><td class="nw">${btn('Edit','fmtEdit',{cls:'sec sm',x:f.id})}${btn('','fmtDel',{cls:'danger sm',x:f.id,icon:'trash-2',tip:'Delete'})}</td></tr>`).join('')}
   <tr><td class="nw"><b>Industry standard</b><br><span class="note">built in · used when a project picks no format</span></td><td class="note">Test Case ID · Requirement ID · Scenario ID · Title · Preconditions · Test Data · Steps · Expected Result · Priority · Automation · Actual Result · Status · Bug ID · Comments</td><td class="nw">TC-001<br><span class="note">across the project</span></td><td class="note">${S.projects.filter(p=>!p.fmt).map(p=>esc(p.name)).join(', ')||'—'}</td><td></td></tr>
   </tbody></table></div></div></div>`;
}

/* ---------- modals ---------- */
function renderModal(){
  const m=U.modal,root=$('modal');
  if(!m){root.innerHTML='';return}
  let h='';const p=P(m.pid);
  if(m.kind==='confirm')h=`<div class="modal" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${esc(m.title)}</h2><button class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb"><p>${esc(m.body)}</p></div><div class="mf"><button class="btn sec" data-a="close">Cancel</button><button class="btn ${m.danger?'danger':''}" data-a="confirmOk">${esc(m.ok)}</button></div></div>`;
  if(m.kind==='project'){const e=Object.assign({},m.edit?P():{},m.draft||{});h=`<form class="modal" id="projForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${m.edit?'Project settings':'Create New Project'}</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb">
   <div class="field"><label for="pn">Project Name *</label><input id="pn" maxlength="120" value="${esc(e.name||'')}" placeholder="e.g. Apex Checkout Phase 2">${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div>
   <div class="field"><label for="pd">Project Description</label><textarea id="pd" rows="3" maxlength="2000" placeholder="What is being built and tested">${esc(e.desc||'')}</textarea></div>
   <div class="field"><label for="pm">Workflow</label><select id="pm" style="width:100%"><option value="flexible" ${(e.mode||'flexible')==='flexible'?'selected':''}>Flexible: warn about unapproved inputs, let me go on</option><option value="guided" ${e.mode==='guided'?'selected':''}>Guided: block work on unapproved inputs</option></select></div>
   <div class="field"><label for="pfmt">Test case format</label><select id="pfmt" style="width:100%"><option value="">Industry standard (built in)</option>${(U.fmts||[]).map(f=>`<option value="${f.id}" ${e.fmt===f.id?'selected':''}>${esc(f.name)}</option>`).join('')}</select><span class="note">The columns, IDs and wording the Test Case Agent follows, and the layout of the Excel export. ${(U.fmts||[]).length?'':'Upload your own test case sheet on the Templates page to add yours.'}</span></div>
   <div class="two"><div class="field"><label for="pc">Client / Organization</label><input id="pc" maxlength="120" value="${esc(e.client||'')}"></div><div class="field"><label for="pt">Project Type</label><select id="pt" style="width:100%">${['Web application','E-commerce web application','Mobile application','Web portal','API / Backend service','Desktop application'].map(o=>`<option ${o===e.type?'selected':''}>${o}</option>`).join('')}</select></div>
   <div class="field"><label for="ps">Start Date</label><input id="ps" type="date" value="${esc(e.start||today())}"></div><div class="field"><label for="pst">Project Status</label><select id="pst" style="width:100%">${['Not Started','In Progress','On Hold','Completed'].map(o=>`<option ${o===(e.status||'Not Started')?'selected':''}>${o}</option>`).join('')}</select></div></div></div>
   <div class="mf">${m.edit?`<button type="button" class="btn danger" data-a="delProject" style="margin-right:auto">${ic('trash-2')}Delete project</button>`:''}<button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">${m.edit?'Save changes':'Create project'}</button></div></form>`}
  if(m.kind==='fmt')h=fmtModal(m);
  if(m.kind==='tcImp')h=tcImpModal(m,p);
  if(m.kind==='toolMove')h=`<form class="modal" id="toolMoveForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">Move into a project</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb"><p class="note" style="margin-top:0">Everything made so far moves with it. It then shows in Projects, and you can add features, more documents and approvals.</p><div class="field"><label for="tmn">Project name *</label><input id="tmn" maxlength="120" value="${esc(m.draft||'')}">${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div></div><div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Move</button></div></form>`;
  if(m.kind==='tplEdit'){const t=(U.tpls||[]).find(z=>z.id===m.id)||{};h=`<form class="modal" id="tplForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${m.id?'Edit':'New'} analysis template</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb"><div class="field"><label for="tn">Name *</label><input id="tn" maxlength="80" value="${esc(m.draftName!=null?m.draftName:t.name||'')}"></div><div class="field"><label for="ti">Guidance for the AI</label><textarea id="ti" rows="6" maxlength="4000" placeholder="For example: pay extra attention to security and login. Use the word 'order', not 'purchase'.">${esc(m.draftIns!=null?m.draftIns:t.instructions||'')}</textarea>${m.err?`<div class="err">${esc(m.err)}</div>`:''}<span class="note">It guides what the AI looks at. It cannot add requirements that are not in the documents.</span></div></div><div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save</button></div></form>`}
  if(m.kind==='feat'){const f=p.features.find(z=>z.id===m.id)||{};h=`<form class="modal" id="featForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">Rename feature</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb"><div class="field"><label for="fn">Feature name *</label><input id="fn" maxlength="80" value="${esc(m.draft!=null?m.draft:f.name||'')}">${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div></div><div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save</button></div></form>`}
  if(m.kind==='fileFeat'){const f=p.files.find(z=>String(z.id)===String(m.id))||{features:[]};h=`<form class="modal" id="fileFeatForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">Features of ${esc(f.name||'')}</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb"><div class="field"><label>This file covers *</label><div class="checks">${p.features.map(z=>`<label><input type="checkbox" name="ffeat" value="${z.id}" ${f.features.includes(z.id)?'checked':''}>${esc(z.name)}</label>`).join('')}</div>${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div><p class="note">Requirements are not moved. Re-run the analysis to use the new features.</p></div><div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save</button></div></form>`}
  if(m.kind==='req'){const r=m.id?p.reqs.find(x=>x.id===m.id):{};h=`<form class="modal" id="reqForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${m.id?'Edit '+m.id:'Add requirement'}</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb">
   ${p.reqApproved||cur(p,'plan')?gateBox('Changing requirements resets approval and marks linked documents Needs Review.'):''}
   <div class="two" style="margin-top:12px"><div class="field"><label for="rm">Module</label><input id="rm" value="${esc(r.module||'')}" list="mods"><datalist id="mods">${[...new Set(p.reqs.map(x=>x.module))].map(x=>`<option>${esc(x)}</option>`).join('')}</datalist></div><div class="field"><label for="rty">Type</label><select id="rty" style="width:100%">${['Functional','Non-functional'].map(o=>`<option ${o===r.type?'selected':''}>${o}</option>`).join('')}</select></div></div>
   <div class="field"><label for="rt">Requirement Title *</label><input id="rt" value="${esc(r.title||'')}">${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div>
   <div class="field"><label for="rd">Description</label><textarea id="rd" rows="3">${esc(r.desc||'')}</textarea></div>
   <div class="two"><div class="field"><label for="rs">Status</label><select id="rs" style="width:100%">${['Confirmed','Needs clarification','Vague','Assumption'].map(o=>`<option ${o===(r.status||'Assumption')?'selected':''}>${o}</option>`).join('')}</select></div><div class="field"><label for="rsrc">Source</label><input id="rsrc" value="${esc(r.source||'Manual entry')}"></div></div>
   <div class="field"><label for="rref">Jira key <span class="note">(optional, e.g. SHOP-123 · changing it alone keeps the approval)</span></label><input id="rref" maxlength="100" value="${esc(r.ref||'')}"></div></div>
   <div class="mf">${m.id?`<button type="button" class="btn danger" data-a="delReq" data-x="${m.id}" style="margin-right:auto">${ic('trash-2')}Delete</button>`:''}<button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save</button></div></form>`}
  if(m.kind==='scen'){const s=m.id?p.scen.find(x=>x.id===m.id):{},rs=ids(s.req);h=`<form class="modal" id="scenForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${m.id?'Edit '+m.id:'Add scenario · '+nextId(p.scen,'TS-')}</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb">
   <div class="field"><label>Related REQ IDs *</label><div class="checks">${p.reqs.map(r=>`<label><input type="checkbox" name="sreq" value="${r.id}" ${rs.includes(r.id)?'checked':''}>${r.id}</label>`).join('')}</div></div>
   <div class="field"><label for="stl">Test Scenario Title *</label><input id="stl" value="${esc(s.title||'')}"></div>
   <div class="field"><label for="sds">Scenario Description</label><textarea id="sds" rows="2">${esc(s.desc||'')}</textarea></div>
   <div class="two"><div class="field"><label for="sty">Test Type</label><select id="sty" style="width:100%">${['Positive','Negative','Boundary','Edge Case'].map(o=>`<option ${o===s.type?'selected':''}>${o}</option>`).join('')}</select></div><div class="field"><label for="spr">Priority</label><select id="spr" style="width:100%">${['High','Medium','Low'].map(o=>`<option ${o===(s.pri||'Medium')?'selected':''}>${o}</option>`).join('')}</select></div></div>
   ${m.err?`<div class="err">${esc(m.err)}</div>`:''}<p class="note">Module is taken from the first linked requirement.</p></div>
   <div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save scenario</button></div></form>`}
  if(m.kind==='tc'){const t=m.id?p.tc.find(x=>x.id===m.id):{auto:'No',st:'Not tested',fields:{}},rs=ids(t.req),F=ownFmt(p),L=(r,d)=>esc(colName(F,r)||d);h=`<form class="modal wide" id="tcForm" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${m.id?'Edit '+m.id:'Add test case · ID '+nextId(p.tc,'TC-')+' (assigned by the app)'}</h2><button type="button" class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb">
   <div class="two">${p.tcInfo?`<div class="field"><label>Stories covered</label><p class="note">${t.req?esc(t.req)+'. ':''}Taken from the scenario when you save.</p></div>`:`<div class="field"><label>Stories covered (REQ IDs) *</label><div class="checks">${p.reqs.map(r=>`<label><input type="checkbox" name="treq" value="${r.id}" ${rs.includes(r.id)?'checked':''}>${r.id}</label>`).join('')}</div></div>`}
   <div><div class="field"><label for="tts">Test scenario${t.link&&t.link.state==='none'?'':' *'}</label><select id="tts" style="width:100%"><option value="">${t.link&&t.link.state==='none'?'Not linked yet (imported)':'Select a scenario'}</option>${t.ts&&!p.scen.some(s=>s.id===t.ts)?`<option value="" selected>${esc(t.ts)} (deleted) - pick another</option>`:''}${p.scen.map(s=>`<option value="${s.id}" ${s.id===t.ts?'selected':''}>${s.id} · ${esc(s.title)}</option>`).join('')}</select></div>
   <div class="field"><label for="ttl">${L('title','Test case')} *</label><input id="ttl" value="${esc(t.title||'')}"></div></div></div>
   <div class="two"><div class="field"><label for="tsp">${L('steps','Test Steps')}</label><textarea id="tsp" rows="4" placeholder="1. ...&#10;2. ...">${esc(t.steps||'')}</textarea></div><div class="field"><label for="tex">${L('expected','Expected res')}</label><textarea id="tex" rows="4">${esc(t.exp||'')}</textarea></div></div>
   <div class="two"><div class="field"><label for="tpre">Preconditions</label><textarea id="tpre" rows="2">${esc(t.pre||'')}</textarea></div><div class="field"><label for="tdat">Test data</label><textarea id="tdat" rows="2">${esc(t.data||'')}</textarea></div></div>
   <div class="two"><div class="field"><label for="tac">${L('actual','Actual result')}</label><input id="tac" value="${esc(t.act||'')}"></div><div class="field"><label for="tbg">Bug tickets</label><input id="tbg" value="${esc(t.bug||'')}" placeholder="e.g. APX-214"></div>
   <div class="field"><label for="tstt">${L('status','Status')}</label><select id="tstt" style="width:100%">${statusOptions(F,t.st)}</select></div><div class="field"><label for="tau">Automation</label><select id="tau" style="width:100%">${['Yes','No','Candidate'].map(o=>`<option ${o===t.auto?'selected':''}>${o}</option>`).join('')}</select></div></div>
   <div class="field"><label for="tcm">${L('comment','Comment')}</label><input id="tcm" value="${esc(t.com||'')}"></div>${extraInputs(F,t)}${m.err?`<div class="err">${esc(m.err)}</div>`:''}</div>
   <div class="mf"><button type="button" class="btn sec" data-a="close">Cancel</button><button class="btn" type="submit">Save test case</button></div></form>`}
  if(m.kind==='doc'){const d=p.docs[m.k],vs=d.versions,v=vs.find(x=>x.v===m.v)||vs[vs.length-1],latest=v===vs[vs.length-1],k=m.k,editable=['overview','analysis'].includes(k);
   h=`<div class="modal wide" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><div><h2 id="mt">${DOCS[k][0]} · v${v.v}</h2><div class="row note" style="margin-top:4px">${esc(p.name)} · ${badge(v.st)} ${latest&&p.nr[k]?badge('Needs Review'):''} ${v.appBy?'Approved by '+esc(v.appBy):''}</div></div><button class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div>
   <div class="docwrap">${m.edit?`<div class="md" style="padding:16px"><label for="dmd">Markdown</label><textarea id="dmd" style="min-height:52vh;font-size:13px">${esc(v.content)}</textarea></div>`:`<div class="md">${mdHtml(v.content)}</div>`}
   <div class="vers"><h4>Version history</h4>${[...vs].reverse().map(x=>`<button data-a="docv" data-x="${x.v}" aria-current="${x===v}"><b>v${x.v} ${badge(x.st)}</b><span class="note">${fdt(x.date)} · ${esc(x.by)}</span>${x.appBy?`<span class="note">Approved by ${esc(x.appBy)}</span>`:''}</button>`).join('')}</div></div>
   <div class="mf">${m.edit?`<button class="btn sec" data-a="docEditCancel">Cancel</button><button class="btn" data-a="docSave">${ic('save')}Save${v.st==='Approved'||v.st==='In Review'?' as new version':' draft'}</button>`:
   `${latest?(editable?btn('Edit','docEdit',{cls:'sec',icon:'pencil'}):btn('Edit in workspace','docGo',{cls:'sec',icon:'pencil'}))+lifeBtn(p,k):`<span class="note" style="margin-right:auto">Older version: read only.</span>`}
    ${btn('Copy Markdown','copyDoc',{cls:'sec',icon:'copy'})}${btn('Export Markdown','mdv',{cls:'sec',icon:'file-down'})}${sheetRows(p,k)&&latest?btn('Export Excel','xlsx',{cls:'sec',x:k,icon:'sheet'}):''}`}</div></div>`}
  if(m.kind==='run'){const r=S.runs.find(x=>x.id===m.id),pp=P(r.pid);h=`<div class="modal" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${esc(r.agent)}</h2><button class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb" style="display:grid;gap:14px">
   <dl class="dl"><dt>Project</dt><dd>${esc(pp.name)}</dd><dt>Executed</dt><dd>${fdt(r.date)}</dd><dt>Status</dt><dd>${badge(r.status)}</dd><dt>Duration</dt><dd>${esc(r.dur)}</dd><dt>Output</dt><dd>${esc(r.doc)} v${r.v} (saved as Draft)</dd><dt>Model</dt><dd>${r.agent.startsWith('RTM')?'None (rule-based)':esc(r.model||'Simulated in prototype')}</dd></dl>
   <p class="note">Steps: gate check passed → loaded approved project context → ${r.agent.startsWith('RTM')?'computed links in code':'generated structured output and validated it'} → saved a new version.</p></div><div class="mf">${btn('Open project','open',{cls:'sec',x:r.pid})}<button class="btn" data-a="close">Close</button></div></div>`}
  if(m.kind==='tpl'){const t=TPL[m.i],sample=S.projects.find(x=>cur(x,t[3]));h=`<div class="modal wide" role="dialog" aria-modal="true" aria-labelledby="mt"><div class="mh"><h2 id="mt">${t[0]} template</h2><button class="icon-btn" data-a="close" aria-label="Close">${ic('x')}</button></div><div class="mb md" style="max-height:62vh;overflow:auto">
   <p class="note">Example filled from ${esc(sample.name)}.</p>${mdHtml(cur(sample,t[3]).content)}</div><div class="mf"><button class="btn" data-a="close">Close</button></div></div>`}
  root.innerHTML=`<div class="overlay" data-a="overlay">${h}</div>`;icons();fancySelects();
  const f=root.querySelector('input:not([type=checkbox]),textarea,select')||root.querySelector('[data-a=confirmOk]')||root.querySelector('[data-a=close]');if(f)f.focus();
}

/* ---------- render ---------- */
function icons(){try{if(window.lucide)window.lucide.createIcons({attrs:{'stroke-width':1.75}})}catch(e){}}
window.__icons=icons;
function render(){
  const a=document.activeElement,fid=a&&a.id,sel=a&&a.selectionStart!=null?[a.selectionStart,a.selectionEnd]:null;
  if(U.loading){$('app').innerHTML='<p style="padding:40px;font-family:Inter,sans-serif;color:#64748B">Loading Qlarity…</p>';return}
  if(U.err){$('app').innerHTML=`<div class="wrap" style="padding:60px 0">${empty('triangle-alert','Cannot load projects',esc(U.err),btn('Try again','retry',{icon:'refresh-cw'}))}</div>`;icons();return}
  const free=S.r.page==='tool'||['templates','settings','help'].includes(S.r.page)||(S.r.page==='ws'&&P()&&P().tool);
  if(!REAL().length&&!free){$('app').innerHTML=`<div class="wrap" style="padding:60px 0">${empty('folder-plus','Welcome to Qlarity','Create a project to work feature by feature, or use one tool on its own: upload a requirements document and get a test plan or test cases straight away.',btn('Create New Project','newProject',{icon:'folder-plus'})+' '+btn('Test plan from a document','go',{cls:'sec',x:'tool:plan',icon:'clipboard-list'})+' '+btn('Test cases from a document','go',{cls:'sec',x:'tool:test_cases',icon:'list-checks'}))}</div>`;icons();return}
  if(S.projects.length&&!P(S.cur))S.cur=S.projects[0].id;
  const page=V[S.r.page]?S.r.page:'dashboard';
  $('app').innerHTML=`<div class="app pg-${page} ${S.side?'col':''}">${sidebar()}<div><div class="top"><div class="wrap top-in"><button class="icon-btn" data-a="side" aria-label="Collapse sidebar">${ic(S.side?'panel-left-open':'panel-left-close')}<span class="sr">☰</span></button><nav class="crumb" aria-label="Breadcrumb">${crumbs()}</nav><span class="date">${new Date().toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}</span></div></div><main class="content wrap">${V[page]()}</main></div></div>`;
  if(fid){const e=$(fid);if(e){e.focus();if(sel&&e.setSelectionRange)try{e.setSelectionRange(sel[0],sel[1])}catch(x){}}}
  icons();themeMotion();
}
/* New theme: our own dropdown in place of the browser's. The real <select> stays in the page, hidden, and keeps the
   value: every form, filter and change handler works as before. Mouse, keyboard (arrows, Enter, Esc, type to jump) and a search box on long lists */
const DD_CHEV='<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
const DD_TICK='<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7"/></svg>';
function fancySelects(){
  if(!LIVE())return;
  if(U.dd&&!U.dd.b.isConnected)ddClose();
  document.querySelectorAll(NEWT()?'select:not([multiple]):not(.tn-native)':'.pg-projects .content select:not([multiple]):not(.tn-native)').forEach(s=>{
    const w=document.createElement('span'),b=document.createElement('button'),l=s.id&&document.querySelector(`label[for="${s.id}"]`);
    w.className='tn-sel';if(s.style.width)w.style.width=s.style.width;
    b.type='button';b.className='tn-sel-b';b.setAttribute('aria-haspopup','listbox');b.setAttribute('aria-expanded','false');b.disabled=s.disabled;
    if(s.id)b.id='tnb-'+s.id;
    b.dataset.lab=(s.getAttribute('aria-label')||(l?l.textContent:'')).split('(')[0].trim();
    s.parentNode.insertBefore(w,s);w.append(b,s);
    s.classList.add('tn-native');s.tabIndex=-1;s.setAttribute('aria-hidden','true');
    ddLabel(s,b);
    b.addEventListener('click',()=>U.dd&&U.dd.s===s?ddClose():ddOpen(s,b));
    b.addEventListener('keydown',e=>{if(['ArrowDown','ArrowUp','Enter',' '].includes(e.key)){e.preventDefault();ddOpen(s,b)}});
    s.addEventListener('focus',()=>b.focus());
  });
  if(U.ddFocus){const b=$('tnb-'+U.ddFocus);U.ddFocus=null;if(b)b.focus()}
}
function ddLabel(s,b){const o=s.options[s.selectedIndex],t=o?o.text.trim():'';b.innerHTML=`<span class="v${t?'':' ph'}">${esc(t||'Choose…')}</span>${DD_CHEV}`;if(b.dataset.lab)b.setAttribute('aria-label',`${b.dataset.lab}: ${t||'nothing chosen'}`)}
function ddOpen(s,b){
  ddClose();
  const opts=[...s.options],r=b.getBoundingClientRect(),many=opts.length>8,pop=document.createElement('div');
  pop.className='tn-pop';
  pop.innerHTML=`${many?'<div class="tn-pop-s"><input type="text" placeholder="Search…" aria-label="Search the list" aria-controls="tn-lb" autocomplete="off"></div>':''}<div class="tn-pop-l" role="listbox" tabindex="-1" id="tn-lb"${b.dataset.lab?` aria-label="${esc(b.dataset.lab)}"`:''}>${opts.map((o,i)=>`<div class="tn-opt${o.selected?' on':''}${o.disabled?' off':''}" role="option" id="tn-o${i}" data-i="${i}" aria-selected="${o.selected}"${o.disabled?' aria-disabled="true"':''} style="--d:${Math.min(i,10)*16}ms"><span>${o.text.trim()?esc(o.text):'<span class="ph">None</span>'}</span>${DD_TICK}</div>`).join('')}</div>`;
  document.body.appendChild(pop);
  const h=pop.offsetHeight,below=innerHeight-r.bottom,up=below<h+12&&r.top>below;
  pop.style.minWidth=r.width+'px';pop.style.left=Math.max(8,Math.min(r.left,innerWidth-pop.offsetWidth-8))+'px';pop.style.top=(up?r.top-h-6:r.bottom+6)+'px';pop.classList.toggle('up',up);
  b.setAttribute('aria-expanded','true');b.setAttribute('aria-controls','tn-lb');
  const d=U.dd={s,b,pop,act:Math.max(0,s.selectedIndex),q:'',qt:0},list=pop.querySelector('.tn-pop-l'),find=pop.querySelector('input');
  ddMove(0);(find||list).focus();
  pop.addEventListener('mousedown',e=>{if(!e.target.closest('input'))e.preventDefault()});
  pop.addEventListener('click',e=>{const o=e.target.closest('.tn-opt');if(o&&!o.classList.contains('off'))ddPick(+o.dataset.i)});
  pop.addEventListener('mousemove',e=>{const o=e.target.closest('.tn-opt');if(o&&!o.classList.contains('off')&&+o.dataset.i!==d.act){d.act=+o.dataset.i;ddMove(0,true)}});
  pop.addEventListener('keydown',ddKey);
  if(find)find.addEventListener('input',()=>{const q=find.value.trim().toLowerCase();pop.querySelectorAll('.tn-opt').forEach(o=>o.hidden=!!q&&!opts[+o.dataset.i].text.toLowerCase().includes(q));
    const f=pop.querySelector('.tn-opt:not([hidden]):not(.off)');if(f){d.act=+f.dataset.i;ddMove(0)}});
}
function ddMove(step,noScroll){
  const d=U.dd;if(!d)return;const els=[...d.pop.querySelectorAll('.tn-opt:not([hidden]):not(.off)')];if(!els.length)return;
  let k=els.findIndex(o=>+o.dataset.i===d.act);k=Math.max(0,Math.min(els.length-1,(k<0?0:k)+step));d.act=+els[k].dataset.i;
  d.pop.querySelectorAll('.tn-opt.act').forEach(o=>o.classList.remove('act'));els[k].classList.add('act');
  d.pop.querySelectorAll('.tn-pop-l,.tn-pop-s input').forEach(x=>x.setAttribute('aria-activedescendant',els[k].id));
  if(!noScroll)els[k].scrollIntoView({block:'nearest'});
}
function ddKey(e){
  const d=U.dd;if(!d)return;const typing=e.target.tagName==='INPUT';
  if(e.key==='ArrowDown'){e.preventDefault();ddMove(1)}
  else if(e.key==='ArrowUp'){e.preventDefault();ddMove(-1)}
  else if(e.key==='Home'&&!typing){e.preventDefault();ddMove(-999)}
  else if(e.key==='End'&&!typing){e.preventDefault();ddMove(999)}
  else if(e.key==='Enter'||(e.key===' '&&!typing)){e.preventDefault();ddPick(d.act)}
  else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();const b=d.b;ddClose();b.focus()}
  else if(e.key==='Tab'){const b=d.b;ddClose();b.focus()}
  else if(e.key.length===1&&!typing){d.q=(Date.now()-d.qt>700?'':d.q)+e.key.toLowerCase();d.qt=Date.now();
    const i=[...d.s.options].findIndex(o=>!o.disabled&&o.text.trim().toLowerCase().startsWith(d.q));if(i>=0){d.act=i;ddMove(0)}}
}
function ddPick(i){
  const d=U.dd;if(!d)return;const {s,b}=d,changed=s.selectedIndex!==i;
  ddClose();s.selectedIndex=i;ddLabel(s,b);b.focus();
  if(changed){if(s.id)U.ddFocus=s.id;s.dispatchEvent(new Event('change',{bubbles:true}));U.ddFocus=null}
}
function ddClose(){const d=U.dd;if(!d)return;U.dd=null;d.b.setAttribute('aria-expanded','false');d.b.removeAttribute('aria-controls');d.pop.classList.add('bye');setTimeout(()=>d.pop.remove(),140)}
document.addEventListener('mousedown',e=>{const d=U.dd;if(d&&!d.pop.contains(e.target)&&!d.b.contains(e.target))ddClose()},true);
document.addEventListener('scroll',e=>{const d=U.dd;if(d&&!d.pop.contains(e.target))ddClose()},true);
window.addEventListener('resize',()=>ddClose());
/* New theme (preview, ?theme=new): entrances play once per page, not on every redraw; numbers count up */
function themeMotion(){
  if(!LIVE())return;
  fancySelects();
  const key=[S.r.page,S.r.tab,S.cur].join('|'),fresh=key!==U.animKey,root=$('app').firstElementChild;U.animKey=key;
  if(root)root.classList.toggle('still',!fresh);
  if(!fresh||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  document.querySelectorAll(NEWT()?'.kpi b,.pc-res b,.pc-prog b,.pl-n b,.pl-prog b':'.pc-res b,.pc-prog b,.pl-n b,.pl-prog b').forEach(b=>{const m=/^(\d+)(%?)$/.exec(b.textContent.trim());if(!m||+m[1]<2)return;const end=+m[1],t0=performance.now();
    const step=t=>{const k=Math.min(1,(t-t0)/800);b.textContent=Math.round(end*(1-Math.pow(1-k,3)))+m[2];if(k<1)requestAnimationFrame(step)};b.textContent='0'+m[2];requestAnimationFrame(step)});
}
function burst(x,y){ // a few violet and gold sparks, for an approval
  if(!document.documentElement.classList.contains('theme-new'))return;
  const b=document.createElement('div');b.className='tn-burst';b.style.left=x+'px';b.style.top=y+'px';
  b.innerHTML=Array.from({length:14},(_,i)=>{const a=i/14*Math.PI*2,d=40+Math.random()*36;return `<i style="--x:${Math.cos(a)*d}px;--y:${Math.sin(a)*d}px;background:${i%3?'#5B4BE0':'#FEC364'}"></i>`}).join('');
  document.body.appendChild(b);setTimeout(()=>b.remove(),1000);
}

/* ---------- events ---------- */
function go(x){const [page,tab]=x.split(':');if(page!=='ws'&&page!=='tool'&&P()&&P().tool&&REAL().length)S.cur=REAL()[0].id;S.r={page,tab:tab||S.r.tab||'overview'};if(page==='ws'&&!tab)S.r.tab='overview';save();render();window.scrollTo(0,0)}
async function addFiles(list){
  const p=P();let added=0;
  for(const f of [...list]){
    const ext=(f.name.split('.').pop()||'').toUpperCase();
    if(!['PDF','DOCX','TXT'].includes(ext)){toast(`${f.name}: only PDF, DOCX and TXT files are supported.`,'bad');continue}
    if(f.size>20*1024*1024){toast(`${f.name} is over 20 MB. Split it or paste the relevant sections.`,'bad');continue}
    const same=z=>z.name.toLowerCase()===f.name.toLowerCase(),replacing=p.files.some(same);
    try{
      const r=fileFromApi(await api.uploadFile(p.id,f,p.upFeat));
      p.files=p.files.filter(z=>!same(z)).concat(r);added++;
      if(r.status==='No text found')toast(`${r.name} has no readable text. It may be a scanned document. Paste the requirement text instead.`,'warn');
      else if(r.status==='Failed')toast(`${r.name} could not be read. It may be damaged or password protected.`,'bad');
      else toast(`${r.name} ${replacing?'replaced with the new copy':'uploaded'}.`);
    }catch(err){toast(err.message,'bad')}
  }
  if(!added)return;
  try{await loadFeatures(p)}catch(err){toast(err.message,'bad')}
  if(p.status==='Not Started')p.status='In Progress';p.updated=now();if(p.analysis)toast('Files changed after analysis. Re-run the analysis to include them.','warn');log(p,'info',`Requirement files uploaded to ${p.name}`);save();render();
}
const SAMPLE_TEXT='Apex Checkout requirements (sample)\n\nCHK-01 As a shopper, I can add products to my shopping cart.\nCHK-02 As a shopper, I can update product quantities in my cart.\nCHK-03 As a shopper, I can remove products from my cart.\nCHK-05 As a shopper, I can apply a discount coupon.\nCHK-12 As a guest, I can proceed to checkout without an account.\nCHK-07 As a shopper, I can select a delivery address.\nCHK-09 As a shopper, I can complete payment.\nBRD 6.4 Payment should be processed quickly.';
document.addEventListener('click',e=>{
  const el=e.target.closest('[data-a]');if(!el)return;const a=el.dataset.a,x=el.dataset.x,m=U.modal;
  if(a==='overlay'){if(e.target===el)closeModal();return}
  const p=el.dataset.p?P(el.dataset.p):m&&m.pid?P(m.pid):P();
  if(U.editPlan&&['go','tab','open'].includes(a)&&!(a==='tab'&&x==='plan')){confirmBox('Discard plan changes?','You have unsaved edits in the QA Test Plan.','Discard',()=>{U.editPlan=null;el.click()},true);return}
  if(U.busy&&['editReq','editScen','editTc','delTc','reviewTc','delScen','delReq','editPlan','rmFile','approveReq','review','approve','markAns','editAns','reopenReq','delProject','featDel'].includes(a)){toast('Wait for the agent to finish first.','warn');return}
  switch(a){
  case 'retry':loadProjects();break;
  case 'go':closeModal();go(x);break;
  case 'side':S.side=!S.side;save();render();break;
  case 'open':closeModal();S.cur=x;go('ws:overview');break;
  case 'tab':S.r={page:'ws',tab:x};save();render();window.scrollTo(0,0);break;
  case 'view':U.view=x;render();break;
  case 'newProject':U.modal={kind:'project'};renderModal();break;
  case 'editProject':U.modal={kind:'project',edit:true};renderModal();break;
  case 'close':closeModal();break;
  case 'confirmOk':{const fn=m.fn;closeModal();fn();break}
  case 'run':runAgent(p,x);break;
  case 'review':sendReview(p,x);if(m&&m.kind==='doc')renderModal();break;
  case 'approve':closeModal();approveDoc(p,x);break;
  case 'md':exportMd(p,x);break;
  case 'xlsx':exportXlsx(p,x);break;
  case 'doc':U.modal={kind:'doc',pid:p.id,k:x};renderModal();break;
  case 'docv':m.v=+x;m.edit=false;renderModal();break;
  case 'docEdit':m.edit=true;renderModal();break;
  case 'docEditCancel':m.edit=false;renderModal();break;
  case 'docGo':{const k=m.k;closeModal();S.cur=p.id;go('ws:'+k);break}
  case 'docSave':{const d=p.docs[m.k],c=d.versions[d.versions.length-1],val=$('dmd').value;
    if(c.st==='Approved'||c.st==='In Review'){const nv=newVersion(p,m.k,ME());nv.content=val;toast(`Saved as v${nv.v} (Draft). v${c.v} is kept.`,'warn')}else{c.content=val;c.date=now();c.by=ME();toast('Draft saved.')}
    if(m.k==='analysis'&&p.reqApproved){api.reopenRequirements(p.id).catch(()=>{});p.reqApproved=false;refreshReview(p).then(()=>render())}
    m.edit=false;m.v=null;log(p,'info',`${ME()} edited ${DOCS[m.k][0]} in ${p.name}`);save();render();renderModal();break}
  case 'copyDoc':{const d=p.docs[m.k],v=d.versions.find(z=>z.v===m.v)||d.versions[d.versions.length-1];copyText(v.content,'Markdown copied.');break}
  case 'mdv':{const d=p.docs[m.k],v=d.versions.find(z=>z.v===m.v)||d.versions[d.versions.length-1];exportMd(p,m.k,v);break}
  case 'run-detail':U.modal={kind:'run',id:x};renderModal();break;
  case 'tpl':U.modal={kind:'tpl',i:+x};renderModal();break;
  case 'tplEdit':U.modal={kind:'tplEdit',id:x?+x:null};renderModal();break;
  case 'toolRun':runTool(x);break;
  case 'toolRmFile':{const k=S.r.tab;U.toolFiles[k].splice(+x,1);render();break}
  case 'toolOpen':{const q=P(x);if(q){S.cur=q.id;S.r={page:'ws',tab:TOOLS[q.tool]?TOOLS[q.tool][3]:'overview'};save();render();window.scrollTo(0,0)}break}
  case 'toolMove':{const q=P(x);if(q)U.modal={kind:'toolMove',pid:q.id,draft:q.name};renderModal();break}
  case 'fmtEdit':{const f=(U.fmts||[]).find(z=>z.id===+x);if(f){U.modal={kind:'fmt',f:JSON.parse(JSON.stringify(f))};renderModal()}break}
  case 'fmtColAdd':fmtRead(m);m.f.columns.push({name:'',role:'ai',values:[],value:'',group:false,width:18});renderModal();break;
  case 'fmtColDel':fmtRead(m);m.f.columns.splice(+x,1);renderModal();break;
  case 'fmtColUp':{fmtRead(m);const i=+x,c=m.f.columns;if(i>0)[c[i-1],c[i]]=[c[i],c[i-1]];renderModal();break}
  case 'fmtDel':{const f=(U.fmts||[]).find(z=>z.id===+x);if(!f)break;const users=S.projects.filter(q=>q.fmt===f.id);confirmBox('Delete format?',`${f.name} will be deleted.${users.length?` ${users.map(q=>q.name).join(', ')} will go back to the industry-standard format.`:''} Test cases are kept.`,'Delete',async()=>{try{await api.deleteFormat(f.id);await loadFormats();for(const q of users){q.fmt=null;if(q.tcInfo)applyTc(q,await api.getTestCases(q.id))}save();render();toast('Format deleted.')}catch(err){toast(err.message,'bad')}},true);break}
  case 'tplDel':{const t=(U.tpls||[]).find(z=>z.id===+x);if(!t)break;confirmBox('Delete template?',`${t.name} will be deleted. Analyses already made with it keep its name.`,'Delete',async()=>{try{await api.deleteTemplate(t.id);await loadTemplates();save();render();toast('Template deleted.')}catch(err){toast(err.message,'bad')}},true);break}
  case 'featEdit':U.modal={kind:'feat',pid:p.id,id:+x};renderModal();break;
  case 'fileFeat':U.modal={kind:'fileFeat',pid:p.id,id:x};renderModal();break;
  case 'featUp':case 'featDown':{const order=p.features.map(f=>f.id),i=order.indexOf(+x),j=a==='featUp'?i-1:i+1;if(i<0||j<0||j>=order.length)break;[order[i],order[j]]=[order[j],order[i]];
    api.reorderFeatures(p.id,order).then(r=>{p.features=r;save();render()}).catch(err=>toast(err.message,'bad'));break}
  case 'featDel':{const f=p.features.find(z=>z.id===+x);if(!f)break;const to=p.features.find(z=>z.id!==f.id);if(!to){toast('A project keeps at least one feature.','warn');break}
    confirmBox('Delete feature?',`${f.name} will be deleted. Its ${f.requirement_count} requirement(s) and ${f.file_count} file(s) move to ${to.name}. Nothing else is removed.`,'Delete',async()=>{try{await api.deleteFeature(p.id,f.id);await loadFeatures(p)}catch(err){toast(err.message,'bad');return}log(p,'info',`Feature ${f.name} deleted in ${p.name}`);save();render();toast('Feature deleted.')},true);break}
  case 'rmFile':{const f=p.files.find(z=>String(z.id)===String(x));if(!f)break;confirmBox('Remove file?',`${f.name} will be removed from ${p.name}. Generated documents are not changed.`,'Remove',async()=>{try{await api.deleteFile(p.id,f.id)}catch(err){if(err.status!==404){toast(err.message,'bad');return}}p.files=p.files.filter(z=>z.id!==f.id);try{await loadFeatures(p)}catch(e){}log(p,'info',`${f.name} removed from ${p.name}`);save();render();toast('File removed.')},true);break}
  case 'sampleText':p.pasted=SAMPLE_TEXT;if(p.status==='Not Started')p.status='In Progress';save();render();toast('Sample requirement text loaded.');break;
  case 'saveAns':save();toast(`Answer for ${x} saved. It stays Open until you mark it answered.`);break;
  case 'sampleAns':{const q=p.qs.find(z=>z.id===x);q.answer=q.sample;save();render();$('ans-'+x)&&$('ans-'+x).focus();break}
  case 'exportQs':window.location.href=api.questionsExcelUrl(p.id);toast('Downloading the clarification questions as Excel.');break;
  case 'emailQs':api.questionsEmail(p.id).then(t=>copyText(t,'Email text copied. Paste it into your mail app.')).catch(err=>toast(err.message,'bad'));break;
  case 'markAns':{const q=p.qs.find(z=>z.id===x);if(!q.answer.trim()){toast(`Write an answer for ${x} first.`,'bad');$('ans-'+x).focus();return}
    const was=p.reqApproved;api.answerQuestion(p.id,x,q.answer).then(r=>{q.answer=r.answer;q.status=r.status;if(was)reqChanged(p,`${x} answer changed`);else refreshReview(p).then(()=>render()); // an answer is part of a requirement's fingerprint
    log(p,'info',`${ME()} answered ${x} (${q.req}) in ${p.name}`);save();render();toast(openQ(p)?`${x} answered. ${openQ(p)} remaining.`:'All questions answered. You can approve the requirements now.')}).catch(err=>toast(err.message,'bad'));break}
  case 'editAns':{const q=p.qs.find(z=>z.id===x);api.reopenQuestion(p.id,x).then(()=>{q.status='Open';save();render();$('ans-'+x)&&$('ans-'+x).focus()}).catch(err=>toast(err.message,'bad'));break}
  case 'approveReq':approveReq(p);break;
  case 'reopenReq':confirmBox('Reopen requirements?','Requirement approval is removed so answers can change. The QA Plan, Test Scenarios and Test Cases are marked Needs Review only if a requirement or an answer actually changes. Approved versions are kept.','Reopen',async()=>{try{await api.reopenRequirements(p.id)}catch(err){if(err.status!==409)return toast(err.message,'bad')}reqChanged(p,'Requirements reopened');save();render()},true);break;
  case 'editPlan':U.editPlan={pid:p.id,s:clone(p.plan)};render();break;
  case 'cancelPlan':U.editPlan=null;render();break;
  case 'savePlan':{const edited=U.editPlan.s;
    if(!p.planInfo){p.plan=edited;U.editPlan=null;touched(p,'plan');log(p,'info',`${ME()} edited QA Test Plan in ${p.name}`);save();render();toast('QA Test Plan saved as Draft.');break}
    const changes=edited.filter((sec,i)=>sec.b!==p.plan[i].b);
    (async()=>{try{let r=null;for(const sec of changes)r=await api.updatePlanSection(p.id,sec.k,sec.b);
      if(r)applyPlan(p,r);U.editPlan=null;if(r)touched(p,'plan');log(p,'info',`${ME()} edited QA Test Plan in ${p.name}`);save();render();toast(r?'QA Test Plan saved as Draft.':'No changes to save.')}
    catch(err){toast(err.message,'bad')}})();break}
  case 'editReq':U.modal={kind:'req',pid:p.id,id:x};renderModal();break;
  case 'delReq':{const id=x;closeModal();confirmBox(`Delete ${id}?`,'Linked scenarios and test cases keep their IDs but lose coverage for this requirement. Linked documents will be marked Needs Review.','Delete',async()=>{try{await api.deleteRequirement(p.id,id)}catch(err){if(err.status!==404)return toast(err.message,'bad')}p.reqs=p.reqs.filter(r=>r.id!==id);reqChanged(p,`${id} deleted`);save();render()},true);break}
  case 'editScen':U.modal={kind:'scen',pid:p.id,id:x};renderModal();break;
  case 'delScen':confirmBox(`Delete ${x}?`,`Test cases linked to ${x} stay, but will point to a missing scenario. This creates a new Draft version if the scenarios were approved.`,'Delete',async()=>{
    if(p.scenInfo){try{applyScen(p,await api.deleteScenario(p.id,x))}catch(err){if(err.status!==404)return toast(err.message,'bad')}}else p.scen=p.scen.filter(s=>s.id!==x);
    touched(p,'scen');log(p,'info',`${x} deleted in ${p.name}`);save();render();toast(`${x} deleted.`)},true);break;
  case 'reviewScen':{const go=ok=>api.reviewScenarios(p.id,ok).then(r=>{const wasApproved=st(p,'scen')==='Approved';applyScen(p,r);if(wasApproved)touched(p,'scen');log(p,'info',`${ME()} marked the scenarios as reviewed in ${p.name}`);save();render();toast('Scenarios marked as reviewed. You can approve them now.')}).catch(err=>{if(!askAccept(err,'Mark as reviewed anyway?',()=>go(true)))toast(err.message,'bad')});go(false);break}
  case 'editTc':U.modal={kind:'tc',pid:p.id,id:x};renderModal();break;
  case 'delTc':confirmBox(`Delete ${x}?`,'The RTM recalculates immediately. The ID will not be reused. This creates a new Draft version if the test cases were approved.','Delete',async()=>{
    if(p.tcInfo){try{applyTc(p,await api.deleteTestCase(p.id,x))}catch(err){if(err.status!==404)return toast(err.message,'bad')}}else{p.tc=p.tc.filter(t=>t.id!==x);p.retired=(p.retired||[]).concat(x)}
    touched(p,'tc');log(p,'warn',`${x} deleted in ${p.name}; RTM recalculated`);save();render();toast(`${x} deleted. RTM coverage is now ${coverage(p).pct}%.`)},true);break;
  case 'reviewTc':{const go=ok=>api.reviewTestCases(p.id,ok).then(r=>{const wasApproved=st(p,'tc')==='Approved';applyTc(p,r);if(wasApproved)touched(p,'tc');log(p,'info',`${ME()} marked the test cases as reviewed in ${p.name}`);save();render();toast('Test cases marked as reviewed. You can approve them now.')}).catch(err=>{if(!askAccept(err,'Mark as reviewed anyway?',()=>go(true)))toast(err.message,'bad')});go(false);break}
  case 'delProject':{closeModal();const pp=x?S.projects.find(z=>String(z.id)===String(x)):P();if(!pp)break; // from the Projects page (x) or from Project settings
    confirmBox(`Delete ${pp.name}?`,pp.tool?`This run and everything made in it are deleted. This cannot be undone.`:`${pp.name} and all its requirements, documents, versions and test cases are deleted. This cannot be undone.`,'Delete project',async()=>{
      try{await api.deleteProject(pp.id)}catch(err){if(err.status!==404){toast(err.message,'bad');return}}
      S.projects=S.projects.filter(z=>z.id!==pp.id);S.runs=S.runs.filter(z=>z.pid!==pp.id);S.activity=S.activity.filter(z=>z.pid!==pp.id);if(String(S.cur)===String(pp.id))S.cur=REAL().length?REAL()[0].id:S.projects.length?S.projects[0].id:null;S.r=pp.tool?{page:'tool',tab:pp.tool}:{page:'projects',tab:'overview'};save();render();toast(`${pp.name} deleted.`)},true);break}
  }
});
document.addEventListener('input',e=>{
  const t=e.target,d=t.dataset;
  if(d.q!==undefined&&t.tagName==='INPUT'){U.q[d.q]=t.value;render();return}
  if(t.id==='toolPaste'){U.toolPaste=t.value;return}
  if(t.id==='toolName'){U.toolName=t.value;return}
  const p=P();
  if(d.bind==='paste'){p.pasted=t.value;save()}
  if(d.bind==='anaNotes'){p.anaNotes=t.value;save()}
  if(d.bind==='planNotes'){p.planNotes=t.value;save()}
  if(d.bind==='ans'){const q=p.qs.find(z=>z.id===d.x);if(q){q.answer=t.value;save()}}
  if(d.bind==='plan'&&U.editPlan){U.editPlan.s[+d.x].b=t.value}
});
document.addEventListener('change',e=>{
  const t=e.target,d=t.dataset;
  if(d.q!==undefined&&t.tagName==='SELECT'){U.q[d.q]=t.value;render();return}
  if(d.a==='pickProj'){S.cur=t.value;save();render();return}
  if(d.bind==='anaTemplate'){const p=P();p.anaTemplate=t.value?+t.value:null;save();return}
  if(t.name==='anafeat'){const p=P();p.anaFeat=[...document.querySelectorAll('[name=anafeat]:checked')].map(c=>+c.value);save();render();return}
  if(t.name==='upfeat'){const p=P();p.upFeat=[...document.querySelectorAll('[name=upfeat]:checked')].map(c=>+c.value);save();return}
  if(t.id==='file'){addFiles(t.files);return}
  if(t.id==='toolFile'){const k=S.r.tab;U.toolFiles=U.toolFiles||{};U.toolFiles[k]=(U.toolFiles[k]||[]).concat([...t.files]).slice(0,10);t.value='';render();return}
  if(t.id==='toolFmt'){U.toolFmt=t.value?+t.value:null;return}
  if(t.id==='tcImpFile'){const f=t.files[0];t.value='';if(f)tcImpPreview(f);return}
  if(U.modal&&U.modal.kind==='tcImp'&&/^ti[sfrc]\d/.test(t.id)){tcImpRead(U.modal);renderModal();return}
  if(t.id==='fmtFile'){const f=t.files[0];t.value='';if(f)fmtPreview(f);return}
  if(t.id==='fsheet'&&U.modal&&U.modal.kind==='fmt'){fmtPreview(U.fmtFile,t.value);return}
  if(d.bind==='paste'){const p=P();if(p.pasted.trim()&&p.status==='Not Started')p.status='In Progress';save();render()}
});
document.addEventListener('dragover',e=>{const z=e.target.closest&&e.target.closest('#drop');if(z){e.preventDefault();if(!U.drag){U.drag=true;z.classList.add('on')}}});
document.addEventListener('dragleave',e=>{const z=e.target.closest&&e.target.closest('#drop');if(z&&!z.contains(e.relatedTarget)){U.drag=false;z.classList.remove('on')}});
document.addEventListener('drop',e=>{const z=e.target.closest&&e.target.closest('#drop');if(z){e.preventDefault();U.drag=false;addFiles(e.dataTransfer.files)}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&U.modal)closeModal()});
document.addEventListener('submit',async e=>{
  e.preventDefault();const f=e.target,m=U.modal,v=id=>($(id)?$(id).value:'').trim();
  if(f.id==='setForm'){if(!v('setName'))return toast('Name is required.','bad');S.settings.name=v('setName');S.settings.role=v('setRole')||'QA Engineer';S.settings.email=v('setEmail');save();render();toast('Profile saved.');return}
  if(f.id==='projForm'){
    const o={name:v('pn'),desc:v('pd'),client:v('pc'),type:$('pt').value,start:v('ps'),status:$('pst').value,mode:$('pm').value,fmt:$('pfmt')&&$('pfmt').value?+$('pfmt').value:null};
    m.draft=o; // keep what was typed if the form is redrawn with an error
    if(!o.name){m.err='Project name is required.';renderModal();return}
    if(m.saving)return;m.saving=true;
    try{
      if(m.edit){const pr=P(),was=pr.fmt;const r=await api.updateProject(pr.id,toApi(o));Object.assign(pr,fromApi(r));if(pr.fmt!==was&&pr.tcInfo)applyTc(pr,await api.getTestCases(pr.id));closeModal();save();render();toast('Project updated.');return}
      let r=await api.createProject(toApi(o));
      if(o.fmt)r=await api.updateProject(r.id,{test_case_format_id:o.fmt});
      const p=Object.assign(mkProject({}),fromApi(r));S.projects.unshift(p);S.cur=p.id;log(p,'info',`Project ${p.name} created`);closeModal();S.r={page:'ws',tab:'requirements'};save();render();toast(`${p.name} created. Upload or paste requirements to start.`);
    }catch(err){m.err=err.message;renderModal()}
    finally{m.saving=false}
    return}
  if(f.id==='featAddForm'){const pr=P(),name=v('featName');if(!name)return toast('Type a feature name first.','warn');
    try{await api.addFeature(pr.id,name);await loadFeatures(pr);save();render();toast(`${name} added.`)}catch(err){toast(err.message,'bad')}return}
  if(f.id==='toolMoveForm'){const name=v('tmn');m.draft=name;if(!name){m.err='Give the project a name.';renderModal();return}
    try{const q=P(m.pid);Object.assign(q,fromApi(await api.moveRun(q.id,name)));q.tool=null;S.cur=q.id;S.r={page:'ws',tab:'overview'};closeModal();save();render();toast(`${name} is now a project.`)}
    catch(err){m.err=err.message;renderModal()}
    return}
  if(f.id==='fmtForm'){fmtRead(m);const d=m.f;
    if(!d.name){m.err='Give the format a name.';renderModal();return}
    if(m.saving)return;m.saving=true;
    const body={name:d.name,columns:d.columns,id_prefix:d.id_prefix,id_digits:d.id_digits,numbering:d.numbering,examples:d.examples,style:d.style};
    try{const r=d.id?await api.updateFormat(d.id,body):await api.createFormat({...body,source:d.source||''});await loadFormats();
      for(const q of S.projects.filter(q=>q.fmt===r.id&&q.tcInfo))applyTc(q,await api.getTestCases(q.id));
      closeModal();save();render();toast(d.id?'Format saved.':`${r.name} saved. Pick it in a project's settings (Project settings > Test case format).`)}
    catch(err){m.err=err.message;renderModal()}finally{m.saving=false}
    return}
  if(f.id==='tplForm'){const name=v('tn'),ins=f.querySelector('#ti').value;m.draftName=name;m.draftIns=ins;if(!name){m.err='Template name is required.';renderModal();return}
    try{if(m.id)await api.updateTemplate(m.id,{name,instructions:ins});else await api.createTemplate({name,instructions:ins});await loadTemplates()}catch(err){m.err=err.message;renderModal();return}
    closeModal();save();render();toast('Template saved.');return}
  if(f.id==='featForm'){const pr=P(m.pid),name=v('fn');m.draft=name;if(!name){m.err='Feature name is required.';renderModal();return}
    try{await api.renameFeature(pr.id,m.id,name);await loadFeatures(pr)}catch(err){m.err=err.message;renderModal();return}
    closeModal();save();render();toast('Feature renamed.');return}
  if(f.id==='fileFeatForm'){const pr=P(m.pid),chosen=[...f.querySelectorAll('[name=ffeat]:checked')].map(c=>+c.value);
    if(!chosen.length){m.err='Choose at least one feature.';renderModal();return}
    try{await api.setFileFeatures(pr.id,m.id,chosen);await loadFeatures(pr)}catch(err){m.err=err.message;renderModal();return}
    closeModal();save();render();toast('Features saved.');return}
  const p=P(m&&m.pid);
  if(f.id==='reqForm'){if(!v('rt')){m.err='Title is required.';renderModal();return}
    const o={module:v('rm')||'General',title:v('rt'),desc:v('rd'),type:$('rty').value,status:$('rs').value,source:v('rsrc')||'Manual entry'};
    const body={module:o.module,title:o.title,description:o.desc,type:o.type,status:o.status,source:o.source,external_ref:v('rref')};
    const before=m.id&&p.reqs.find(z=>z.id===m.id),contentChanged=!before||['module','title','desc','type','status','source'].some(k=>o[k]!==before[k]); // the Jira key alone is not a requirement change
    let id=m.id;
    try{if(id){const r=await api.updateRequirement(p.id,id,body);Object.assign(p.reqs.find(z=>z.id===id),reqFromApi(r))}else{const r=await api.addRequirement(p.id,body);id=r.code;p.reqs.push(reqFromApi(r))}}
    catch(err){m.err=err.message;renderModal();return}
    closeModal();if(contentChanged)reqChanged(p,`${id} ${m.id?'edited':'added'}`);if(!m.id||!contentChanged||!p.reqApproved)toast(`${id} saved.`);save();render();return}
  if(f.id==='scenForm'){const rs=[...f.querySelectorAll('[name=sreq]:checked')].map(c=>c.value);
    if(!rs.length){m.err='Link the scenario to at least one REQ ID.';renderModal();return}if(!v('stl')){m.err='Title is required.';renderModal();return}
    const o={req:rs.join(', '),module:p.reqs.find(r=>r.id===rs[0]).module,title:v('stl'),desc:v('sds'),type:$('sty').value,pri:$('spr').value};
    let id=m.id;
    if(p.scenInfo){const body={requirement_codes:rs,module:o.module,title:o.title,description:o.desc,type:o.type,priority:o.pri};
      try{const r=id?await api.updateScenario(p.id,id,body):await api.addScenario(p.id,body);if(!id)id=r.scenarios[r.scenarios.length-1].code;applyScen(p,r)}
      catch(err){m.err=err.message;renderModal();return}}
    else if(id)Object.assign(p.scen.find(s=>s.id===id),o);else{id=nextId(p.scen,'TS-');p.scen.push(Object.assign({id},o))}
    closeModal();touched(p,'scen');log(p,'info',`${ME()} ${m.id?'edited':'added'} ${id} in ${p.name}`);save();render();toast(`${id} saved.`);return}
  if(f.id==='tcImpForm'){tcImpRead(m);const p=P(m.pid);
    const sheets=m.sheets.map(s=>({sheet:s.sheet,include:!!s.include,feature_id:s.fsel!=='new'?+s.fsel:null,new_feature:s.fsel==='new'?(s.new_feature||''):'',replace:!!s.replace}));
    if(!sheets.some(s=>s.include)){m.err='Tick at least one sheet to import.';renderModal();return}
    if(sheets.some(s=>s.include&&!s.feature_id&&!s.new_feature.trim())){m.err='Name the new feature for each sheet you import.';renderModal();return}
    m.busy=true;m.err='';renderModal();
    try{const r=await api.importTestCases(p.id,U.tcImpFile,{columns:Object.fromEntries(m.cols.map(c=>[c.name,c.role])),sheets}),s=r.summary;
      await loadFeatures(p);applyTc(p,r.test_cases);newVersion(p,'tc',ME());if(p.status==='Not Started')p.status='In Progress';
      log(p,'info',`${ME()} imported ${s.imported} test cases from ${m.name} into ${p.name}`);closeModal();save();render();
      toast(`${s.imported} test case${s.imported===1?'':'s'} imported as a Draft${s.skipped?` (${s.skipped} row${s.skipped===1?'':'s'} without a title skipped)`:''}${s.replaced?`, ${s.replaced} earlier replaced`:''}.${s.warnings.length?' Some values were not recognised: see the note above the table.':''}`)}
    catch(err){m.busy=false;m.err=err.message;renderModal()}
    return}
  if(f.id==='tcForm'){const rs=[...f.querySelectorAll('[name=treq]:checked')].map(c=>c.value);
    if(!p.tcInfo&&!rs.length){m.err='Select at least one REQ ID in Stories covered.';renderModal();return}const unlinked=m.id&&(p.tc.find(t=>t.id===m.id)||{}).link&&p.tc.find(t=>t.id===m.id).link.state==='none';if(!$('tts').value&&!unlinked){m.err='Select the test scenario.';renderModal();return}if(!v('ttl')){m.err='Test case title is required.';renderModal();return}
    if(p.tcInfo&&(!$('tsp').value.trim()||!v('tex'))){m.err='Test steps and the expected result are required.';renderModal();return}
    const F=ownFmt(p),ex=extraValues(F),old0=m.id&&p.tc.find(t=>t.id===m.id),was=(old0&&old0.fields)||{};
    const same=(vals)=>Object.keys(vals).every(k=>(vals[k]||'')===(was[k]||''));
    const o={req:rs.join(', '),ts:$('tts').value,title:v('ttl'),pre:$('tpre').value.trim(),data:$('tdat').value.trim(),steps:$('tsp').value.trim(),exp:v('tex'),act:v('tac'),st:$('tstt').value,bug:v('tbg'),auto:$('tau').value,com:v('tcm')};
    let id=m.id,designChanged=true;
    if(p.tcInfo){const old=id&&p.tc.find(t=>t.id===id);
      designChanged=!old||!['ok','none'].includes(old.link.state)||['ts','title','pre','data','steps','exp','auto'].some(k=>o[k]!==old[k])||!same(ex.ai); // saving a changed link refreshes it: that is how it is reviewed
      const resultChanged=old?['act','st','bug','com'].some(k=>o[k]!==old[k])||!same(ex.tester):o.st!=='Not tested'||!!(o.act||o.bug||o.com)||Object.values(ex.tester).some(Boolean);
      try{let r;
        if(designChanged){const body={...(o.ts?{scenario_code:o.ts}:{}),title:o.title,preconditions:o.pre,test_data:o.data,steps:o.steps,expected_result:o.exp,automation:o.auto,fields:ex.ai};
          r=id?await api.updateTestCase(p.id,id,body):await api.addTestCase(p.id,body);if(!id)id=r.test_cases[r.test_cases.length-1].code}
        if(resultChanged)r=await api.recordResult(p.id,id,{status:o.st,actual_result:o.act,bug_ticket:o.bug,comment:o.com,fields:ex.tester}); // never a new version
        if(r)applyTc(p,r)}
      catch(err){m.err=err.message;renderModal();return}}
    else if(id)Object.assign(p.tc.find(t=>t.id===id),o);else{id=nextId(p.tc.concat((p.retired||[]).map(r=>({id:r}))),'TC-');p.tc.push(Object.assign({id},o))}
    closeModal();if(designChanged)touched(p,'tc');log(p,'info',`${ME()} ${m.id?'edited':'added'} ${id} in ${p.name}`);save();render();toast(`${id} saved. RTM coverage ${coverage(p).pct}%.`);return}
});

/* A deleted template is forgotten in every project, so a project never sends an id its dropdown no longer shows */
async function loadTemplates(){try{U.tpls=await api.listTemplates();S.projects.forEach(p=>{if(p.anaTemplate!=null&&U.tpls.every(t=>t.id!==p.anaTemplate))p.anaTemplate=null})}catch(e){U.tpls=U.tpls||[]}}
async function loadFormats(){try{U.fmts=await api.listFormats()}catch(e){U.fmts=U.fmts||[]}}
async function loadProjects(){
  U.loading=true;U.err=null;render();
  try{
    await loadTemplates();await loadFormats();
    const rows=await api.listProjects();
    const old=new Map(S.projects.map(p=>[String(p.id),p]));
    // Reuse browser-side workspace data only if it belongs to this exact server project.
    // SQLite can reuse an id after a delete, so the creation time must match too.
    const mine=(o,r)=>o&&(!o.created||o.created===r.created_at)?o:{};
    S.projects=rows.map(r=>Object.assign(mkProject({}),mine(old.get(String(r.id)),r),fromApi(r)));
    const ids=new Set(S.projects.map(p=>String(p.id)));
    S.runs=S.runs.filter(r=>ids.has(String(r.pid)));
    S.activity=S.activity.filter(a=>a.pid==null||ids.has(String(a.pid)));
    await Promise.all(S.projects.map(async p=>{p.files=(await api.listFiles(p.id)).map(fileFromApi);await loadFeatures(p);await loadWorkspace(p);await loadPlan(p);await loadScen(p);await loadTc(p)}));
    if(!S.projects.some(p=>String(p.id)===String(S.cur)))S.cur=S.projects.length?S.projects[0].id:null;
  }catch(e){U.err=e.message}
  U.loading=false;save();render();
}

load();loadProjects();
}
