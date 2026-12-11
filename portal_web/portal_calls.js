'use strict';
let callSession=null,callInboxBusy=false,callHistorySequence=0,callHistorySignature='';
const callEndLabels={no_answer:'Không có người trả lời.',declined:'Cuộc gọi đã bị từ chối.',cancelled:'Cuộc gọi đã được hủy.',hangup:'Cuộc gọi đã kết thúc.',disconnected:'Cuộc gọi kết thúc do mất kết nối.',access_changed:'Cuộc gọi kết thúc vì người phụ trách hồ sơ đã thay đổi.'};
const callShortReasons={ringing:'Đang đổ chuông',accepted:'Đang gọi',no_answer:'Không trả lời',declined:'Đã từ chối',cancelled:'Đã hủy',hangup:'Đã kết thúc',disconnected:'Mất kết nối',access_changed:'Đổi phụ trách'};
function formatCallClock(seconds){
 const s=Math.max(0,Math.floor(Number(seconds)||0));
 const h=Math.floor(s/3600),m=Math.floor((s%3600)/60),r=s%60;
 const pad=n=>String(n).padStart(2,'0');
 return h?`${pad(h)}:${pad(m)}:${pad(r)}`:`${pad(m)}:${pad(r)}`;
}
function formatCallMinutes(seconds){
 const s=Math.max(0,Math.floor(Number(seconds)||0));
 if(!s)return '0 phút';
 const m=Math.floor(s/60),r=s%60;
 if(m&&r)return `${m} phút ${r} giây`;
 return m?`${m} phút`:`0 phút ${r} giây`;
}
function ensureCallTimerOrigin(state,serverDurationSec=0){
 if(state&&state.timerOriginMs==null)state.timerOriginMs=Date.now()-Math.max(0,Number(serverDurationSec)||0)*1000;
}
function currentCallSeconds(state){
 if(state?.timerOriginMs==null)return 0;
 return Math.max(0,Math.floor((Date.now()-state.timerOriginMs)/1000));
}
function syncCallTimerUI(){
 const state=callSession,timerEl=$('call-timer');
 if(!state||state.timerOriginMs==null){if(timerEl&&!callSession&&!$('call-panel').dataset.lastCallId)timerEl.hidden=true;return;}
 const clock=formatCallClock(currentCallSeconds(state));
 if(timerEl){timerEl.hidden=false;timerEl.textContent=clock;}
 if(state.connected)$('call-status').textContent='Đang trao đổi · '+clock;
}
function applyFinishedCallSummary(message,seconds,showDuration){
 const timerEl=$('call-timer');
 if(showDuration){
  const sec=Math.max(0,Math.round(Number(seconds)||0));
  const clock=formatCallClock(sec);
  if(timerEl){timerEl.hidden=false;timerEl.textContent=clock;}
  $('call-status').textContent=`${message} Thời lượng: ${clock} (${formatCallMinutes(sec)}).`;
 }else{
  if(timerEl){timerEl.hidden=true;timerEl.textContent='00:00';}
  $('call-status').textContent=message;
 }
}
function resetCallHistory(){
 callHistorySequence++;callHistorySignature='';
 if($('chat-call-history')){$('chat-call-history').hidden=true;$('chat-call-history').open=false;}
 if($('chat-call-list'))$('chat-call-list').replaceChildren();
}
async function refreshCallHistory(pid){
 if(!me||!pid||chatSession?.pid!==pid)return;
 const actor=me.id,seq=++callHistorySequence;
 try{
  const data=await api(`/api/profiles/${pid}/calls`);
  if(me?.id!==actor||seq!==callHistorySequence||chatSession?.pid!==pid)return;
  const panel=$('chat-call-history'),summary=$('chat-call-summary'),list=$('chat-call-list');
  if(!panel||!summary||!list)return;
  const calls=data.calls||[];
  const activeTick=calls.some(c=>c.status==='accepted')?Math.floor(Date.now()/1000):0;
  const signature=JSON.stringify([calls.length,data.audio_duration_seconds,data.video_duration_seconds,calls.map(c=>[c.id,c.status,c.duration_seconds,c.reason]),activeTick]);
  if(signature===callHistorySignature)return;
  callHistorySignature=signature;
  panel.hidden=false;
  const audioCount=calls.filter(c=>c.mode==='audio').length;
  const videoSec=data.video_duration_seconds||0,audioSec=data.audio_duration_seconds||0;
  if(!calls.length){
   summary.textContent='Thời lượng gọi thoại: 00:00 (0 phút)';
   list.innerHTML='<p class="muted" style="margin:8px 0 0">Chưa có cuộc gọi thoại hoặc video nào trong hồ sơ này.</p>';
   return;
  }
  const audioPart=`Gọi thoại: ${formatCallClock(audioSec)} (${formatCallMinutes(audioSec)}) · ${audioCount} cuộc`;
  summary.textContent=videoSec?`${audioPart} · Video: ${formatCallMinutes(videoSec)}`:audioPart;
  list.innerHTML=calls.map(c=>{
   const modeLabel=c.mode==='video'?'Cuộc gọi video':'Cuộc gọi thoại';
   const whoLabel=c.incoming?`${c.peer_name||'Đối tác'} gọi`:'Bạn gọi';
   const answered=c.status==='accepted'||c.accepted_at!=null||c.duration_seconds>0;
   const durText=c.status==='accepted'
    ?`Đang gọi · ${formatCallClock(c.duration_seconds)}`
    :answered
     ?`${formatCallClock(c.duration_seconds)} (${formatCallMinutes(c.duration_seconds)})`
     :(callShortReasons[c.reason||c.status]||'Không kết nối');
   return `<div class="chat-call-item${answered?'':' is-missed'}"><div><strong>${esc(modeLabel)} · ${esc(whoLabel)}</strong><small>${esc(when(c.created))}</small></div><span class="chat-call-duration">${esc(durText)}</span></div>`;
  }).join('');
 }catch(_){/* Do not interrupt chat messaging on transient call-history errors. */}
}
function updateCallButtons(){
 for(const id of ['call-audio','call-video'])$(id).disabled=!chatSession||Boolean(callSession);
}
function releaseCall(state){
 clearTimeout(state.deadline);clearTimeout(state.disconnectTimer);
 state.local?.getTracks().forEach(track=>track.stop());
 if(state.pc){state.pc.onconnectionstatechange=null;state.pc.oniceconnectionstatechange=null;state.pc.onicecandidate=null;state.pc.close();}
 for(const id of ['call-local','call-remote','call-remote-audio']){if($(id))$(id).srcObject=null;}
}
function finishCall(state,message,finalDuration=null){
 if(callSession!==state)return;
 const hasStarted=finalDuration!=null?Boolean(state.accepted_at||state.timerOriginMs!=null||finalDuration>0):Boolean(state.accepted_at||state.timerOriginMs!=null);
 const sec=finalDuration!=null?finalDuration:currentCallSeconds(state);
 releaseCall(state);callSession=null;
 $('call-panel').dataset.lastCallId=state.id||'';
 applyFinishedCallSummary(message,sec,hasStarted);
 $('call-accept').hidden=true;$('call-decline').hidden=true;
 $('call-controls').hidden=true;$('call-media').hidden=true;$('call-close').hidden=false;$('call-play').hidden=true;
 updateCallButtons();
 if(state.profile_id&&chatSession?.pid===state.profile_id)refreshCallHistory(state.profile_id);
}
function resetCalls(){
 if(callSession)releaseCall(callSession);
 callSession=null;delete $('call-panel').dataset.lastCallId;
 if($('call-timer')){$('call-timer').hidden=true;$('call-timer').textContent='00:00';}
 $('call-panel').hidden=true;updateCallButtons();
}
function displayCall(state){
 delete $('call-panel').dataset.lastCallId;
 if($('call-timer')){$('call-timer').hidden=true;$('call-timer').textContent='00:00';}
 $('call-panel').hidden=false;$('call-close').hidden=true;$('call-play').hidden=true;
 $('call-title').textContent=state.mode==='video'?'Cuộc gọi video':'Cuộc gọi thoại';
 $('call-peer').textContent=(state.peer_name||'Đang chuẩn bị cuộc gọi')+' · CV-'+state.profile_id.slice(0,8).toUpperCase();
 $('call-status').textContent=state.incoming?'Có cuộc gọi đến':'Đang xin quyền sử dụng '+(state.mode==='video'?'camera và micrô…':'micrô…');
 $('call-accept').hidden=!state.incoming;$('call-accept').disabled=false;
 $('call-decline').hidden=!state.incoming;$('call-controls').hidden=state.incoming;
 $('call-media').hidden=true;$('call-mute').disabled=true;$('call-camera-toggle').disabled=true;
 $('call-camera-toggle').hidden=state.mode!=='video';$('call-mute').textContent='Tắt micrô';$('call-mute').setAttribute('aria-pressed','false');
 $('call-camera-toggle').textContent='Tắt camera';$('call-camera-toggle').setAttribute('aria-pressed','false');
 updateCallButtons();
}
function mediaError(error){
 if(error.name==='NotAllowedError')return 'Chưa được cấp quyền micrô hoặc camera. Hãy cho phép trong trình duyệt rồi gọi lại.';
 if(error.name==='NotFoundError')return 'Không tìm thấy micrô hoặc camera phù hợp. Kiểm tra thiết bị; nếu camera hỏng, bạn có thể chọn Gọi thoại.';
 if(error.name==='NotReadableError')return 'Không mở được thiết bị. Hãy đóng ứng dụng khác đang sử dụng camera hoặc micrô rồi thử lại.';
 return error.message||'Không thiết lập được cuộc gọi. Vui lòng thử lại.';
}
async function captureCallMedia(state){
 if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.RTCPeerConnection)
  throw Error('Cuộc gọi cần trình duyệt hỗ trợ camera, micrô và kết nối HTTPS hoặc localhost.');
 stopCamera();
 state.deadline=setTimeout(()=>{if(callSession===state)endCall('Chưa nhận được quyền sử dụng thiết bị. Bạn có thể gọi lại khi sẵn sàng.');},30000);
 const videoCfg=state.mode==='video'?{width:{ideal:640},height:{ideal:480},facingMode:'user'}:false;
 let media;
 try{
  media=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:videoCfg});
 }catch(err){
  if(!['OverconstrainedError','ConstraintNotSatisfiedError'].includes(err?.name))throw err;
  media=await navigator.mediaDevices.getUserMedia({audio:true,video:state.mode==='video'});
 }
 clearTimeout(state.deadline);
 if(callSession!==state){media.getTracks().forEach(track=>track.stop());return false;}
 state.local=media;$('call-local').srcObject=media;
 $('call-media').hidden=state.mode!=='video';$('call-mute').disabled=false;$('call-camera-toggle').disabled=false;
 return true;
}
async function startCall(mode){
 if(callSession||!chatSession)return;
 const state={profile_id:chatSession.pid,actor:me.id,mode,incoming:false,device:randomUUID(),status:'preparing',lastId:0,signals:Promise.resolve(),pendingIce:[]};
 callSession=state;displayCall(state);
 try{
  // Check latest thread assignment before asking for device permissions.
  if(me.role==='customer'){
   await refreshChats().catch(()=>{});
   if(callSession!==state)return;
   const thread=chatThreads.find(t=>t.profile_id===state.profile_id);
   if(!thread?.staff_id)throw Error('Chưa có nhân viên tiếp nhận hỗ trợ hồ sơ này. Vui lòng gửi hồ sơ hoặc chờ nhân viên bấm “Tiếp nhận hỗ trợ” trước khi gọi.');
  }
  if(!await captureCallMedia(state))return;
  const data=await api(`/api/profiles/${state.profile_id}/calls`,{mode,device:state.device});
  if(callSession!==state){await api(`/api/calls/${data.id}/action`,{device:state.device,action:'end'});return;}
  Object.assign(state,data);state.deadline=setTimeout(()=>endCall('Không có người trả lời.'),46000);
  $('call-peer').textContent=data.peer_name+' · CV-'+state.profile_id.slice(0,8).toUpperCase();
  $('call-status').textContent='Đang gọi… Chờ người nhận trả lời.';
 }catch(error){if(callSession===state)await endCall(mediaError(error));}
}
async function acceptCall(){
 const state=callSession;if(!state||!state.incoming||state.accepting)return;
 state.accepting=true;$('call-accept').disabled=true;$('call-status').textContent='Đang mở '+(state.mode==='video'?'camera và micrô…':'micrô…');
 try{
  if(!await captureCallMedia(state))return;
  const data=await api(`/api/calls/${state.id}/action`,{device:state.device,action:'accept'});
  if(callSession!==state)return;
  Object.assign(state,data);clearTimeout(state.deadline);
  ensureCallTimerOrigin(state,data.duration_seconds);syncCallTimerUI();
  $('call-accept').hidden=true;$('call-decline').hidden=true;$('call-controls').hidden=false;
  $('call-status').textContent='Đang kết nối…';await preparePeer(state);
 }catch(error){if(callSession===state)await endCall(mediaError(error));}
 finally{state.accepting=false;}
}
async function endCall(message='Cuộc gọi đã kết thúc.'){
 const state=callSession;if(!state)return;
 const cid=state.id,pid=state.profile_id,device=state.device;
 finishCall(state,message);
 if(cid){
  try{
   const data=await api(`/api/calls/${cid}/action`,{device,action:'end'});
   if(!callSession&&$('call-panel').dataset.lastCallId===cid&&data.accepted_at!=null){
    applyFinishedCallSummary(message,data.duration_seconds,true);
   }
   if(pid&&chatSession?.pid===pid)refreshCallHistory(pid);
  }catch(error){/* Server leases also close abandoned calls. */}
 }
}
function sendSignal(state,kind,payload){
 const body={device:state.device,nonce:randomUUID(),kind,payload};
 state.signals=state.signals.then(async()=>{
  if(callSession!==state)return;
  try{await api(`/api/calls/${state.id}/signals`,body);}
  catch(error){if(error.status||callSession!==state)throw error;await api(`/api/calls/${state.id}/signals`,body);}
 });
 // Event-driven ICE failures must be handled even when nobody awaits the queue.
 state.signals.catch(error=>{if(callSession===state)endCall('Không gửi được tín hiệu kết nối. '+mediaError(error));});
 return state.signals;
}
async function preparePeer(state){
 if(state.pc)return;
 if(state.preparingPeer)return state.preparingPeer;
 state.preparingPeer=(async()=>{
  const config=await api('/api/calls/config');if(callSession!==state)return;
  const pc=new RTCPeerConnection(config);state.pc=pc;
  state.remote=new MediaStream();$('call-remote').srcObject=state.remote;if($('call-remote-audio'))$('call-remote-audio').srcObject=state.remote;
  pc.ontrack=event=>{
   if(callSession!==state)return;
   state.remote.addTrack(event.track);
   const audioEl=$('call-remote-audio');
   const player=(state.mode==='audio'&&audioEl)?audioEl:$('call-remote');
   player.play().catch(()=>{if(callSession===state)$('call-play').hidden=false;});
  };
  pc.onicecandidate=event=>{if(event.candidate&&callSession===state)sendSignal(state,'candidate',event.candidate.toJSON());};
  const handleState=()=>{
   if(callSession!==state)return;
   const conn=pc.connectionState||'',ice=pc.iceConnectionState||'';
   if(conn==='connected'||ice==='connected'||ice==='completed'){
    clearTimeout(state.deadline);clearTimeout(state.disconnectTimer);
    state.connected=true;ensureCallTimerOrigin(state,state.duration_seconds);syncCallTimerUI();
   }else if(conn==='failed'||ice==='failed')endCall('Không kết nối được cuộc gọi. Kiểm tra mạng rồi thử lại.');
   else if(conn==='disconnected'||ice==='disconnected'){
    state.connected=false;$('call-status').textContent='Kết nối bị gián đoạn…';clearTimeout(state.disconnectTimer);
    state.disconnectTimer=setTimeout(()=>{if(callSession===state)endCall('Cuộc gọi kết thúc do mất kết nối.');},12000);
   }
  };
  pc.onconnectionstatechange=handleState;pc.oniceconnectionstatechange=handleState;
  for(const track of state.local.getTracks())pc.addTrack(track,state.local);
  clearTimeout(state.deadline);state.deadline=setTimeout(()=>{if(callSession===state)endCall('Không thiết lập được kết nối. Kiểm tra mạng rồi gọi lại.');},30000);
  if(!state.incoming){await pc.setLocalDescription(await pc.createOffer());if(callSession===state)await sendSignal(state,'offer',pc.localDescription.toJSON());}
 })();
 return state.preparingPeer;
}
async function consumeSignal(state,signal){
 const pc=state.pc;
 if(signal.kind==='candidate'){
  if(pc.remoteDescription){try{await pc.addIceCandidate(signal.payload);}catch(_){}}
  else state.pendingIce.push(signal.payload);
 }else{
  await pc.setRemoteDescription(signal.payload);
  for(const candidate of state.pendingIce){try{await pc.addIceCandidate(candidate);}catch(_){}}
  state.pendingIce=[];
  if(signal.kind==='offer'){
   await pc.setLocalDescription(await pc.createAnswer());
   if(callSession===state)await sendSignal(state,'answer',pc.localDescription.toJSON());
  }
 }
}
async function pollCall(){
 const state=callSession;if(!me||!state?.id||state.polling||state.accepting)return;
 state.polling=true;
 try{
  const data=await api(`/api/calls/${state.id}?device=${encodeURIComponent(state.device)}&after=${state.lastId}`);
  if(callSession!==state)return;
  if(data.accepted_at!=null)state.accepted_at=data.accepted_at;
  if(data.status==='ended'){finishCall(state,callEndLabels[data.reason]||'Cuộc gọi đã kết thúc.',data.duration_seconds);return;}
  state.status=data.status;
  if(!state.incoming||state.status==='accepted'){
   if(!state.heartbeat||Date.now()-state.heartbeat>8000){await api(`/api/calls/${state.id}/action`,{device:state.device,action:'heartbeat'});state.heartbeat=Date.now();}
  }
  if(callSession!==state)return;
  if(state.status==='accepted'){
   if(!state.local){finishCall(state,'Cuộc gọi đã được nhận ở cửa sổ khác.');return;}
   ensureCallTimerOrigin(state,data.duration_seconds);syncCallTimerUI();
   if(!state.pc)$('call-status').textContent='Đang kết nối…';
   await preparePeer(state);
   for(const signal of data.signals){if(callSession!==state)return;await consumeSignal(state,signal);state.lastId=signal.id;}
  }
  state.failedSince=null;
 }catch(error){
  if(callSession!==state)return;
  if([401,403,404,409].includes(error.status)){finishCall(state,error.status===409?'Cuộc gọi đã được nhận ở cửa sổ khác.':'Cuộc gọi không còn khả dụng.');return;}
  state.failedSince=state.failedSince||Date.now();$('call-status').textContent='Kết nối bị gián đoạn. Đang thử lại…';
  if(Date.now()-state.failedSince>20000)await endCall('Cuộc gọi kết thúc do mất kết nối.');
 }finally{state.polling=false;}
}
async function pollCallInbox(){
 if(!me||callSession||callInboxBusy)return;
 callInboxBusy=true;const actor=me.id;
 try{
  const data=await api('/api/calls');if(me?.id!==actor||callSession)return;
  const incoming=data.calls.find(c=>c.incoming&&c.status==='ringing');
  if(incoming){
   const state={...incoming,actor,device:randomUUID(),lastId:0,signals:Promise.resolve(),pendingIce:[]};
   callSession=state;displayCall(state);$('call-accept').focus({preventScroll:true});
  }
 }catch(error){/* A background poll retries without interrupting the profile form. */}
 finally{callInboxBusy=false;}
}
function initCalls(){
 $('call-audio').onclick=()=>startCall('audio');$('call-video').onclick=()=>startCall('video');
 $('call-accept').onclick=acceptCall;$('call-decline').onclick=()=>endCall('Bạn đã từ chối cuộc gọi.');
 $('call-end').onclick=()=>endCall();$('call-close').onclick=()=>{$('call-panel').hidden=true;};
 $('call-mute').onclick=()=>{
  const tracks=callSession?.local?.getAudioTracks()||[];if(!tracks.length)return;
  const enabled=!tracks[0].enabled;tracks.forEach(track=>track.enabled=enabled);
  $('call-mute').textContent=enabled?'Tắt micrô':'Bật micrô';$('call-mute').setAttribute('aria-pressed',String(!enabled));
 };
 $('call-camera-toggle').onclick=()=>{
  const tracks=callSession?.local?.getVideoTracks()||[];if(!tracks.length)return;
  const enabled=!tracks[0].enabled;tracks.forEach(track=>track.enabled=enabled);
  $('call-camera-toggle').textContent=enabled?'Tắt camera':'Bật camera';$('call-camera-toggle').setAttribute('aria-pressed',String(!enabled));
 };
 $('call-play').onclick=()=>{const audioEl=$('call-remote-audio');const player=(callSession?.mode==='audio'&&audioEl)?audioEl:$('call-remote');player.play().then(()=>{$('call-play').hidden=true;}).catch(()=>{});};
 window.addEventListener('pagehide',()=>{
  const state=callSession;if(!state)return;releaseCall(state);
  if(state.id)fetch(`/api/calls/${state.id}/action`,{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json','X-CSRF-Token':me?.csrf||''},body:JSON.stringify({device:state.device,action:'end'})}).catch(()=>{});
 });
 setInterval(()=>{syncCallTimerUI();pollCall();pollCallInbox();},1000);
 updateCallButtons();
}
