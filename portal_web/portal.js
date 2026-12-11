'use strict';
let me=null, current=null, statuses={}, stream=null, portraitBlob=null, navigationId=0, createPending=false;
let questionnaire=null;
let selectingProfiles=false, profileRows=[], selectedProfiles=new Map(), deletingProfiles=false, refreshSequence=0;
let leavePromise=null, confirmPromise=null, writesPending=0, capturePending=false, paymentWatch=null, paymentPopup=null, demoPaymentBusy=false;
const REMEMBER_USER_KEY='chuvi_remember_username';
const EYE_OPEN_SVG='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z"/><circle cx="12" cy="12" r="3"/></svg>';
const EYE_CLOSED_SVG='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3l18 18M10.6 10.6a3 3 0 0 0 4.2 4.2M9.9 5.1A10.9 10.9 0 0 1 12 5c6.5 0 10 7 10 7a18.2 18.2 0 0 1-3.2 4.2M6.6 6.6A17.7 17.7 0 0 0 2 12s3.5 7 10 7a10.4 10.4 0 0 0 4.4-.9"/></svg>';
function openConfirmDialog({badge='XÁC NHẬN',title='',description='',details=[],confirmLabel='Xác nhận',cancelLabel='Hủy',tone='primary'}){
 if(confirmPromise)return confirmPromise;
 const dialog=$('confirm-dialog');
 confirmPromise=new Promise(resolve=>{
  const badgeEl=$('confirm-badge'),detailsEl=$('confirm-details'),okBtn=$('confirm-ok'),cancelBtn=$('confirm-cancel');
  badgeEl.textContent=badge;
  badgeEl.className='confirm-badge is-'+(tone==='danger'?'danger':tone==='warning'?'warning':'primary');
  $('confirm-title').textContent=title;
  $('confirm-description').textContent=description;
  detailsEl.replaceChildren();
  const rows=(details||[]).filter(([,v])=>v!=null&&String(v).trim()!=='');
  detailsEl.hidden=rows.length===0;
  for(const [k,v] of rows){
   const dt=document.createElement('dt');dt.textContent=k;
   const dd=document.createElement('dd');dd.textContent=String(v);
   detailsEl.append(dt,dd);
  }
  cancelBtn.textContent=cancelLabel;
  okBtn.textContent=confirmLabel;
  okBtn.className=tone==='danger'?'danger-solid':'primary';
  const finish=result=>{dialog.close();confirmPromise=null;resolve(result);};
  cancelBtn.onclick=()=>finish(false);
  okBtn.onclick=()=>finish(true);
  dialog.onclick=e=>{if(e.target===dialog)finish(false);};
  dialog.oncancel=e=>{e.preventDefault();finish(false);};
  dialog.showModal();
 });
 return confirmPromise;
}
let messageTimer=null,messageSequence=0;
const previewURLs=new Map();let validationSequence=0;
function releasePreviews(){for(const url of previewURLs.values())URL.revokeObjectURL(url);previewURLs.clear();}
const isDraft=()=>me?.role==='customer'&&current?.status==='draft'&&current.version===0;
function identityLabel(user){const role=user.role==='staff'?'Nhân viên':'Khách hàng';const name=(user.display_name||'').trim();const generic=!name||[role.toLocaleLowerCase('vi'),'nhân viên ngân hàng'].includes(name.toLocaleLowerCase('vi'));return (generic?user.username:name)+' · '+role;}
function draftAnswers(){if(!$('risk'))return {};const fd=new FormData($('risk'));return {answers:questionnaire.questions.map(q=>fd.get(q.id)||''),essays:Object.fromEntries(questionnaire.essays.filter(q=>fd.has(q.id)).map(q=>[q.id,fd.get(q.id)]))};}
async function confirmLeaveDraft(){
 if(!isDraft())return true;
 if(writesPending){say('Đang xử lý hồ sơ. Vui lòng đợi hoàn tất rồi quay lại.');return false;}
 if(leavePromise)return leavePromise;
 const dialog=$('leave-draft'),profile=current;
 leavePromise=new Promise(resolve=>{
  let busy=false;
  const buttons=Array.from(dialog.querySelectorAll('button'));
  const finish=result=>{dialog.close();leavePromise=null;resolve(result);};
  $('leave-error').textContent='';
  $('leave-stay').onclick=()=>finish(false);
  dialog.oncancel=e=>{e.preventDefault();if(!busy)finish(false);};
  for(const [id,action] of [['leave-save','save_draft'],['leave-discard','discard_draft']])$(id).onclick=async()=>{
   if(busy)return;busy=true;buttons.forEach(b=>b.disabled=true);
   try{await api(`/api/profiles/${profile.id}/action`,{action,revision:profile.revision,...(action==='save_draft'?draftAnswers():{})});if(action==='discard_draft'&&chatSession?.pid===profile.id)closeChat();current=null;finish(true);}
   catch(e){$('leave-error').textContent=e.message;}
   finally{busy=false;buttons.forEach(b=>b.disabled=false);}
  };
  dialog.showModal();
 });
 return leavePromise;
}
const $=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const when=t=>new Date(t*1000).toLocaleString('vi-VN');
function say(text,kind='warning',duration=0){
 const message=$('message'),sequence=++messageSequence;
 if(messageTimer)clearTimeout(messageTimer);
 message.textContent=text;message.dataset.kind=text?kind:'';
 if(text&&duration)messageTimer=setTimeout(()=>{if(sequence===messageSequence){message.textContent='';message.dataset.kind='';}},duration);
}
function paymentReceipt(payment,profile){
 if(!payment)return {text:'Chưa có giao dịch thanh toán. Hãy thử lại.',kind:'warning'};
 const amount=new Intl.NumberFormat('vi-VN').format(payment.amount)+' VNĐ';
 if(payment.status==='success'){
  const raw=payment.pay_date||'',parts=/^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})$/.exec(raw);
  const paidAt=parts?new Date(+parts[1],+parts[2]-1,+parts[3],+parts[4],+parts[5],+parts[6]).toLocaleString('vi-VN'):'';
  const next=profile?.status==='completed'?'Hồ sơ đã hoàn tất.':'Hãy kiểm tra lại trạng thái hồ sơ.';
  return {text:`Thanh toán thành công: ${amount}${paidAt?' · '+paidAt:''}. ${next}`,kind:'success'};
 }
 if(payment.status==='failed')return {text:'Thanh toán chưa thành công. Hồ sơ vẫn chờ thanh toán; bạn có thể thử lại.',kind:'error'};
 if(payment.status==='expired')return {text:'Hết thời hạn thanh toán. Hồ sơ vẫn chờ thanh toán; bạn có thể thử lại.',kind:'warning'};
 return {text:'Giao dịch đang chờ thanh toán.',kind:'warning'};
}
function stopPaymentWatch(){
 if(paymentWatch?.timer)clearTimeout(paymentWatch.timer);
 paymentWatch=null;
}
function watchPayment(pid,txnRef,expiresAt,popup){
 stopPaymentWatch();
 const watch={pid,txnRef,expiresAt,timer:null};
 paymentWatch=watch;
 const poll=async()=>{
  if(paymentWatch!==watch||!me)return;
  try{
   const profile=await api(`/api/profiles/${pid}`);
   if(paymentWatch!==watch)return;
   const payment=profile.payment;
   if(payment?.txn_ref===txnRef&&['success','failed','expired'].includes(payment.status)){
    if(current?.id===pid){current=profile;render();}
    if(popup&&!popup.closed)popup.close();
    paymentPopup=null;stopPaymentWatch();await refresh();
    const notice=paymentReceipt(payment,profile);say(notice.text,notice.kind,10000);return;
   }
  }catch(e){say(e.message);}
  if(Date.now()>=expiresAt*1000+10000){
   if(popup&&!popup.closed)popup.close();
   paymentPopup=null;stopPaymentWatch();
   say('Chưa nhận được kết quả thanh toán. Hồ sơ vẫn chờ thanh toán; hãy tải lại trang để kiểm tra.');
   return;
  }
  watch.timer=setTimeout(poll,2000);
 };
 poll();
}
function clearFieldError(field){
 if(field.type==='radio'){const group=field.closest('.risk-question');if(group){group.classList.remove('field-invalid');group.querySelector('.field-error')?.remove();group.querySelectorAll('input').forEach(f=>{f.removeAttribute('aria-invalid');f.setAttribute('aria-describedby',group.dataset.hint);});return;}}
 const id=field.dataset.errorId;if(id){$(id)?.remove();field.setAttribute('aria-describedby',(field.getAttribute('aria-describedby')||'').split(' ').filter(x=>x!==id).join(' '));delete field.dataset.errorId;}
 field.removeAttribute('aria-invalid');field.closest('label')?.classList.remove('field-invalid');
}
function fieldError(field,message){
 if(field.type==='radio'){const group=field.closest('.risk-question');if(group){clearFieldError(field);group.classList.add('field-invalid');const note=document.createElement('small');note.id='field-error-'+(++validationSequence);note.className='field-error';note.textContent=message;group.append(note);group.querySelectorAll('input').forEach(f=>{f.setAttribute('aria-invalid','true');f.setAttribute('aria-describedby',group.dataset.hint+' '+note.id);});return;}}
 clearFieldError(field);field.setAttribute('aria-invalid','true');field.closest('label')?.classList.add('field-invalid');
 const note=document.createElement('small');note.id='field-error-'+(++validationSequence);note.className='field-error';note.textContent=message;
 (field.closest('label')||field).insertAdjacentElement('afterend',note);field.dataset.errorId=note.id;
 field.setAttribute('aria-describedby',((field.getAttribute('aria-describedby')||'')+' '+note.id).trim());
}
function focusField(field){field.style.scrollMarginTop=($('message').getBoundingClientRect().height+24)+'px';field.focus({preventScroll:true});field.scrollIntoView({behavior:'smooth',block:'center'});}
function validateForm(form){
 const names=new Set();const invalid=Array.from(form.elements).filter(f=>{if(!f.willValidate||f.validity.valid)return false;if(f.type==='radio'){if(names.has(f.name))return false;names.add(f.name);}return true;});
 invalid.forEach(f=>fieldError(f,f.validity.valueMissing?(f.type==='file'?'Vui lòng chọn ảnh.':f.tagName==='SELECT'||f.type==='radio'?'Vui lòng chọn câu trả lời.':'Vui lòng nhập thông tin này.'):f.validationMessage));
 if(invalid.length){say('Vui lòng bổ sung các thông tin được đánh dấu.');focusField(invalid[0]);return false;}return true;
}
function requireAgreement(field,message){if(field.checked)return true;fieldError(field,message);say(message);focusField(field);return false;}
function timeoutSignal(ms){
 if(typeof AbortSignal.timeout==='function')return AbortSignal.timeout(ms);
 const controller=new AbortController();setTimeout(()=>controller.abort(),ms);return controller.signal;
}
function randomUUID(){
 if(typeof crypto.randomUUID==='function')return crypto.randomUUID();
 const bytes=crypto.getRandomValues(new Uint8Array(16));
 bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;
 const hex=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
 return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
async function api(path,body,method){
 const options={method:method||(body?'POST':'GET'),credentials:'same-origin',headers:{}};
 if(path.includes('/chat')||path.includes('/calls'))options.signal=timeoutSignal(15000);
 if(options.method!=='GET')options.headers['X-CSRF-Token']=me?.csrf||'';
 if(body instanceof FormData)options.body=body;
 else if(body){options.headers['Content-Type']='application/json';options.body=JSON.stringify(body);}
 const res=await fetch(path,options);const data=await res.json();
 if(!res.ok){if(res.status===401&&me){me=null;showAuth();}const error=Error(data.error||(res.status===422?'Thông tin nhập chưa hợp lệ.':'Không thực hiện được yêu cầu.'));error.status=res.status;throw error;}
 return data;
}
function stopCamera(){if(stream)stream.getTracks().forEach(t=>t.stop());stream=null;portraitBlob=null;}
function showAuth(){resetStaffWorkspace();resetCalls();resetChats();releasePreviews();stopPaymentWatch();if(paymentPopup&&!paymentPopup.closed)paymentPopup.close();paymentPopup=null;profileRows=[];resetSelection();navigationId++;stopCamera();$('auth').hidden=false;$('workspace').hidden=true;$('logout').hidden=true;$('identity').textContent='Hỗ trợ đăng ký và xem xét hồ sơ';current=null;$('detail').hidden=true;$('detail').replaceChildren();$('profiles').replaceChildren();$('notifications').replaceChildren();document.title='ChủVí · Hồ sơ của bạn';}
async function boot(forceList=false){
 try{me=await api('/api/me');}catch(e){showAuth();return;}
 $('auth').hidden=true;$('workspace').hidden=false;$('logout').hidden=false;$('identity').textContent=identityLabel(me);$('role-label').textContent=me.role==='staff'?'PHÂN HỆ NGÂN HÀNG':'PHÂN HỆ KHÁCH HÀNG';$('page-title').textContent=me.role==='staff'?'Tiếp nhận và xử lý':'Hồ sơ của tôi';$('list-title').textContent=me.role==='staff'?'Hàng đợi và hồ sơ được giao':'Danh sách hồ sơ';$('new-profile').hidden=me.role!=='customer';$('back-to-list').textContent=me.role==='staff'?'← Danh sách hồ sơ':'← Hồ sơ của tôi';
 initStaffWorkspace();
 if(forceList||!location.hash)history.replaceState(null,'','#/ho-so');
 await safe(async()=>{questionnaire=await api('/api/questionnaire');await refresh();await loadRoute();});
}
function resetSelection(){selectingProfiles=false;selectedProfiles.clear();updateSelectionControls();}
function updateSelectionControls(){
 const customer=me?.role==='customer';
 $('select-profiles').hidden=!customer||profileRows.length===0;
 $('select-profiles').textContent=selectingProfiles?'Bỏ chọn':'Chọn';
 $('select-profiles').setAttribute('aria-pressed',String(selectingProfiles));
 $('selected-count').hidden=!selectingProfiles;
 $('selected-count').textContent='Đã chọn '+selectedProfiles.size;
 $('delete-selected').hidden=!customer||!selectingProfiles||selectedProfiles.size===0;
 $('delete-selected').textContent='Xóa ('+selectedProfiles.size+')';
}
function renderProfileRows(){
 if(!profileRows.length){selectingProfiles=false;selectedProfiles.clear();}
 updateSelectionControls();
 const visibleRows=staffVisibleRows();updateStaffFilters(visibleRows);
 $('profiles').innerHTML=me.role==='staff'?staffProfileList(visibleRows):visibleRows.length?visibleRows.map(p=>`<div class="row ${selectedProfiles.has(p.id)?'is-selected':''}">${selectingProfiles?`<label class="profile-choice"><input type="checkbox" data-select="${p.id}" aria-label="Chọn hồ sơ CV-${esc(p.id.slice(0,8).toUpperCase())}" ${selectedProfiles.has(p.id)?'checked':''}></label>`:''}<div><strong>CV-${esc(p.id.slice(0,8).toUpperCase())}</strong><p class="muted">${when(p.updated)} · Phiên bản ${p.version}</p><span class="badge">${esc(statuses[p.status])}</span> ${p.risk_level?'<span class="badge">Cảnh báo '+esc(p.risk_level)+'</span>':''}</div><button data-open="${p.id}">${me.role==='staff'&&!p.assigned_id?'Nhận xử lý':me.role==='customer'&&['draft','needs_info'].includes(p.status)?'Tiếp tục hồ sơ':'Xem hồ sơ'}</button></div>`).join(''):me.role==='staff'&&profileRows.length?staffEmptyFilter():me.role==='customer'?'<div class="empty-state"><div class="empty-icon" aria-hidden="true">＋</div><h3>Hiện tại bạn chưa có hồ sơ nào</h3><p>Chọn “Tạo hồ sơ” để bắt đầu.</p><button id="empty-create" class="primary">＋ Tạo hồ sơ</button></div>':'<p class="muted">Chưa có hồ sơ cần xử lý. Hồ sơ được gửi đến sẽ xuất hiện tại đây.</p>';
 if($('empty-create')){$('empty-create').disabled=createPending;$('empty-create').onclick=()=>safe(createProfile);}
 $('profiles').querySelectorAll('[data-select]').forEach(input=>input.onchange=()=>{
  const p=profileRows.find(p=>p.id===input.dataset.select);
  if(input.checked){
   if(selectedProfiles.size>=100){input.checked=false;say('Mỗi lần chọn tối đa 100 hồ sơ.');return;}
   selectedProfiles.set(p.id,{id:p.id,revision:p.revision,status:p.status});
  }else selectedProfiles.delete(p.id);
  input.closest('.row').classList.toggle('is-selected',input.checked);
  updateSelectionControls();
 });
 $('profiles').querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>safe(async()=>{
  const p=profileRows.find(x=>x.id===b.dataset.open);
  if(me.role==='staff'&&!p.assigned_id)await api(`/api/profiles/${p.id}/action`,{action:'receive',revision:p.revision});
  await openProfile(p.id);
 }));
}
async function refresh(){
 if(!me||deletingProfiles||$('delete-profiles-dialog').open)return;
 const actor=me.id,sequence=++refreshSequence,data=await api('/api/profiles');
 if(me?.id!==actor||sequence!==refreshSequence||$('delete-profiles-dialog').open)return;
 const rowsChanged=JSON.stringify(profileRows)!==JSON.stringify(data.profiles);statuses=data.statuses;profileRows=data.profiles;
 let changed=false;
 for(const [id,selected] of selectedProfiles){
  const p=profileRows.find(p=>p.id===id);
  if(!p||p.revision!==selected.revision){selectedProfiles.delete(id);changed=true;}
 }
 if(changed)say('Một số hồ sơ đã thay đổi hoặc bị xóa nên được bỏ chọn. Hãy kiểm tra lại danh sách.');
 if(rowsChanged||changed||!$('profiles').childElementCount)renderProfileRows();
 if(me.role==='customer'&&current&&!writesPending&&!isDraft()&&current.status!=='needs_info'){
  const id=current.id,row=profileRows.find(p=>p.id===id),visit=navigationId;
  if(row&&(row.revision!==current.revision||(current.status==='approved'&&current.payment?.status==='pending'&&Date.now()>=current.payment.expires_at*1000))){
   const result=await api('/api/profiles/'+id);
   if(me?.id===actor&&visit===navigationId&&current?.id===id){current=result;render();}
  }
 }
 await Promise.all([refreshNotices(),refreshChats(),refreshStaffStats()]);
}
function openDeleteProfiles(){
 if(me?.role!=='customer'||!selectedProfiles.size)return;
 const selection=Array.from(selectedProfiles.values()),actor=me.id,dialog=$('delete-profiles-dialog');
 $('delete-profiles-description').textContent='Bạn muốn xóa '+selection.length+' hồ sơ đã chọn?';
 $('delete-profiles-list').innerHTML=selection.map(p=>`<li><strong>CV-${esc(p.id.slice(0,8).toUpperCase())}</strong> · ${esc(statuses[p.status])}</li>`).join('');
 $('delete-profiles-confirm').textContent='Xóa '+selection.length+' hồ sơ';
 $('delete-profiles-error').textContent='';
 const cancel=()=>{if(!deletingProfiles){dialog.close();safe(refresh);}};
 $('delete-profiles-cancel').onclick=cancel;
 dialog.oncancel=e=>{e.preventDefault();cancel();};
 $('delete-profiles-confirm').onclick=async()=>{
  if(deletingProfiles)return;
  deletingProfiles=true;refreshSequence++;
  const buttons=Array.from(dialog.querySelectorAll('button'));buttons.forEach(b=>b.disabled=true);
  try{
   const result=await api('/api/profiles/delete',{profiles:selection.map(p=>({id:p.id,revision:p.revision}))});
   if(me?.id!==actor){dialog.close();return;}
   const deleted=new Set(result.deleted);
   if(chatSession&&deleted.has(chatSession.pid))closeChat();
   profileRows=profileRows.filter(p=>!deleted.has(p.id));
   resetSelection();renderProfileRows();dialog.close();
   deletingProfiles=false;await refresh();say('Đã xóa '+result.deleted.length+' hồ sơ.');
  }catch(e){$('delete-profiles-error').textContent=e.message;}
  finally{deletingProfiles=false;buttons.forEach(b=>b.disabled=false);}
 };
 dialog.showModal();
}
function notificationText(text){const repeated=Object.values(statuses).find(s=>text===s+': '+s);return repeated||text;}
async function refreshNotices(){
 if(!me)return;
 const actor=me.id,notices=await api('/api/notifications');
 if(me?.id!==actor)return;
 $('notifications').innerHTML=notices.length?notices.map(n=>`<li class="notification"><p>${esc(notificationText(n.text))}</p><time datetime="${new Date(n.created*1000).toISOString()}">${when(n.created)}</time></li>`).join(''):'<li class="muted">Chưa có thông báo.</li>';
}
function showList(){releasePreviews();current=null;$('detail').hidden=true;$('detail').replaceChildren();$('profile-view').hidden=true;$('list-view').hidden=false;document.title=$('page-title').textContent+' · ChủVí';$('page-title').focus({preventScroll:true});window.scrollTo(0,0);}
async function loadRoute(){
 if(!me)return;
 const visit=++navigationId,match=/^#\/ho-so\/([a-f0-9]{32})$/.exec(location.hash);stopCamera();say('');
 $('chat-menu').hidden=true;if(match&&chatSession&&chatSession.pid!==match[1])closeChat();updateChatLauncher();
 if(!match){if(location.hash!=='#/ho-so')history.replaceState(null,'','#/ho-so');showList();return;}
 resetSelection();current=null;$('list-view').hidden=true;$('profile-view').hidden=false;$('detail').hidden=true;$('detail').replaceChildren();$('profile-loading').hidden=false;$('profile-title').textContent='Hồ sơ';window.scrollTo(0,0);
 try{const profile=await api('/api/profiles/'+match[1]);if(visit!==navigationId||!me)return;current=profile;render();$('profile-title').focus({preventScroll:true});}
 catch(e){if(visit!==navigationId||!me)return;history.replaceState(null,'','#/ho-so');showList();say(e.message);}
 finally{if(visit===navigationId)$('profile-loading').hidden=true;}
}
async function navigate(hash){if(location.hash!==hash&&!await confirmLeaveDraft())return;if(location.hash!==hash)history.pushState(null,'',hash);await loadRoute();}
async function openProfile(id){await navigate('#/ho-so/'+id);}
async function createProfile(){
 if(createPending||me?.role!=='customer')return;
 const actor=me.id;createPending=true;$('new-profile').disabled=true;if($('empty-create'))$('empty-create').disabled=true;
 try{const profile=await api('/api/profiles',{});if(me?.id!==actor)return;await refresh();if(me?.id===actor)await openProfile(profile.id);}
 finally{createPending=false;$('new-profile').disabled=false;if($('empty-create'))$('empty-create').disabled=false;}
}
async function safe(fn){say('');try{await fn();}catch(e){say(e.message);}}
async function act(action,extra={}){writesPending++;try{const visit=navigationId,pid=current.id,actor=me.id;const result=await api(`/api/profiles/${pid}/action`,{action,revision:current.revision,...extra});if(me?.id!==actor)return;if(visit===navigationId&&current?.id===pid){current=result;stopCamera();render();}}finally{writesPending--;}await refresh();}
// Presentation copy for this released questionnaire; scoring and stored wording stay versioned.
const riskCopy={
 'H1.1':['Bạn được yêu cầu mở tài khoản để làm nhiệm vụ nhận hoa hồng qua tin tuyển dụng trực tuyến?','Ví dụ: tin trên mạng xã hội, Telegram hoặc Zalo.','Mở tài khoản để làm nhiệm vụ nhận hoa hồng.'],
 'H1.2':['Bên tuyển dụng yêu cầu mở tài khoản mới để nhận lương thử việc, xác minh hồ sơ hoặc nhận rồi chuyển tiền?','Bao gồm yêu cầu từ người giới thiệu; nhận tiền ứng trước rồi chuyển cho đơn vị khác.','Mở tài khoản theo điều kiện của bên tuyển dụng.'],
 'H2.1':['Bạn được hứa trả tiền hoặc lợi ích vật chất chỉ để mở tài khoản này?','Bao gồm tiền công, thù lao hoặc quà tặng.','Được hứa trả lợi ích để mở tài khoản.'],
 'H2.2':['Bạn mở tài khoản để cho người khác sử dụng hộ?','Kể cả người quen nhờ nhận tiền, bị khóa tài khoản hoặc không đủ điều kiện mở.','Mở tài khoản để người khác sử dụng hộ.'],
 'H3.1':['Có ai đề nghị bạn bàn giao thẻ, thông tin tài khoản hoặc quyền sử dụng sau khi mở?','Áp dụng cả khi chỉ bàn giao một trong các nội dung trên.','Được đề nghị bàn giao thẻ hoặc quyền sử dụng tài khoản.'],
 'H3.2':['Có ai yêu cầu bạn cung cấp tên đăng nhập, mật khẩu, mã OTP hoặc SIM đăng ký?','Chọn Có nếu được yêu cầu cung cấp bất kỳ thông tin hoặc thiết bị nào nêu trên.','Được yêu cầu cung cấp thông tin bảo mật hoặc SIM.'],
 'H3.3':['Có ai đang hướng dẫn hoặc giám sát trực tiếp từng thao tác đăng ký của bạn?','Ví dụ: ngồi cạnh, gọi video hoặc chia sẻ màn hình.','Đang được hướng dẫn hoặc giám sát từng thao tác.']
};
const riskGroupTitles={H1:'Tuyển dụng và việc làm',H2:'Mở hộ và nhận thù lao',H3:'Quyền kiểm soát tài khoản'};
const essayCopy={T1:['Mục đích mở tài khoản','Ví dụ: nhận lương, chi tiêu cá nhân, thanh toán học phí.'],T2:['Thông tin tuyển dụng','Vị trí hoặc đơn vị tuyển dụng, kênh tiếp cận và lý do được yêu cầu mở tài khoản.'],T3:['Thỏa thuận mở tài khoản','Mối quan hệ với người đề nghị, lợi ích được hứa và người giữ thẻ hoặc sử dụng tài khoản.'],T4:['Người hướng dẫn và yêu cầu','Ai đang hướng dẫn hoặc yêu cầu bạn cung cấp thông tin, thiết bị nào?']};
function safetyNotice(d){
 const notice=questionnaire?.safety_notice;if(!notice)return '<p>Chưa tải được nội dung lưu ý. Vui lòng tải lại trang.</p>';
 const content=`<div class="safety-intro"><span class="safety-icon" aria-hidden="true">!</span><div><h3>${esc(notice.title)}</h3><p>Dành ít phút đọc các lưu ý để bảo vệ tài khoản và thông tin của bạn.</p></div></div><ol class="safety-list">${notice.items.map(item=>`<li><h4>${esc(item.title)}</h4><p>${esc(item.text)}</p></li>`).join('')}</ol>`;
 if(d.safety_notice_read)return `<details class="safety-reviewed"><summary>Đã xác nhận lưu ý an toàn · Xem lại</summary>${content}</details>`;
 return `<section class="safety-notice">${content}<label class="confirmation"><input type="checkbox" id="safety-agree">${esc(notice.acknowledgement)}</label><button id="read-safety-notice" class="primary awaiting-consent">Tiếp tục</button></section>`;
}
function riskForm(d){
 if(!questionnaire)return '<p>Chưa tải được bộ câu hỏi. Hãy bấm Làm mới hồ sơ.</p>';
 const candidate=d.pending_assessment||d.assessment;const saved=candidate?.version===questionnaire.version?candidate:{answers:[],essays:{}};
 const modern=questionnaire.version==='ChuVi-context-1.0';
 return `<div class="risk-heading"><div><h3>Bảo vệ quyền chủ động của bạn</h3><p>Trả lời 7 câu hỏi để nhận diện nguy cơ khi mở tài khoản.</p></div><span id="risk-progress" role="status" aria-live="polite"></span></div><form id="risk">${questionnaire.groups.map((g,gi)=>`<section class="risk-group" aria-labelledby="group-${g.id}"><h4 id="group-${g.id}"><span aria-hidden="true">${String(gi+1).padStart(2,'0')}</span>${esc(modern?riskGroupTitles[g.id]||g.title:g.title)}</h4>${questionnaire.questions.filter(q=>q.group===g.id).map(q=>{const i=questionnaire.questions.indexOf(q),copy=modern?riskCopy[q.id]:null;return `<fieldset class="risk-question" data-hint="hint-${q.id}"><legend>${esc(q.text)}</legend><p id="hint-${q.id}" class="question-hint">${esc(copy?.[1]||'Chọn một câu trả lời.')}</p><div class="risk-choices">${['Không','Có'].map((a,ai)=>`<label><input type="radio" name="${q.id}" value="${a}" required aria-describedby="hint-${q.id}" ${saved.answers[i]===a?'checked':''}><span>${a}</span></label>`).join('')}</div></fieldset>`;}).join('')}</section>`).join('')}<section id="essay-fields" class="risk-context"><h4>Thông tin bổ sung <span>Không bắt buộc</span></h4><p class="context-privacy">Không nhập mật khẩu, mã OTP, số căn cước hoặc thông tin tài khoản ngân hàng.</p>${questionnaire.essays.map(e=>{const copy=modern?essayCopy[e.id]:null;return `<label id="essay-${e.id}" hidden>${esc(e.text)}<small id="privacy-${e.id}" class="muted">${esc(copy?.[1]||'')} Tối đa 500 ký tự. ${esc(questionnaire.privacy_notice)}</small><textarea name="${e.id}" maxlength="500" rows="3" aria-describedby="privacy-${e.id}" disabled>${esc(saved.essays?.[e.id]||'')}</textarea></label>`;}).join('')}</section><button class="primary">Tiếp tục</button></form>`;
}
function updateEssays(){
 const form=$('risk'), answers=questionnaire.questions.map(q=>form.elements.namedItem(q.id).value);
 const selected=new Set(questionnaire.questions.filter((q,i)=>answers[i]==='Có').map(q=>q.id));
 const count=answers.filter(a=>a==='Có'||a==='Không').length;$('risk-progress').textContent=`Đã trả lời ${count}/${answers.length}`;$('risk-progress').classList.toggle('complete',count===answers.length);
 for(const e of questionnaire.essays){const active=e.id==='T1'?answers.every(a=>a==='Không'):e.triggers.some(id=>selected.has(id));const field=form.elements.namedItem(e.id);$('essay-'+e.id).hidden=!active;field.disabled=!active;if(!active)field.value='';}
 $('essay-fields').hidden=!questionnaire.essays.some(e=>!form.elements.namedItem(e.id).disabled);
}
function essayBox(a){if(!a||me?.role==='customer')return '';return '<h3>Thông tin hoàn cảnh đã khai báo</h3>'+facts(a.essays);}
function acknowledgementBox(a){return a?`<div class="notice"><strong>Đã xác nhận đã đọc · ${when(a.at)}</strong><p>${esc(a.text)}</p><small>Mức ${esc(a.level)} · ${esc(a.rules_version)} · ${a.action==='withdraw'?'Hủy yêu cầu':'Nộp hồ sơ'}</small></div>`:'';}
function facts(fields){return '<dl>'+Object.entries(fields||{}).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v||'Chưa có')}</dd>`).join('')+'</dl>';}
function riskBox(r){
 if(!r)return '';
 const high=r.level==='Cao',medium=r.level==='Trung bình',modern=r.rules_version==='ChuVi-context-1.0';
 const title=high?'Cần tạm dừng và kiểm tra':medium?'Cần kiểm tra thêm':'Chưa ghi nhận dấu hiệu rủi ro';
 const reasons=modern&&r.details?r.details.filter(q=>q.answer==='Có').map(q=>riskCopy[q.id]?.[2]||q.text):(r.reasons||[]);
 return `<section class="risk-result ${high?'risk-high':medium?'warning':'risk-low'}" aria-label="Kết quả cảnh báo"><div class="risk-result-heading"><span class="risk-symbol" aria-hidden="true">${high||medium?'!':'✓'}</span><div><p class="risk-level">Mức cảnh báo: ${esc(r.level)}</p><h3>${title}</h3></div><span class="risk-score">${esc(r.score)}/${esc(r.max_score)} điểm</span></div>${reasons.length?`<div class="risk-reasons"><h4>Dấu hiệu từ câu trả lời</h4><ul>${reasons.map(x=>'<li>'+esc(x)+'</li>').join('')}</ul></div>`:''}<div class="risk-guidance"><h4>Khuyến nghị dành cho bạn</h4><p>${esc(r.guidance)}</p></div>${r.details?`<details><summary>Xem chi tiết đánh giá</summary>${(r.explanations||[]).map(g=>`<h4>${esc(g.title)}</h4><p>${esc(g.explanation)}</p>`).join('')}${facts(Object.fromEntries(r.details.map(q=>[q.id+'. '+q.text,q.answer+' · '+q.points+' điểm'])))}</details>`:''}</section>`;
}
function analysisBox(a){if(!a)return '';const c=a.checks;return `<section class="notice"><h3>Kết quả đối chiếu</h3>${facts({'Thông tin giấy tờ':c.ocr_complete?'Đầy đủ':'Chưa đầy đủ','Xác nhận thông tin':c.information_reviewed?'Đã xác nhận':'Chưa xác nhận','Đối chiếu khuôn mặt':c.face_matched===true?'Đạt điều kiện':'Chưa đạt điều kiện','Điểm tương đồng':c.display_similarity_percent==null?'Chưa có kết quả':c.display_similarity_percent+'%'})}${c.passive_pad_signal===false?'<p>Ảnh chân dung cần được kiểm tra bổ sung.</p>':''}</section>`;}
function identityResultBox(d){
 const result=d.identity_result;
 if(!result)return '';
 return `<section id="identity-result" class="notice ${result.status==='passed'?'':'warning'}" role="status" tabindex="-1"><h3>${esc(result.title)}</h3><p>${esc(result.message)}</p></section>`;
}
function documentUpload(side,label,d){
 const url=d.document_previews?.[side];
 return `<div class="document-upload"><label>${label}<input id="file-${side}" type="file" name="${side}" accept="image/jpeg,image/png" ${url?'':'required'}></label><div class="document-preview-wrap"><div id="drop-${side}" class="document-preview" role="button" tabindex="0" aria-label="Chọn hoặc kéo thả ảnh ${label.toLocaleLowerCase('vi')}"><img id="preview-${side}" draggable="false" alt="Ảnh ${label.toLocaleLowerCase('vi')}" ${url?'src="'+esc(url)+'"':'hidden'}><span id="empty-${side}" ${url?'hidden':''}>Kéo ảnh vào đây hoặc bấm để chọn</span></div><button type="button" id="remove-${side}" class="remove-document-image" aria-label="Bỏ ảnh ${label.toLocaleLowerCase('vi')}" title="Bỏ ảnh ${label.toLocaleLowerCase('vi')}" ${url?'':'hidden'}>×</button></div><p id="preview-caption-${side}" class="preview-caption" role="status">${url?(d.document_status==='error'?'Ảnh đã lưu':'Ảnh đã xử lý'):''}</p></div>`;
}
async function removeDocumentImage(side){
 if(writesPending)return;
 const input=$('file-'+side);
 if(!current.draft.document_previews?.[side]){input.value='';input.dispatchEvent(new Event('change',{bubbles:true}));input.focus();return;}
 const profile=current,visit=navigationId,actor=me.id;
 const other=side==='front'?'back':'front',selected=$('file-'+other).files[0];
 const controls=Array.from($('detail').querySelectorAll('button,input'),el=>[el,el.disabled]);
 writesPending++;controls.forEach(([el])=>el.disabled=true);
 try{
  const result=await api(`/api/profiles/${profile.id}/document-preview/${side}/remove`,{revision:profile.revision});
  if(me?.id!==actor||navigationId!==visit||current?.id!==profile.id)return;
  current=result;render();
  if(selected){const transfer=new DataTransfer();transfer.items.add(selected);$('file-'+other).files=transfer.files;$('file-'+other).dispatchEvent(new Event('change',{bubbles:true}));}
  say('Đã bỏ ảnh. Vui lòng chọn ảnh thay thế.');$('file-'+side).focus();
 }finally{writesPending--;controls.forEach(([el,disabled])=>{if(el.isConnected)el.disabled=disabled;});}
}
function documentsPanel(d){
 const complete=d.document_status==='complete';
 return `<section id="documents-step"><h3>Giấy tờ tùy thân</h3><p class="muted">Chọn ảnh rõ nét của hai mặt căn cước. Định dạng JPG, PNG; tối đa 8 MB mỗi ảnh.</p><form id="documents" novalidate><div class="document-uploads">${[['front','Mặt trước'],['back','Mặt sau']].map(([side,label])=>documentUpload(side,label,d)).join('')}</div><button id="read-documents" class="primary" ${complete?'hidden':''}>Tiếp tục</button></form>${d.document_status&&!complete?'<p class="notice warning">'+esc(d.document_errors?.join(' ')||'Chưa đọc được đầy đủ thông tin. Vui lòng chọn lại ảnh rõ nét.')+'</p>':''}${complete?`<section id="ocr-review" class="ocr-review" aria-labelledby="review-heading" tabindex="-1"><div class="ocr-heading"><span class="ocr-icon" aria-hidden="true">✓</span><div><h3 id="review-heading">Thông tin trên giấy tờ</h3><p>Vui lòng đối chiếu thông tin trước khi tiếp tục.</p></div></div>${documentFacts(d.fields)}</section><p id="doc-change-notice" class="notice warning" role="status" hidden></p><label class="confirmation"><input type="checkbox" id="agree">Tôi xác nhận thông tin trên khớp với giấy tờ đã cung cấp.</label><button id="review" class="primary awaiting-consent">Tiếp tục</button>`:''}</section>`;
}
function arrangeProfileActions(){
 const detail=$('detail'), riskSubmit=detail.querySelector('#risk button.primary');
 if(riskSubmit)riskSubmit.id='risk-next';
 const actions=document.createElement('div');actions.className='actions profile-actions';
 for(const id of ['consent','read-documents','review','continue-risk','read-safety-notice','risk-next','submit','back','leave-draft-button']){
  const button=$(id);if(!button)continue;
  // Preserve native submission and validation when placing form buttons in the footer.
  const form=button.closest('form');
  button.type=form?'submit':'button';if(form)button.setAttribute('form',form.id);
  const parent=button.parentElement;actions.append(button);
  if(parent.classList.contains('actions')&&!parent.children.length)parent.remove();
 }
 if(actions.children.length)detail.append(actions);
}
function documentFacts(fields={}){
 return '<dl class="document-facts">'+['Họ và tên','Số định danh','Ngày sinh','Đặc điểm nhận dạng'].map(k=>`<div><dt>${k}</dt><dd>${esc(fields[k]||(k==='Đặc điểm nhận dạng'?'Không có':'Chưa đọc được'))}</dd></div>`).join('')+'</dl>';
}
function render(){if(!current)return;const p=current,d=p.draft,editable=d&&['draft','needs_info'].includes(p.status);$('profile-title').textContent=me.role==='staff'?'Xem xét hồ sơ':p.status==='needs_info'?'Bổ sung hồ sơ':editable?'Tạo hồ sơ':'Chi tiết hồ sơ';document.title=$('profile-title').textContent+' · ChủVí';const contactLabel=me.role==='customer'?'Liên hệ nhân viên':'Chat với khách hàng';let html=`<div class="profile-card-heading"><h2>Hồ sơ CV-${esc(p.id.slice(0,8).toUpperCase())}</h2><button id="contact-staff" class="contact-button" aria-label="${contactLabel}" title="${contactLabel}"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20 11.5a8 8 0 0 1-8 8H5l-3 2v-10a8 8 0 0 1 8-8h2a8 8 0 0 1 8 8Z"/><path d="M7 9h8M7 13h5"/></svg><span>${contactLabel}</span></button></div>`;
 if(!isDraft())html+=`<span class="badge">${esc(statuses[p.status])}</span><p class="muted">${p.status==='approved'?'Nhân viên đã duyệt hồ sơ trong ChủVí.':'Trạng thái trên thể hiện tiến độ xử lý hồ sơ trong ChủVí.'} Việc mở tài khoản ngân hàng cần được xác minh riêng.</p>`;
 if(p.status==='approved'||p.status==='completed'){
  const method=p.payment_mode==='vnpay'?'VNPay':'ChủVí Bank';
  const payment=p.payment, pending=payment?.status==='pending'&&payment?.provider==='demo'&&p.payment_mode==='demo';
  html+=`<section class="payment-panel"><div class="payment-heading"><h3>${p.status==='completed'?'Thanh toán hoàn tất':'Thanh toán hồ sơ'}</h3><span class="payment-sandbox">Sandbox</span></div>`;
  if(p.status==='completed')html+=`<p>Phí dịch vụ: <strong>10.000 VNĐ</strong></p><p class="notice success">Đã thanh toán thành công · ${esc(payment?.provider==='demo'?'ChủVí Bank Sandbox':'VNPay Sandbox')}</p>`;
  else if(me.role==='customer'){
   html+=`<div class="payment-layout"><div class="payment-bank"><p class="payment-bank-label">${p.payment_mode==='demo'?'Ngân hàng thử nghiệm':'Cổng thanh toán'}</p><div class="payment-bank-brand"><span class="payment-bank-icon" aria-hidden="true">▥</span><strong>${esc(method)}</strong></div><p class="payment-bank-label">Số tiền thanh toán</p><div class="payment-amount">10.000 <small>VNĐ</small></div><p class="muted">Nội dung: Thanh toán hồ sơ CV-${esc(p.id.slice(0,8).toUpperCase())}</p>`;
   if(['failed','expired'].includes(payment?.status))html+='<p class="notice warning">Giao dịch chưa thành công hoặc đã hết hạn. Bạn có thể thử lại.</p>';
   if(pending)html+=`<p class="notice">Đang chờ xác nhận thanh toán.</p><div class="actions"><a class="payment-open-link" id="open-payment-form" href="/api/profiles/${esc(p.id)}/payment/demo/open" target="_blank" rel="noopener noreferrer">Mở trang thanh toán</a><button id="demo-failed">Hủy giao dịch</button></div>`;
   else html+=`<button id="pay-approved" class="primary">${payment?.status==='success'?'Xác nhận hoàn tất (đã thanh toán)':'Thanh toán 10.000 VNĐ'}</button>`;
   html+='</div>';
   if(p.payment_mode==='demo'&&pending)html+=`<div class="payment-qr"><h4>Mã QR thanh toán</h4><img id="payment-qr-image" src="/api/profiles/${esc(p.id)}/payment/demo/qr?ref=${encodeURIComponent(payment.txn_ref)}" alt="Mã QR mở trang thanh toán Sandbox của ChủVí Bank" width="192" height="192"><p>Quét QR bằng camera điện thoại cùng Wi-Fi để mở trang thanh toán.</p><p>Sandbox · Không chuyển tiền thật</p></div>`;
   else if(p.payment_mode==='demo')html+='<div class="payment-qr payment-qr-gateway"><h4>Mã QR thanh toán</h4><p>Bấm Thanh toán để tạo mã QR.</p></div>';
   else html+='<div class="payment-qr payment-qr-gateway"><h4>Mã QR thanh toán</h4><p>Mở VNPay để chọn ngân hàng và nhận mã QR từ cổng thanh toán.</p></div>';
   html+='</div>';
  }else html+='<p>Phí dịch vụ: <strong>10.000 VNĐ</strong></p><p>Đang chờ khách hàng thanh toán. Nhân viên không thực hiện thay khách.</p>';
  if(payment?.txn_ref)html+=`<p class="muted">Mã giao dịch: ${esc(payment.txn_ref)}</p>`;
  html+='<p id="payment-feedback" role="status" aria-live="polite" hidden></p>';
  html+='</section>';
 }
 if(d?.camera_test_skip)html+='<p class="notice warning test-mode-note"><strong>Hồ sơ kiểm thử · Chưa đối chiếu khuôn mặt</strong><br>Hoàn tất đối chiếu trước khi gửi hồ sơ.</p>';
 if(p.snapshot){html+=`<details ${editable?'':'open'}><summary>Bản đã nộp · phiên bản ${p.version}</summary>${facts({'Họ tên':p.snapshot.identity.name,'Ngày sinh':p.snapshot.identity.date_of_birth,'Số định danh':p.snapshot.identity.id_number||p.snapshot.identity.masked_id,'Đặc điểm nhận dạng':p.snapshot.identity.identifying_marks||'Không có'})}${analysisBox(p.snapshot.analysis)}${riskBox(p.snapshot.analysis.rules)}${essayBox(p.snapshot.assessment)}${acknowledgementBox(p.snapshot.acknowledgement)}</details>`;}
 if(p.acknowledgement?.action==='withdraw')html+=acknowledgementBox(p.acknowledgement);
 if(p.status==='needs_info'){const request=[...p.events].reverse().find(e=>e.kind==='needs_info');html+='<div class="notice warning"><h3>Nhân viên yêu cầu bổ sung</h3><p>'+esc(request?.note)+'</p><p>Quay lại bước tương ứng để cập nhật, sau đó đọc cảnh báo và gửi lại hồ sơ.</p></div>';}
 // Keep stored workflow IDs compatible; upload and review now share visible step 2.
 if(editable){const step=d.step,visibleStep=step<2?step:step-1;html+=`<ol class="steps">${['Đồng ý','Giấy tờ','Chân dung','Cảnh báo','Kết quả'].map((x,i)=>`<li class="${visibleStep===i?'active':''}">${i+1}. ${x}</li>`).join('')}</ol>`;
 if(step===0)html+='<h3>Xác nhận sử dụng giấy tờ và xử lý thông tin</h3><p>Vui lòng sử dụng giấy tờ tùy thân của chính bạn, còn hiệu lực, với hình ảnh rõ nét và đầy đủ thông tin. Ảnh giấy tờ, ảnh chân dung và thông tin bạn cung cấp sẽ được xử lý, lưu trữ để đối chiếu thông tin và hỗ trợ xem xét hồ sơ.</p><label><input type="checkbox" id="agree">Tôi xác nhận giấy tờ và thông tin cung cấp thuộc về mình, đồng thời đồng ý để ChủVí xử lý, lưu trữ dữ liệu phục vụ việc xem xét hồ sơ.</label><button id="consent" class="primary">Tiếp tục</button>';
 if(step===1||step===2)html+=documentsPanel(d);
 if(step===3)html+=`<h3>Ảnh chân dung</h3>
 <div class="portrait-comparison">
 <figure><figcaption>Ảnh chân dung</figcaption><video id="camera" autoplay playsinline muted ${d.portrait_preview?'hidden':''}></video><canvas id="capture" hidden></canvas>
 <img id="saved-portrait" alt="Ảnh chân dung đã chụp" ${d.portrait_preview?'src="'+esc(d.portrait_preview)+'"':'hidden'}></figure>
 <figure><figcaption>Mặt trước căn cước</figcaption><img alt="Mặt trước căn cước đã cung cấp" ${d.document_previews?.front?'src="'+esc(d.document_previews.front)+'"':'hidden'}></figure></div>
 <div class="actions"><button id="camera-start">Mở camera</button><button id="camera-capture" disabled>${d.portrait_preview?'Chụp lại':'Chụp ảnh'}</button></div>
 <p id="capture-status" class="muted" role="status"></p>${identityResultBox(d)}
 <button id="continue-risk" class="primary" ${d.identity_result?.status==='passed'?'':'disabled'}>Tiếp tục</button>`;
 if(step===4)html+=safetyNotice(d)+(d.safety_notice_read?riskForm(d):'');
 if(step===5&&!d.safety_notice_read)html+='<p class="notice warning">Vui lòng quay lại phần Cảnh báo để đọc và xác nhận các lưu ý an toàn trước khi gửi hồ sơ.</p>';
 if(step===5){
  html+=`<h3>Kiểm tra hồ sơ</h3>${documentFacts(d.fields)}${analysisBox(d.analysis)}${riskBox(d.risk)}${essayBox(d.assessment)}${d.questionnaire_outdated?'<p class="notice warning">Hồ sơ đang dùng bộ câu hỏi cũ. Quay lại bước Cảnh báo và trả lời bộ 7 câu hỏi hiện tại trước khi nộp.</p>':`<label><input type="checkbox" id="ack">${esc(d.risk?.acknowledgement_text)}</label>`}`;
  if(!d.questionnaire_outdated){
   const submitLabel=d.risk?.level==='Cao'?'Vẫn nộp hồ sơ để ngân hàng tư vấn và thẩm định':'Gửi hồ sơ';
   html+=`<button id="submit" class="primary awaiting-consent" disabled>${submitLabel}</button>`;
  }
 }
 if(step>0)html+=`<div class="actions"><button id="back">Quay lại</button></div>`;
 }
 if(me.role==='staff'){if(p.status==='submitted')html+='<button id="receive" class="primary">Tiếp nhận bản bổ sung</button>';if(p.status==='in_review')html+='<section class="staff-decision"><h3>Xử lý hồ sơ</h3><label>Phản hồi cho khách hàng<textarea id="staff-note" maxlength="2000" rows="4" required placeholder="Nhập kết quả, lý do hoặc thông tin cần bổ sung."></textarea></label><div class="actions"><button id="approve-case" class="primary">Duyệt hồ sơ</button><button id="request-info">Yêu cầu bổ sung</button><button id="reject-case" class="danger">Từ chối</button><button id="close-case">Kết thúc tư vấn</button></div></section>';}
 if(p.result)html+='<div class="notice"><h3>Kết quả xem xét</h3><p>'+esc(p.result)+'</p></div>';
 if(!isDraft()){
  const eventLabels={payment_pending:'Chờ thanh toán',payment_success:'Thanh toán thành công',payment_failed:'Thanh toán thất bại',payment_expired:'Thanh toán hết hạn'};
  html+=`<details id="processing-history" class="processing-history" ${$('processing-history')?.open?'open':''}><summary>Lịch sử xử lý</summary><ul class="timeline">${p.events.map(e=>`<li><strong>${esc(eventLabels[e.kind]||statuses[e.kind]||e.kind)}</strong> · ${when(e.created)}<br>${esc(e.note)}</li>`).join('')}</ul></details>`;
 }
 if(me.role==='customer'&&!['draft','closed','approved','completed','rejected','withdrawn'].includes(p.status)){const high=d?.risk?.level==='Cao'&&!d.questionnaire_outdated;if(high&&!(editable&&d.step===5))html+=`<label><input type="checkbox" id="withdraw-ack">${esc(d.risk.acknowledgement_text)}</label>`;html+=`<button id="withdraw" ${high?'disabled':''}>${high?'Tạm dừng / Hủy yêu cầu':'Rút yêu cầu'}</button>`;}
 if(isDraft())html+='<div class="actions"><button id="leave-draft-button">Lưu nháp / Hủy hồ sơ</button></div>';
 releasePreviews();$('detail').innerHTML=html;arrangeProfileActions();$('detail').hidden=false;$('refresh-profile').hidden=isDraft();
 syncChatHelp();
 $('detail').querySelectorAll('form').forEach(form=>form.noValidate=true);
 if(d?.camera_test_skip){if($('continue-risk'))$('continue-risk').disabled=false;if($('submit'))$('submit').disabled=true;}
 const bind=(id,fn)=>{if($(id))$(id).onclick=()=>safe(fn);};
 bind('leave-draft-button',()=>navigate('#/ho-so'));
 bind('contact-staff',()=>openChat(p.id));
 bind('read-safety-notice',()=>{if(!requireAgreement($('safety-agree'),'Vui lòng xác nhận đã đọc và hiểu các lưu ý an toàn.'))return;return act('read_safety_notice',{agreed:true});});
 if($('safety-agree'))$('safety-agree').onchange=()=>{$('read-safety-notice').classList.toggle('awaiting-consent',!$('safety-agree').checked);if($('safety-agree').checked)say('');};
 bind('consent',()=>{
  if(!requireAgreement($('agree'),'Vui lòng xác nhận đồng ý xử lý thông tin.'))return;
  return act('consent',{agreed:true});
 });
 if($('consent')){
  const updateConsent=()=>{$('consent').classList.toggle('awaiting-consent',!$('agree').checked);if($('agree').checked)say('');};
  $('agree').onchange=updateConsent;updateConsent();
 }
 bind('review',()=>{if(!requireAgreement($('agree'),'Vui lòng xác nhận thông tin trên giấy tờ.'))return;return act('review',{agreed:true});});
 bind('submit',()=>{
  if(!requireAgreement($('ack'),'Vui lòng xác nhận đã đọc nội dung cảnh báo.'))return;
  return act('submit',{agreed:true});
 });
 bind('pay-approved',async()=>{
  if(p.payment_mode==='demo'){
   const result=await api(`/api/profiles/${p.id}/payment/demo`,{revision:p.revision,agreed:true});
   if(current?.id===p.id){current=result;render();}await refresh();return;
  }
   if(paymentWatch||paymentPopup){say('Giao dịch thanh toán đang chờ kết quả. Hãy hoàn tất hoặc đợi giao dịch hết hạn trước khi thử lại.');return;}
   const popup=window.open('about:blank','chuvi-vnpay-payment','popup,width=900,height=760');
   if(!popup){say('Trình duyệt đã chặn cửa sổ thanh toán. Hãy cho phép cửa sổ bật lên rồi thử lại.');return;}
   paymentPopup=popup;
   try{
    const result=await api(`/api/profiles/${p.id}/payment/vnpay`,{revision:p.revision,agreed:true});
    if(result.profile){popup.close();paymentPopup=null;if(current?.id===p.id){current=result.profile;render();}await refresh();return;}
    popup.location.replace(result.redirect_url);
    say('Đã mở VNPay trong cửa sổ riêng. Hoàn tất thanh toán trong 15 phút.');
    watchPayment(p.id,result.payment.txn_ref,result.payment.expires_at,popup);
   }catch(e){popup.close();paymentPopup=null;throw e;}
 });
 const demoResult=async outcome=>{
  if(demoPaymentBusy)return;
  demoPaymentBusy=true;
  const actor=me?.id,visit=navigationId;writesPending++;
  const buttons=['demo-success','demo-failed'].map($).filter(Boolean);
  buttons.forEach(button=>button.disabled=true);
  say('Đang xử lý thanh toán…');
  const feedback=$('payment-feedback');if(feedback){feedback.hidden=false;feedback.textContent='Đang xử lý thanh toán…';}
  try{
   const result=await api(`/api/profiles/${p.id}/payment/demo/result`,{txn_ref:p.payment.txn_ref,outcome});
   if(me?.id!==actor)return;
   if(visit===navigationId&&current?.id===p.id){current=result;render();}
   await refresh();const notice=paymentReceipt(result.payment,result);say(notice.text,notice.kind,10000);
   if(me?.id===actor&&current?.id===p.id&&$('payment-feedback')){$('payment-feedback').hidden=false;$('payment-feedback').textContent=notice.text;}
  }catch(error){
   if(me?.id===actor&&visit===navigationId&&current?.id===p.id){
    try{const latest=await api(`/api/profiles/${p.id}`);if(me?.id===actor&&visit===navigationId&&current?.id===p.id){current=latest;render();}}catch{}
    if($('payment-feedback')){$('payment-feedback').hidden=false;$('payment-feedback').textContent=error.message;}
   }
   throw error;
  }finally{demoPaymentBusy=false;writesPending--;buttons.forEach(button=>button.disabled=false);}
 };
 bind('demo-failed',()=>demoResult('failed'));
 bind('back',()=>act('back',{step:d.step===2?0:d.step-1}));bind('receive',()=>act('receive'));bind('request-info',()=>staffDecision('request_info'));bind('approve-case',()=>staffDecision('approve'));bind('reject-case',()=>staffDecision('reject'));bind('close-case',()=>staffDecision('close'));bind('withdraw',async()=>{const code='CV-'+p.id.slice(0,8).toUpperCase();if(await openConfirmDialog({badge:'XÁC NHẬN RÚT HỒ SƠ',title:`Bạn muốn rút hồ sơ ${code}?`,description:'Hồ sơ sẽ dừng xử lý và chuyển sang trạng thái Đã rút. Lịch sử xử lý và thông tin đã gửi vẫn được lưu để đối chiếu.',details:[['Mã hồ sơ',code],['Trạng thái hiện tại',statuses[p.status]||p.status]],confirmLabel:'Xác nhận rút hồ sơ',cancelLabel:'Giữ hồ sơ',tone:'danger'}))await act('withdraw',{agreed:Boolean(($('ack')||$('withdraw-ack'))?.checked)});});
 const ack=$('ack')||$('withdraw-ack');if(ack)ack.onchange=()=>{if($('submit')){$('submit').disabled=!ack.checked||Boolean(d?.camera_test_skip);$('submit').classList.toggle('awaiting-consent',!ack.checked);}if($('withdraw')&&d?.risk?.level==='Cao')$('withdraw').disabled=!ack.checked;};
 if($('documents')){
  const form=$('documents');
  form.onsubmit=e=>{e.preventDefault();safe(()=>upload('documents',new FormData(form)));};
  form.onchange=e=>{
   const input=e.target;if(input.type!=='file')return;
   const side=input.name,img=$('preview-'+side),empty=$('empty-'+side);let file=input.files[0];
   clearFieldError(input);input.setCustomValidity('');
   let error='';
   if(file&&!(file.type==='image/jpeg'||file.type==='image/png'||!file.type&&/\.(jpe?g|png)$/i.test(file.name)))error='Vui lòng chọn ảnh JPG hoặc PNG.';
   if(file&&file.size>8*1024*1024)error='Mỗi ảnh tối đa 8 MB.';
   if(error){input.value='';file=null;input.setCustomValidity(error);fieldError(input,error);}
   if(previewURLs.has(side)){URL.revokeObjectURL(previewURLs.get(side));previewURLs.delete(side);}
   img.onerror=null;empty.textContent='Kéo ảnh vào đây hoặc bấm để chọn';
   if(file){const url=URL.createObjectURL(file);previewURLs.set(side,url);img.src=url;img.hidden=false;empty.hidden=true;$('preview-caption-'+side).textContent='Ảnh đã chọn';
    img.onerror=()=>{if(img.getAttribute('src')!==url)return;img.hidden=true;empty.hidden=false;empty.textContent='Không xem được ảnh';input.setCustomValidity('Tệp ảnh không hợp lệ.');fieldError(input,'Tệp ảnh không hợp lệ. Vui lòng chọn JPG hoặc PNG.');};
   }else{img.onerror=null;const saved=d.document_previews?.[side];if(saved)img.src=saved;else img.removeAttribute('src');img.hidden=!saved;empty.hidden=!!saved;$('preview-caption-'+side).textContent=saved?(d.document_status==='error'?'Ảnh đã lưu':'Ảnh đã xử lý'):'';}
   $('remove-'+side).hidden=!file&&!d.document_previews?.[side]&&!error;
   const pending=Array.from(form.querySelectorAll('input[type=file]')).some(f=>f.files.length);
   $('read-documents').hidden=d.document_status==='complete'&&!pending;
   if(!pending&&d.document_status==='complete')form.querySelectorAll('input').forEach(f=>{if(f.validity.valid)clearFieldError(f);});
   if($('review')){$('agree').checked=false;$('agree').disabled=pending;$('review').hidden=pending;$('review').classList.add('awaiting-consent');$('doc-change-notice').hidden=!pending;$('doc-change-notice').textContent='Ảnh đã thay đổi. Vui lòng đọc lại thông tin.';}
  };
  for(const side of ['front','back']){
   const zone=$('drop-'+side),input=$('file-'+side);let depth=0;
   const available=()=>!writesPending&&!input.disabled;
   zone.onclick=()=>{if(available())input.click();};
   zone.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();if(available())input.click();}};
   zone.ondragenter=e=>{e.preventDefault();if(available()){depth++;zone.classList.add('drag-over');}};
   zone.ondragover=e=>{e.preventDefault();if(e.dataTransfer)e.dataTransfer.dropEffect=available()?'copy':'none';};
   zone.ondragleave=e=>{e.preventDefault();depth=Math.max(0,depth-1);if(!depth)zone.classList.remove('drag-over');};
   zone.ondrop=e=>{
    e.preventDefault();depth=0;zone.classList.remove('drag-over');if(!available())return;
    const files=e.dataTransfer?.files;if(!files?.length)return;
    if(files.length!==1){say('Mỗi khung chỉ nhận một ảnh. Vui lòng kéo từng ảnh vào đúng mặt.');return;}
    const transfer=new DataTransfer();transfer.items.add(files[0]);input.files=transfer.files;
    input.dispatchEvent(new Event('change',{bubbles:true}));
   };
   $('remove-'+side).onclick=()=>safe(()=>removeDocumentImage(side));
  }
  if($('review'))$('agree').onchange=()=>{$('review').classList.toggle('awaiting-consent',!$('agree').checked);};
 }
 if($('risk')){updateEssays();$('risk').onchange=updateEssays;$('risk').onsubmit=e=>{e.preventDefault();const fd=new FormData(e.target);safe(()=>act('risk',{questionnaire_version:questionnaire.version,answers:questionnaire.questions.map(q=>fd.get(q.id)),essays:Object.fromEntries(questionnaire.essays.filter(q=>fd.has(q.id)).map(q=>[q.id,fd.get(q.id)]))}));};}
 bind('camera-start',async()=>{if(callSession)throw Error('Vui lòng kết thúc cuộc gọi trước khi chụp ảnh chân dung.');stopCamera();stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'user'},audio:false});const video=$('camera');video.hidden=false;$('capture').hidden=true;$('saved-portrait').hidden=true;video.srcObject=stream;video.onloadeddata=()=>{$('camera-capture').disabled=false;};});
 bind('camera-capture',async()=>{
  if(capturePending||writesPending)return;
  const v=$('camera');if(!v.videoWidth)throw Error('Hãy mở camera trước.');
  capturePending=true;$('continue-risk').disabled=true;
  try{
   const c=$('capture'),scale=Math.min(1,1280/Math.max(v.videoWidth,v.videoHeight));
   c.width=Math.round(v.videoWidth*scale);c.height=Math.round(v.videoHeight*scale);
   c.getContext('2d').drawImage(v,0,0,c.width,c.height);
   stopCamera();v.hidden=true;v.srcObject=null;c.hidden=false;$('saved-portrait').hidden=true;
   $('camera-capture').disabled=true;
   if($('identity-result'))$('identity-result').hidden=true;
   portraitBlob=await new Promise(r=>c.toBlob(r,'image/jpeg',.92));
   if(!portraitBlob)throw Error('Chưa chụp được ảnh. Hãy thử lại.');
   $('capture-status').textContent='Đã chụp. Đang so khớp khuôn mặt…';
   const fd=new FormData();fd.append('selfie',portraitBlob,'portrait.jpg');
   await upload('portrait',fd);
  }finally{capturePending=false;}
 });
 bind('continue-risk',async()=>{if(capturePending||writesPending)return;await act('continue_risk');$('risk')?.scrollIntoView({behavior:'smooth',block:'center'});});
}
async function upload(kind,fd){
 writesPending++;
 try{
  const visit=navigationId,pid=current.id,actor=me.id;
  fd.append('revision',current.revision);
  const buttons=Array.from($('detail').querySelectorAll('button,input,select,textarea'),b=>[b,b.disabled]);
  buttons.forEach(([b])=>b.disabled=true);
  say(kind==='portrait'?'Đang đối chiếu khuôn mặt…':'Đang căn chỉnh ảnh và đọc thông tin…');
  try{
   const result=await api(`/api/profiles/${pid}/images/${kind}`,fd);
   if(me?.id!==actor)return;
   if(visit!==navigationId||current?.id!==pid){await refresh();return;}
   current=result;stopCamera();render();
   if(kind==='documents'&&$('ocr-review')){
    $('ocr-review').scrollIntoView({behavior:'smooth',block:'center'});
    say('Đã đọc thông tin. Vui lòng kiểm tra và xác nhận.');
   }else if(kind==='portrait'){
    const passed=result.draft?.identity_result?.status==='passed';
    const target=$('identity-result');
    say(passed?'Đã có kết quả đối chiếu.':(result.draft?.identity_result?.title||'Chưa có kết quả so khớp. Hãy chụp và thử lại.'));
    if(target){target.setAttribute('tabindex','-1');target.style.scrollMarginTop=($('message').getBoundingClientRect().height+16)+'px';target.focus({preventScroll:true});target.scrollIntoView({behavior:'smooth',block:'start'});}
   }else say(result.draft?.document_errors?.join(' ')||'Chưa đọc đủ thông tin giấy tờ. Kiểm tra ảnh và thử lại.');
  }finally{buttons.forEach(([b,disabled])=>b.disabled=disabled);}
 }finally{writesPending--;}
 // Refreshing lists must not keep capturePending locked after the result is visible.
 refresh().catch(error=>say(error.message));
}
document.querySelectorAll('form').forEach(form=>form.noValidate=true);
document.addEventListener('submit',e=>{if(!validateForm(e.target)){e.preventDefault();e.stopImmediatePropagation();}},true);
for(const event of ['input','change'])document.addEventListener(event,e=>{const f=e.target;if(f.matches('input,select,textarea')&&f.validity.valid&&(f.type!=='checkbox'||f.checked))clearFieldError(f);});
function setPasswordVisible(btn,visible){
 const input=btn?.closest('.password-field')?.querySelector('input');
 if(!input)return;
 input.type=visible?'text':'password';
 btn.setAttribute('aria-pressed',String(visible));
 const label=visible?'Ẩn mật khẩu':'Hiển thị mật khẩu';
 btn.setAttribute('aria-label',label);btn.setAttribute('title',label);
 btn.innerHTML=visible?EYE_CLOSED_SVG:EYE_OPEN_SVG;
}
function resetPasswordToggles(root=document){
 root.querySelectorAll('.toggle-password').forEach(btn=>setPasswordVisible(btn,false));
}
function restoreRememberedLogin(){
 try{
  const saved=localStorage.getItem(REMEMBER_USER_KEY)||'';
  const userInput=$('login')?.querySelector('input[name="username"]');
  const rememberBox=$('remember-login');
  if(userInput&&saved){userInput.value=saved;if(rememberBox)rememberBox.checked=true;}
  else if(rememberBox){rememberBox.checked=false;}
 }catch(_){}
}
document.querySelectorAll('.toggle-password').forEach(btn=>{
 btn.onclick=()=>{setPasswordVisible(btn,btn.getAttribute('aria-pressed')!=='true');};
});
restoreRememberedLogin();
$('login').onsubmit=e=>{
 e.preventDefault();
 const raw=Object.fromEntries(new FormData(e.target));
 const remember=Boolean($('remember-login')?.checked);
 const payload={username:raw.username,password:raw.password,remember};
 safe(async()=>{
  await api('/api/login',payload);
  try{
   if(remember)localStorage.setItem(REMEMBER_USER_KEY,String(raw.username||'').trim());
   else localStorage.removeItem(REMEMBER_USER_KEY);
   localStorage.setItem('chuvi_auth_epoch',String(Date.now()));
  }catch(_){}
  e.target.reset();resetPasswordToggles(e.target);restoreRememberedLogin();await boot(true);
 });
};
$('register').onsubmit=e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.target));safe(async()=>{await api('/api/register',data);e.target.reset();resetPasswordToggles(e.target);say('Đã tạo tài khoản. Bạn có thể đăng nhập.');});};
$('logout').onclick=()=>safe(async()=>{if(!await confirmLeaveDraft())return;await endCall();await api('/api/logout',{});try{localStorage.setItem('chuvi_auth_epoch',String(Date.now()));}catch(_){}me=null;history.replaceState(null,'','#/ho-so');showAuth();restoreRememberedLogin();});
window.addEventListener('storage',async e=>{
 if(e.key!=='chuvi_auth_epoch')return;
 const prevId=me?.id||null;
 await boot(true);
 if(prevId&&me?.id&&me.id!==prevId)say(`Phiên đăng nhập đã chuyển sang ${identityLabel(me)} vì tab thường dùng chung cookie. Hãy mở cửa sổ Ẩn danh (Ctrl+Shift+N) hoặc trình duyệt khác để test 2 tài khoản cùng lúc.`,'warning',12000);
});
$('select-profiles').onclick=()=>{selectingProfiles=!selectingProfiles;selectedProfiles.clear();renderProfileRows();};
$('delete-selected').onclick=openDeleteProfiles;
$('new-profile').onclick=()=>safe(createProfile);
$('back-to-list').onclick=()=>safe(async()=>{await navigate('#/ho-so');await refresh();});
$('refresh-profile').onclick=()=>safe(async()=>{await refresh();await loadRoute();});
document.querySelector('.brand').onclick=e=>{if(me){e.preventDefault();safe(()=>navigate('#/ho-so'));}};
window.addEventListener('hashchange',()=>{if(me)safe(async()=>{
 if(leavePromise){if(current)history.replaceState(null,'','#/ho-so/'+current.id);return;}
 const target=location.hash;
 if(isDraft()&&target!=='#/ho-so/'+current.id){
  history.pushState(null,'','#/ho-so/'+current.id);
  if(!await confirmLeaveDraft())return;
  history.replaceState(null,'',target);
 }
 await loadRoute();await refresh();
});});
setInterval(()=>{if(me&&!document.hidden)refresh().catch(e=>say(e.message));},2000);
document.addEventListener('visibilitychange',()=>{if(me&&!document.hidden){safe(refresh);pollChat();}});
window.addEventListener('beforeunload',e=>{if(isDraft()){e.preventDefault();e.returnValue='';}else stopCamera();});
initChat();initCalls();boot();
