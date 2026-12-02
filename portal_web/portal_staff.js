'use strict';
let staffStatsSequence=0;
const searchFold=value=>String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').replace(/Đ/g,'D').toLowerCase();
function staffRowIdentity(p){return me?.role==='staff'?`<p class="staff-customer-name">${esc(p.customer_name||'Hồ sơ chờ tiếp nhận')}</p><span class="staff-scope">${p.assigned_id?'Được giao cho tôi':'Chưa tiếp nhận'}</span>`:'';}
function staffEmptyFilter(){return '<p class="muted">Không có hồ sơ phù hợp với bộ lọc. Hãy thử mã hồ sơ hoặc điều chỉnh điều kiện tìm kiếm.</p>';}
function initStaffWorkspace(){
 const staff=me?.role==='staff';
 $('staff-overview').hidden=!staff;$('staff-filters').hidden=!staff;
 $('staff-search').value='';$('staff-status').value='';$('staff-risk').value='';
 $('staff-statistics').replaceChildren();$('staff-breakdown').replaceChildren();
 $('staff-stats-error').textContent='';
 for(const id of ['staff-search','staff-status','staff-risk'])$(id).oninput=renderProfileRows;
 $('staff-clear-filters').onclick=()=>{for(const id of ['staff-search','staff-status','staff-risk'])$(id).value='';renderProfileRows();};
 $('staff-export').onclick=()=>safe(exportStaffReport);
}
function resetStaffWorkspace(){staffStatsSequence++;initStaffWorkspace();}
function staffVisibleRows(){
 if(me?.role!=='staff')return profileRows;
 const query=searchFold($('staff-search').value.trim()),status=$('staff-status').value,risk=$('staff-risk').value;
 return profileRows.filter(p=>(!query||searchFold('CV-'+p.id+' '+(p.customer_name||'')).includes(query))&&(!status||p.status===status)&&(!risk||(p.risk_level||'Chưa đánh giá')===risk));
}
function updateStaffFilters(rows){
 if(me?.role!=='staff')return;
 const value=$('staff-status').value;
 const options='<option value="">Tất cả trạng thái</option>'+Object.entries(statuses).filter(([key])=>key!=='draft').map(([key,label])=>`<option value="${esc(key)}">${esc(label)}</option>`).join('');
 if($('staff-status').innerHTML!==options){$('staff-status').innerHTML=options;$('staff-status').value=value;}
 $('staff-results').textContent=`Hiển thị ${rows.length} / ${profileRows.length} hồ sơ`;
}
async function refreshStaffStats(){
 if(me?.role!=='staff')return;
 const actor=me.id,sequence=++staffStatsSequence;
 try{
  const stats=await api('/api/staff/stats');
  if(me?.id!==actor||me.role!=='staff'||sequence!==staffStatsSequence)return;
  $('staff-stats-error').textContent='';
  const cards=[['Tổng hồ sơ',stats.total],['Chờ tiếp nhận',stats.unassigned_queue],['Được giao cho tôi',stats.assigned_to_me],['Cảnh báo cao',stats.by_risk.Cao]];
  $('staff-statistics').innerHTML=cards.map(([label,value])=>`<div class="staff-metric"><span>${esc(label)}</span><strong>${value}</strong></div>`).join('');
  const bars=(counts,labels)=>Object.entries(counts).filter(([key])=>key!=='draft').map(([key,count])=>`<div class="staff-bar"><div><span>${esc(labels?.[key]||key)}</span><strong>${count}</strong></div><meter min="0" max="${Math.max(1,stats.total)}" value="${count}" aria-label="${esc(labels?.[key]||key)}">${count}</meter></div>`).join('');
  $('staff-breakdown').innerHTML='<section><h3>Theo trạng thái</h3>'+bars(stats.by_status,stats.statuses)+'</section><section><h3>Theo mức cảnh báo</h3>'+bars(stats.by_risk)+'</section>';
 }catch(e){if(me?.id===actor&&sequence===staffStatsSequence)$('staff-stats-error').textContent='Chưa tải được thống kê. Hệ thống sẽ tự thử lại.';}
}
async function exportStaffReport(){
 const actor=me?.id,button=$('staff-export');button.disabled=true;
 try{
  const params=new URLSearchParams({q:$('staff-search').value.trim(),status:$('staff-status').value,risk:$('staff-risk').value});
  const response=await fetch('/api/staff/report.csv?'+params,{credentials:'same-origin',signal:AbortSignal.timeout(15000)});
  if(!response.ok){const error=await response.json();if(response.status===401){me=null;showAuth();}throw Error(error.error||'Chưa xuất được báo cáo.');}
  const blob=await response.blob();if(me?.id!==actor)return;
  const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='chuvi-ho-so.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }finally{button.disabled=false;}
}
async function staffDecision(action){
 const field=$('staff-note'),note=field.value.trim();
 if(!note){fieldError(field,'Vui lòng nhập nội dung phản hồi cho khách hàng.');focusField(field);return;}
 if(['approve','reject'].includes(action)&&!confirm(action==='approve'?'Duyệt hồ sơ và gửi kết quả cho khách hàng? Đây là kết quả xem xét hồ sơ trong ChủVí.':'Từ chối hồ sơ và gửi lý do cho khách hàng?'))return;
 await act(action,{note});
}
