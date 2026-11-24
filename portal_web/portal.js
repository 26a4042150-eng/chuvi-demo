'use strict';
let me=null, current=null, statuses={}, stream=null, portraitBlob=null, navigationId=0, createPending=false;
const $=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const when=t=>new Date(t*1000).toLocaleString('vi-VN');
const say=text=>{$('message').textContent=text;};
async function api(path,body,method){
 const options={method:method||(body?'POST':'GET'),credentials:'same-origin',headers:{}};
 if(options.method!=='GET')options.headers['X-CSRF-Token']=me?.csrf||'';
 if(body instanceof FormData)options.body=body;
 else if(body){options.headers['Content-Type']='application/json';options.body=JSON.stringify(body);}
 const res=await fetch(path,options);const data=await res.json();
 if(!res.ok){if(res.status===401&&me){me=null;showAuth();}throw Error(data.error||(res.status===422?'Thông tin nhập chưa hợp lệ.':'Không thực hiện được yêu cầu.'));}
 return data;
}
function stopCamera(){if(stream)stream.getTracks().forEach(t=>t.stop());stream=null;portraitBlob=null;}
function showAuth(){navigationId++;stopCamera();$('auth').hidden=false;$('workspace').hidden=true;$('logout').hidden=true;$('identity').textContent='Hỗ trợ đăng ký và xem xét hồ sơ';current=null;$('detail').hidden=true;$('detail').replaceChildren();$('profiles').replaceChildren();$('notifications').replaceChildren();document.title='ChủVí · Hồ sơ của bạn';}
async function boot(forceList=false){
 try{me=await api('/api/me');}catch(e){showAuth();return;}
 $('auth').hidden=true;$('workspace').hidden=false;$('logout').hidden=false;$('identity').textContent=me.display_name+' · '+(me.role==='staff'?'Nhân viên':'Khách hàng');$('role-label').textContent=me.role==='staff'?'PHÂN HỆ NGÂN HÀNG':'PHÂN HỆ KHÁCH HÀNG';$('page-title').textContent=me.role==='staff'?'Tiếp nhận và xử lý':'Hồ sơ của tôi';$('list-title').textContent=me.role==='staff'?'Hàng đợi và hồ sơ được giao':'Danh sách hồ sơ';$('new-profile').hidden=me.role!=='customer';$('back-to-list').textContent=me.role==='staff'?'← Danh sách hồ sơ':'← Hồ sơ của tôi';
 if(forceList||!location.hash)history.replaceState(null,'','#/ho-so');
 await safe(async()=>{await refresh();await loadRoute();});
}
async function refresh(){if(!me)return;const actor=me.id,data=await api('/api/profiles');if(me?.id!==actor)return;statuses=data.statuses;
 $('profiles').innerHTML=data.profiles.length?data.profiles.map(p=>`<div class="row"><div><strong>CV-${esc(p.id.slice(0,8).toUpperCase())}</strong><p class="muted">${when(p.updated)} · Phiên bản ${p.version}</p><span class="badge">${esc(statuses[p.status])}</span></div><button data-open="${p.id}">${me.role==='staff'&&!p.assigned_id?'Nhận xử lý':me.role==='customer'&&['draft','needs_info'].includes(p.status)?'Tiếp tục hồ sơ':'Xem hồ sơ'}</button></div>`).join(''):me.role==='customer'?'<div class="empty-state"><div class="empty-icon" aria-hidden="true">＋</div><h3>Hiện tại bạn chưa có hồ sơ nào</h3><p>Hãy nhấn nút “Tạo hồ sơ” để bắt đầu hoàn thiện thông tin theo 5 bước.</p><button id="empty-create" class="primary">＋ Tạo hồ sơ</button></div>':'<p class="muted">Chưa có hồ sơ cần xử lý. Hồ sơ được gửi đến sẽ xuất hiện tại đây.</p>';
 if($('empty-create')){$('empty-create').disabled=createPending;$('empty-create').onclick=()=>safe(createProfile);}
 $('profiles').querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>safe(async()=>{const p=data.profiles.find(x=>x.id===b.dataset.open);if(me.role==='staff'&&!p.assigned_id)await api(`/api/profiles/${p.id}/action`,{action:'receive',revision:p.revision});await openProfile(p.id);}));
 await refreshNotices();
}
async function refreshNotices(){if(!me)return;const actor=me.id,notices=await api('/api/notifications');if(me?.id!==actor)return;$('unread').textContent=notices.filter(n=>!n.read_at).length||'';$('notifications').innerHTML=notices.length?notices.map(n=>`<div class="notification ${n.read_at?'':'unread'}"><p>${esc(n.text)}</p><small>${when(n.created)}</small><div><button data-notice="${n.id}">Đánh dấu đã đọc</button></div></div>`).join(''):'<p class="muted">Chưa có thông báo.</p>'; $('notifications').querySelectorAll('[data-notice]').forEach(b=>b.onclick=()=>safe(async()=>{await api('/api/notifications/'+b.dataset.notice+'/read',{});await refreshNotices();}));}
function showList(){current=null;$('detail').hidden=true;$('detail').replaceChildren();$('profile-view').hidden=true;$('list-view').hidden=false;document.title=$('page-title').textContent+' · ChủVí';$('page-title').focus({preventScroll:true});window.scrollTo(0,0);}
async function loadRoute(){
 if(!me)return;
 const visit=++navigationId,match=/^#\/ho-so\/([a-f0-9]{32})$/.exec(location.hash);stopCamera();say('');
 if(!match){if(location.hash!=='#/ho-so')history.replaceState(null,'','#/ho-so');showList();return;}
 current=null;$('list-view').hidden=true;$('profile-view').hidden=false;$('detail').hidden=true;$('detail').replaceChildren();$('profile-loading').hidden=false;$('profile-title').textContent='Hồ sơ';window.scrollTo(0,0);
 try{const profile=await api('/api/profiles/'+match[1]);if(visit!==navigationId||!me)return;current=profile;render();$('profile-title').focus({preventScroll:true});}
 catch(e){if(visit!==navigationId||!me)return;history.replaceState(null,'','#/ho-so');showList();say(e.message);}
 finally{if(visit===navigationId)$('profile-loading').hidden=true;}
}
async function navigate(hash){if(location.hash!==hash)history.pushState(null,'',hash);await loadRoute();}
async function openProfile(id){await navigate('#/ho-so/'+id);}
async function createProfile(){
 if(createPending||me?.role!=='customer')return;
 const actor=me.id;createPending=true;$('new-profile').disabled=true;if($('empty-create'))$('empty-create').disabled=true;
 try{const profile=await api('/api/profiles',{});if(me?.id!==actor)return;await refresh();if(me?.id===actor)await openProfile(profile.id);}
 finally{createPending=false;$('new-profile').disabled=false;if($('empty-create'))$('empty-create').disabled=false;}
}
async function safe(fn){say('');try{await fn();}catch(e){say(e.message);}}
async function act(action,extra={}){const visit=navigationId,pid=current.id,actor=me.id;const result=await api(`/api/profiles/${pid}/action`,{action,revision:current.revision,...extra});if(me?.id!==actor)return;if(visit===navigationId&&current?.id===pid){current=result;stopCamera();render();}await refresh();}
const questions=['Có ai đề nghị bạn mở rồi giao tài khoản/thẻ cho họ dùng không?','Bạn có được hứa trả tiền chỉ vì mở tài khoản không?','Có ai yêu cầu bạn cung cấp mật khẩu, OTP hoặc SIM không?','Bạn được giới thiệu qua tuyển dụng online/Telegram và đang làm nhiệm vụ?','Bạn đang mở tài khoản theo hướng dẫn trực tiếp của người lạ?'];
function facts(fields){return '<dl>'+Object.entries(fields||{}).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v||'Chưa có')}</dd>`).join('')+'</dl>';}
function riskBox(r){return r?`<div class="notice ${r.level==='Cao'?'risk-high':r.level==='Trung bình'?'warning':''}"><h3>Cảnh báo ${esc(r.level)} · ${r.score}/${r.max_score}</h3><ul>${(r.reasons||[]).map(x=>'<li>'+esc(x)+'</li>').join('')}</ul><p>${esc(r.guidance)}</p></div>`:'';}
function analysisBox(a){if(!a)return '';const c=a.checks;return `<h3>${esc(a.result)}</h3>${facts({'Đọc thông tin giấy tờ':c.ocr_complete?'Đủ trường bắt buộc':'Chưa đầy đủ','Đối chiếu thông tin':c.information_reviewed?'Đã xác nhận':'Chưa xác nhận','So khớp khuôn mặt':c.face_matched===true?'Đạt điều kiện bản mẫu':'Chưa đạt/chưa có kết quả','Điểm tương đồng hiển thị':c.display_similarity_percent==null?'Chưa có':c.display_similarity_percent+'%','Tín hiệu kiểm tra ảnh chân dung':c.passive_pad_signal===true?'Thuận lợi, cần xác minh bổ sung':c.passive_pad_signal===false?'Cần kiểm tra bổ sung':'Chưa có kết quả'})}<p class="muted">Điểm quy đổi tham khảo, không phải xác suất xác thực danh tính. Bản mẫu chưa xác thực giấy tờ thật, dữ liệu dân cư hoặc sự hiện diện bằng video.</p>`;}
function documentsPanel(d){
 const complete=d.document_status==='complete';
 return `<section id="documents-step"><h3>Giấy tờ và xác nhận thông tin</h3><p class="muted">Tải đủ hai mặt giấy tờ, chạy OCR rồi đối chiếu thông tin ngay tại bước này. Mỗi ảnh tối đa 8 MB; lần đầu nạp mô hình có thể mất vài phút.</p><form id="documents"><label>Mặt trước<input type="file" name="front" accept="image/jpeg,image/png" required></label><label>Mặt sau<input type="file" name="back" accept="image/jpeg,image/png" required></label><button class="primary">${complete?'Xử lý lại giấy tờ':'Đọc thông tin bằng OCR'}</button></form>${d.document_status&&!complete?'<p class="notice warning">'+esc(d.document_errors?.join(' ')||'Chưa đọc đủ thông tin. Kiểm tra ảnh hoặc mô hình và thử lại.')+'</p>':''}${complete?`<section id="ocr-review" aria-labelledby="review-heading"><h3 id="review-heading">Kết quả OCR — đối chiếu và xác nhận</h3><p class="muted">Đây là thông tin từ bộ ảnh đã xử lý gần nhất. Nếu chưa đúng, chọn lại đủ hai mặt và bấm “Xử lý lại giấy tờ”.</p>${facts(d.fields)}<p class="muted">Số định danh được che bớt khi hiển thị. OCR không xác thực giấy tờ thật.</p><p id="doc-change-notice" class="notice warning" role="status" hidden></p><label><input type="checkbox" id="agree">Tôi đã đối chiếu và xác nhận thông tin trên khớp với giấy tờ.</label><button id="review" class="primary" disabled>Xác nhận và tiếp tục chụp chân dung</button></section>`:''}</section>`;
}
function render(){if(!current)return;const p=current,d=p.draft,editable=d&&['draft','needs_info'].includes(p.status);$('profile-title').textContent=me.role==='staff'?'Xem xét hồ sơ':p.status==='needs_info'?'Bổ sung hồ sơ':editable?'Tạo hồ sơ':'Chi tiết hồ sơ';document.title=$('profile-title').textContent+' · ChủVí';let html=`<h2>Hồ sơ CV-${esc(p.id.slice(0,8).toUpperCase())}</h2><span class="badge">${esc(statuses[p.status])}</span><p class="muted">Dữ liệu được lưu trên máy chủ sau mỗi bước hoàn tất. Kết quả không phải phê duyệt mở tài khoản ngân hàng.</p>`;
 if(p.snapshot){html+=`<details ${editable?'':'open'}><summary>Bản đã nộp · phiên bản ${p.version}</summary>${facts({'Họ tên':p.snapshot.identity.name,'Ngày sinh':p.snapshot.identity.date_of_birth,'Số định danh':p.snapshot.identity.masked_id})}${analysisBox(p.snapshot.analysis)}${riskBox(p.snapshot.analysis.rules)}</details>`;}
 if(p.status==='needs_info'){const request=[...p.events].reverse().find(e=>e.kind==='needs_info');html+='<div class="notice warning"><h3>Nhân viên yêu cầu bổ sung</h3><p>'+esc(request?.note)+'</p><p>Quay lại bước tương ứng để cập nhật, sau đó đọc cảnh báo và gửi lại hồ sơ.</p></div>';}
 // Keep stored workflow IDs compatible; upload and review now share visible step 2.
 if(editable){const step=d.step,visibleStep=step<2?step:step-1;html+=`<ol class="steps">${['Đồng ý','Giấy tờ','Chân dung','Cảnh báo','Kết quả'].map((x,i)=>`<li class="${visibleStep===i?'active':''}">${i+1}. ${x}</li>`).join('')}</ol>`;
 if(step===0)html+='<h3>Đồng ý xử lý hồ sơ</h3><p>Ảnh giấy tờ và thông tin được lưu cục bộ để tiếp tục xử lý và gửi xem xét. Chỉ dùng ảnh bạn có quyền sử dụng, ưu tiên dữ liệu thực hành.</p><label><input type="checkbox" id="agree">Tôi đồng ý xử lý và lưu dữ liệu cho bài thực hành.</label><button id="consent" class="primary">Bắt đầu</button>';
 if(step===1||step===2)html+=documentsPanel(d);
 if(step===3)html+=`<h3>Chân dung và so khớp</h3><video id="camera" autoplay playsinline muted></video><canvas id="capture"></canvas><div class="actions"><button id="camera-start">Mở camera</button><button id="camera-capture">Chụp ảnh</button></div><p id="capture-status" class="muted">Chụp chính diện, đủ sáng và chỉ có một người.</p><button id="portrait" class="primary">So khớp khuôn mặt</button>${d.matching?'<p class="notice">'+(d.matching.status==='processed'?'Điểm tương đồng hiển thị: '+esc(d.analysis.checks.display_similarity_percent)+'%. '+(d.matching.matched?'Đạt điều kiện bản mẫu.':'Chưa đạt điều kiện tiếp tục. Hãy chụp rõ, chính diện và thử lại.'):'Chưa xử lý được chân dung. Kiểm tra ảnh và mô hình rồi thử lại.')+'</p>':''}`;
 if(step===4)html+=`<h3>Kiểm tra quyền chủ động</h3><form id="risk">${questions.map((q,i)=>`<label>${i+1}. ${esc(q)}<select name="q${i}" required><option value="">Chọn câu trả lời</option><option ${d.answers[i]==='Không'?'selected':''}>Không</option><option ${d.answers[i]==='Có'?'selected':''}>Có</option></select></label>`).join('')}<button class="primary">Tổng hợp kết quả</button></form>`;
 if(step===5){const paid=p.payment?.status==='success';html+=`<h3>Kết quả và yêu cầu xem xét</h3>${facts(d.fields)}${analysisBox(d.analysis)}${riskBox(d.risk)}<section class="notice"><h3>Thanh toán dịch vụ thử nghiệm — sandbox</h3><p><strong>Người mua:</strong> khách hàng ChủVí.</p><p><strong>Người sử dụng/kích hoạt:</strong> chính khách hàng được hỗ trợ hoàn thiện hồ sơ; nhân viên xem xét báo cáo trên vai trò ngân hàng thử nghiệm.</p><p><strong>Người nhận thanh toán:</strong> merchant thử nghiệm ChủVí qua VNPay Sandbox.</p><p><strong>ChủVí cung cấp:</strong> hướng dẫn tải ảnh, OCR, đối chiếu, camera/chân dung, cảnh báo dấu hiệu dẫn dụ và đưa hồ sơ tới nhân viên xem xét.</p><p><strong>Hoạt động cần thực hiện:</strong> tự cung cấp ảnh hợp lệ, xác nhận thông tin, chụp chân dung, trả lời năm câu hỏi và theo dõi phản hồi. Thanh toán 10.000 VNĐ chỉ là giao dịch mô phỏng, không có dòng tiền thật hoặc phê duyệt tài khoản ngân hàng.</p><p><strong>Trạng thái thanh toán:</strong> ${paid?'Thành công trong sandbox':p.payment?.status==='failed'?'Thất bại trong sandbox':'Chưa thanh toán trong sandbox'}.</p>${paid?'':`<button id="pay-sandbox" class="primary">Thanh toán thử 10.000 VNĐ</button>`}</section><p>Hồ sơ sẽ được gửi vào hàng đợi của nhân viên sau khi thanh toán sandbox thành công. Bạn theo dõi phản hồi tại đây.</p><label><input type="checkbox" id="ack">Tôi đã đọc kết quả và cảnh báo.</label><button id="submit" class="primary" ${paid?'':'disabled'}>Gửi yêu cầu xem xét</button>`;}
 if(step>0)html+=`<div class="actions"><button id="back">← Quay lại bước trước</button></div>`;
 }
 if(me.role==='staff'){if(p.status==='submitted')html+='<button id="receive" class="primary">Bắt đầu xem xét bản mới</button>';if(p.status==='in_review')html+='<label>Nội dung phản hồi cho khách hàng<textarea id="staff-note" maxlength="2000" rows="4" placeholder="Nêu rõ thông tin cần bổ sung hoặc kết quả và bước tiếp theo."></textarea></label><div class="actions"><button id="request-info">Yêu cầu bổ sung</button><button id="close-case" class="primary">Gửi kết quả và kết thúc</button></div>';}
 if(p.result)html+='<div class="notice"><h3>Kết quả xem xét</h3><p>'+esc(p.result)+'</p></div>';
 if(p.snapshot||d?.risk)html+='<div class="actions"><button id="download-report">Tải báo cáo kiểm tra (JSON)</button></div>';
 html+='<h3>Lịch sử xử lý</h3><ul class="timeline">'+p.events.map(e=>`<li><strong>${esc(statuses[e.kind]||e.kind)}</strong> · ${when(e.created)}<br>${esc(e.note)}</li>`).join('')+'</ul>';
 if(me.role==='customer'&&!['closed','withdrawn'].includes(p.status))html+='<button id="withdraw">Rút yêu cầu</button>';
 $('detail').innerHTML=html;$('detail').hidden=false;
 const bind=(id,fn)=>{if($(id))$(id).onclick=()=>safe(fn);};
 bind('consent',()=>act('consent',{agreed:$('agree').checked}));bind('review',()=>act('review',{agreed:$('agree').checked}));bind('submit',()=>act('submit',{agreed:$('ack').checked}));bind('pay-sandbox',async()=>{const result=await api(`/api/profiles/${p.id}/payment/vnpay`,{});window.location.assign(result.redirect_url);});bind('back',()=>act('back',{step:d.step===2?0:d.step-1}));bind('receive',()=>act('receive'));bind('request-info',()=>act('request_info',{note:$('staff-note').value}));bind('close-case',()=>act('close',{note:$('staff-note').value}));bind('withdraw',async()=>{if(confirm('Bạn muốn rút hồ sơ này? Lịch sử vẫn được lưu.'))await act('withdraw');});
 bind('download-report',async()=>{const report=editable?d.analysis:(p.snapshot?.analysis||d?.analysis);const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ChuVi-bao-cao-kiem-tra.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 if($('documents')){
  const form=$('documents');
  form.onsubmit=e=>{e.preventDefault();safe(()=>upload('documents',new FormData(form)));};
  if($('review')){
   const changedFiles=()=>Array.from(form.querySelectorAll('input[type=file]')).some(input=>input.files.length>0);
   form.onchange=()=>{const pending=changedFiles();$('agree').checked=false;$('agree').disabled=pending;$('review').disabled=true;$('doc-change-notice').hidden=!pending;$('doc-change-notice').textContent=pending?'Bạn đã chọn ảnh mới. Hãy xử lý lại giấy tờ trước khi xác nhận thông tin.':'';};
   $('agree').onchange=()=>{$('review').disabled=!$('agree').checked||changedFiles();};
  }
 }
 if($('risk'))$('risk').onsubmit=e=>{e.preventDefault();const fd=new FormData(e.target);safe(()=>act('risk',{answers:questions.map((_,i)=>fd.get('q'+i))}));};
 bind('camera-start',async()=>{stopCamera();stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'user'},audio:false});$('camera').srcObject=stream;});
 bind('camera-capture',async()=>{const v=$('camera');if(!v.videoWidth)throw Error('Hãy mở camera trước.');const c=$('capture');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);portraitBlob=await new Promise(r=>c.toBlob(r,'image/jpeg',.92));$('capture-status').textContent='Đã chụp. Bấm So khớp khuôn mặt để tiếp tục.';});
 bind('portrait',async()=>{if(!portraitBlob)throw Error('Hãy chụp ảnh trước.');const fd=new FormData();fd.append('selfie',portraitBlob,'portrait.jpg');await upload('portrait',fd);});
}
async function upload(kind,fd){const visit=navigationId,pid=current.id,actor=me.id;fd.append('revision',current.revision);const buttons=Array.from($('detail').querySelectorAll('button'),b=>[b,b.disabled]);buttons.forEach(([b])=>b.disabled=true);say('Đang xử lý ảnh. Vui lòng đợi. Kết quả sẽ được lưu vào hồ sơ.');try{const result=await api(`/api/profiles/${pid}/images/${kind}`,fd);if(me?.id!==actor)return;if(visit!==navigationId||current?.id!==pid){await refresh();return;}current=result;stopCamera();render();await refresh();if(visit!==navigationId)return;if(kind==='documents'&&$('ocr-review')){$('ocr-review').scrollIntoView({behavior:'smooth',block:'center'});say('Đã đọc thông tin. Hãy đối chiếu và xác nhận ngay bên dưới để tiếp tục.');}else{say(kind==='documents'?'Chưa đọc đủ thông tin giấy tờ. Kiểm tra ảnh và thử lại.':'Đã xử lý và lưu kết quả.');}}finally{buttons.forEach(([b,disabled])=>b.disabled=disabled);}}
$('login').onsubmit=e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.target));safe(async()=>{await api('/api/login',data);e.target.reset();await boot(true);});};
$('register').onsubmit=e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.target));safe(async()=>{await api('/api/register',data);e.target.reset();say('Đã tạo tài khoản. Bạn có thể đăng nhập.');});};
$('logout').onclick=()=>safe(async()=>{await api('/api/logout',{});me=null;history.replaceState(null,'','#/ho-so');showAuth();});
$('new-profile').onclick=()=>safe(createProfile);
$('back-to-list').onclick=()=>safe(async()=>{await navigate('#/ho-so');await refresh();});
$('refresh').onclick=()=>safe(refresh);
$('refresh-profile').onclick=()=>safe(async()=>{await refresh();await loadRoute();});
window.addEventListener('hashchange',()=>{if(me)safe(loadRoute);});
setInterval(()=>{if(me)refresh().catch(e=>say(e.message));},10000);
window.addEventListener('beforeunload',stopCamera);
boot();
