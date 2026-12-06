'use strict';
let staffStatsSequence=0;
const staffFilterIds=['staff-search','staff-status','staff-risk','staff-date-from','staff-date-to'];
const staffDateOptions={timeZone:'Asia/Ho_Chi_Minh'};
function staffDateRange(){
 const from=$('staff-date-from').value,to=$('staff-date-to').value;
 const start=from?Date.parse(from+'T00:00:00+07:00')/1000:null;
 const end=to?Date.parse(to+'T00:00:00+07:00')/1000+86400:null;
 const invalid=Boolean((from&&!Number.isFinite(start))||(to&&!Number.isFinite(end))||(from&&to&&from>to));
 return {from,to,start,end,invalid};
}
const searchFold=value=>String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').replace(/Đ/g,'D').toLowerCase();
function staffEmptyFilter(){return '<div class="staff-empty"><strong>Không có hồ sơ phù hợp</strong><p>Thử từ khóa khác hoặc xóa bộ lọc.</p></div>';}
function staffProfileList(rows){
 if(!rows.length)return profileRows.length?staffEmptyFilter():'<div class="staff-empty"><strong>Chưa có hồ sơ</strong><p>Hồ sơ mới sẽ xuất hiện khi khách hàng gửi.</p></div>';
 return '<table class="staff-table"><caption class="sr-only">Danh sách hồ sơ</caption><thead><tr><th>Hồ sơ / Khách hàng</th><th>Trạng thái</th><th>Cảnh báo</th><th>Cập nhật</th><th><span class="sr-only">Thao tác</span></th></tr></thead><tbody>'+rows.map(p=>{
  const riskClass={'Cao':'high','Trung bình':'medium','Thấp':'low'}[p.risk_level]||'none';
  return `<tr><td><strong>CV-${esc(p.id.slice(0,8).toUpperCase())}</strong><span class="staff-record-name">${esc(p.customer_name||(p.assigned_id?'Chưa có tên khách hàng':'Chưa tiếp nhận'))}</span></td><td><span class="staff-status status-${esc(p.status)}">${esc(statuses[p.status])}</span></td><td><span class="staff-risk risk-${riskClass}">${esc(p.risk_level||'Chưa đánh giá')}</span></td><td class="staff-updated"><time datetime="${new Date(p.updated*1000).toISOString()}">${new Date(p.updated*1000).toLocaleDateString('vi-VN',staffDateOptions)}</time><span>${new Date(p.updated*1000).toLocaleTimeString('vi-VN',{...staffDateOptions,hour:'2-digit',minute:'2-digit'})} · Bản ${p.version}</span></td><td><button data-open="${p.id}" class="${!p.assigned_id?'staff-receive':''}">${!p.assigned_id?'Tiếp nhận':'Xem hồ sơ'}<span aria-hidden="true"> →</span></button></td></tr>`;
 }).join('')+'</tbody></table>';
}
function initStaffWorkspace(){
 const staff=me?.role==='staff';
 document.body.classList.toggle('staff-workspace',staff);
 $('profiles').before($('staff-filters'));
 if(staff){$('page-title').textContent='Quản lý hồ sơ';$('list-title').textContent='Danh sách hồ sơ';}
 $('staff-overview').hidden=!staff;$('staff-filters').hidden=!staff;
 for(const id of staffFilterIds)$(id).value='';
 $('staff-date-error').hidden=true;$('staff-export').disabled=false;
 $('staff-statistics').replaceChildren();$('staff-breakdown').replaceChildren();
 $('staff-stats-error').textContent='';
 for(const id of staffFilterIds)$(id).oninput=renderProfileRows;
 $('staff-clear-filters').onclick=()=>{for(const id of staffFilterIds)$(id).value='';renderProfileRows();};
 $('staff-export').onclick=()=>safe(exportStaffReport);
}
function resetStaffWorkspace(){staffStatsSequence++;initStaffWorkspace();}
function staffVisibleRows(){
 if(me?.role!=='staff')return profileRows;
 const query=searchFold($('staff-search').value.trim()),status=$('staff-status').value,risk=$('staff-risk').value;
 const {start,end,invalid}=staffDateRange();
 if(invalid)return [];
 return profileRows.filter(p=>(!query||searchFold('CV-'+p.id+' '+(p.customer_name||'')).includes(query))&&(!status||p.status===status)&&(!risk||(p.risk_level||'Chưa đánh giá')===risk)&&(start===null||p.updated>=start)&&(end===null||p.updated<end));
}
function updateStaffFilters(rows){
 if(me?.role!=='staff')return;
 const value=$('staff-status').value;
 const options='<option value="">Tất cả trạng thái</option>'+Object.entries(statuses).filter(([key])=>key!=='draft').map(([key,label])=>`<option value="${esc(key)}">${esc(label)}</option>`).join('');
 if($('staff-status').innerHTML!==options){$('staff-status').innerHTML=options;$('staff-status').value=value;}
 const {from,to,invalid}=staffDateRange();
 const filtered=Boolean($('staff-search').value.trim()||$('staff-status').value||$('staff-risk').value||from||to);
 $('staff-date-error').hidden=!invalid;$('staff-date-error').textContent=invalid?'Ngày bắt đầu không được sau ngày kết thúc.':'';
 for(const id of ['staff-date-from','staff-date-to'])$(id).setAttribute('aria-invalid',String(invalid));
 if(invalid)$('staff-export').disabled=true;
 else if(!$('staff-export').dataset.busy)$('staff-export').disabled=false;
 $('staff-results').textContent=filtered?`${rows.length} / ${profileRows.length} hồ sơ`:`${rows.length} hồ sơ`;
 $('staff-clear-filters').hidden=!filtered;
}
async function refreshStaffStats(){
 if(me?.role!=='staff')return;
 const actor=me.id,sequence=++staffStatsSequence;
 try{
  const stats=await api('/api/staff/stats');
  if(me?.id!==actor||me.role!=='staff'||sequence!==staffStatsSequence)return;
  $('staff-stats-error').textContent='';
  const icons=['<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>','<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>','<path d="M4 7h16v13H4zM8 7V4h8v3M4 12h16M10 12v3h4v-3"/>','<path d="m12 3 10 18H2L12 3ZM12 9v5M12 17v1"/>'];
  const cards=[['Tổng hồ sơ',stats.total],['Chờ tiếp nhận',stats.unassigned_queue],['Tôi phụ trách',stats.assigned_to_me],['Cảnh báo cao',stats.by_risk.Cao]];
  $('staff-statistics').innerHTML=cards.map(([label,value],i)=>`<div class="staff-metric"><div><span>${esc(label)}</span><strong>${value}</strong></div><svg viewBox="0 0 24 24" aria-hidden="true">${icons[i]}</svg></div>`).join('');
  const bars=(counts,labels)=>Object.entries(counts).filter(([key])=>key!=='draft').map(([key,count])=>`<div class="staff-bar"><div><span>${esc(labels?.[key]||key)}</span><strong>${count}</strong></div><meter min="0" max="${Math.max(1,stats.total)}" value="${count}" aria-label="${esc(labels?.[key]||key)}">${count}</meter></div>`).join('');
  $('staff-breakdown').innerHTML='<section><h3>Theo trạng thái</h3>'+bars(stats.by_status,stats.statuses)+'</section><section><h3>Theo mức cảnh báo</h3>'+bars(stats.by_risk)+'</section>';
 }catch(e){if(me?.id===actor&&sequence===staffStatsSequence)$('staff-stats-error').textContent='Chưa tải được thống kê. Hệ thống sẽ tự thử lại.';}
}
async function exportStaffReport(){
 const actor=me?.id,button=$('staff-export'),dates=staffDateRange();if(dates.invalid)return;button.disabled=true;button.dataset.busy='1';
 try{
  const params=new URLSearchParams({q:$('staff-search').value.trim(),status:$('staff-status').value,risk:$('staff-risk').value,date_from:dates.from,date_to:dates.to});
  const response=await fetch('/api/staff/report.csv?'+params,{credentials:'same-origin',signal:timeoutSignal(15000)});
  if(!response.ok){const error=await response.json();if(response.status===401){me=null;showAuth();}throw Error(error.error||'Chưa xuất được báo cáo.');}
  const blob=await response.blob();if(me?.id!==actor)return;
  const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='chuvi-ho-so.csv';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }finally{delete button.dataset.busy;button.disabled=Boolean(me?.role==='staff'&&staffDateRange().invalid);}
}
async function staffDecision(action){
 const field=$('staff-note'),note=field.value.trim();
 if(!note){fieldError(field,'Vui lòng nhập nội dung phản hồi cho khách hàng.');focusField(field);return;}
 if(['approve','reject'].includes(action)){
  const code=current?.id?'CV-'+current.id.slice(0,8).toUpperCase():'';
  const customerName=current?.snapshot?.identity?.name||current?.draft?.fields?.['Họ và tên']||'Khách hàng';
  const approved=action==='approve';
  const confirmed=await openConfirmDialog({
   badge:approved?'XÁC NHẬN DUYỆT HỒ SƠ':'XÁC NHẬN TỪ CHỐI',
   title:approved?`Duyệt hồ sơ ${code}?`:`Từ chối hồ sơ ${code}?`,
   description:approved
    ?'Hồ sơ sẽ chuyển sang Chờ thanh toán và gửi thông báo cho khách hàng. Thanh toán mô phỏng do khách tự thực hiện sau khi được duyệt.'
    :'Hồ sơ sẽ chuyển sang trạng thái Đã từ chối và gửi lý do từ chối cho khách hàng.',
   details:[
    ['Mã hồ sơ',code],
    ['Khách hàng',customerName],
    [approved?'Phản hồi gửi khách hàng':'Lý do từ chối',note],
   ],
   confirmLabel:approved?'Xác nhận duyệt hồ sơ':'Xác nhận từ chối',
   cancelLabel:'Quay lại',
   tone:approved?'primary':'danger',
  });
  if(!confirmed)return;
 }
 await act(action,{note});
}
