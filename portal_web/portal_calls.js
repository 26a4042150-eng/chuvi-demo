'use strict';
let callSession=null,callInboxBusy=false;
const callEndLabels={no_answer:'Không có người trả lời.',declined:'Cuộc gọi đã bị từ chối.',cancelled:'Cuộc gọi đã được hủy.',hangup:'Cuộc gọi đã kết thúc.',disconnected:'Cuộc gọi kết thúc do mất kết nối.',access_changed:'Cuộc gọi kết thúc vì người phụ trách hồ sơ đã thay đổi.'};
function updateCallButtons(){
 for(const id of ['call-audio','call-video'])$(id).disabled=!chatSession||Boolean(callSession);
}
function releaseCall(state){
 clearTimeout(state.deadline);clearTimeout(state.disconnectTimer);
 state.local?.getTracks().forEach(track=>track.stop());
 if(state.pc){state.pc.onconnectionstatechange=null;state.pc.onicecandidate=null;state.pc.close();}
 for(const id of ['call-local','call-remote']){$(id).srcObject=null;}
}
function finishCall(state,message){
 if(callSession!==state)return;
 releaseCall(state);callSession=null;
 $('call-status').textContent=message;$('call-accept').hidden=true;$('call-decline').hidden=true;
 $('call-controls').hidden=true;$('call-media').hidden=true;$('call-close').hidden=false;$('call-play').hidden=true;
 updateCallButtons();
}
function resetCalls(){
 if(callSession)releaseCall(callSession);
 callSession=null;$('call-panel').hidden=true;updateCallButtons();
}
function displayCall(state){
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
 const media=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:state.mode==='video'?{width:{ideal:640},height:{ideal:480},facingMode:'user'}:false});
 clearTimeout(state.deadline);
 if(callSession!==state){media.getTracks().forEach(track=>track.stop());return false;}
 state.local=media;$('call-local').srcObject=media;
 $('call-media').hidden=state.mode!=='video';$('call-mute').disabled=false;$('call-camera-toggle').disabled=false;
 return true;
}
async function startCall(mode){
 if(callSession||!chatSession)return;
 const state={profile_id:chatSession.pid,actor:me.id,mode,incoming:false,device:crypto.randomUUID(),status:'preparing',lastId:0,signals:Promise.resolve(),pendingIce:[]};
 callSession=state;displayCall(state);
 try{
  // Check availability before asking for access to devices.
  const thread=chatThreads.find(t=>t.profile_id===state.profile_id);
  if(me.role==='customer'&&!thread?.staff_id)throw Error('Vui lòng chờ nhân viên tiếp nhận hỗ trợ trước khi gọi.');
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
  $('call-accept').hidden=true;$('call-decline').hidden=true;$('call-controls').hidden=false;
  $('call-status').textContent='Đang kết nối…';await preparePeer(state);
 }catch(error){if(callSession===state)await endCall(mediaError(error));}
 finally{state.accepting=false;}
}
async function endCall(message='Cuộc gọi đã kết thúc.'){
 const state=callSession;if(!state)return;
 finishCall(state,message);
 if(state.id){try{await api(`/api/calls/${state.id}/action`,{device:state.device,action:'end'});}catch(error){/* Server leases also close abandoned calls. */}}
}
function sendSignal(state,kind,payload){
 const body={device:state.device,nonce:crypto.randomUUID(),kind,payload};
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
  state.remote=new MediaStream();$('call-remote').srcObject=state.remote;
  pc.ontrack=event=>{
   if(callSession!==state)return;
   state.remote.addTrack(event.track);
   $('call-remote').play().catch(()=>{if(callSession===state)$('call-play').hidden=false;});
  };
  pc.onicecandidate=event=>{if(event.candidate&&callSession===state)sendSignal(state,'candidate',event.candidate.toJSON());};
  pc.onconnectionstatechange=()=>{
   if(callSession!==state)return;
   if(pc.connectionState==='connected'){
    clearTimeout(state.deadline);clearTimeout(state.disconnectTimer);$('call-status').textContent='Đang trao đổi';
   }else if(pc.connectionState==='failed')endCall('Không kết nối được cuộc gọi. Kiểm tra mạng rồi thử lại.');
   else if(pc.connectionState==='disconnected'){
    $('call-status').textContent='Kết nối bị gián đoạn…';clearTimeout(state.disconnectTimer);
    state.disconnectTimer=setTimeout(()=>{if(callSession===state)endCall('Cuộc gọi kết thúc do mất kết nối.');},12000);
   }
  };
  for(const track of state.local.getTracks())pc.addTrack(track,state.local);
  clearTimeout(state.deadline);state.deadline=setTimeout(()=>{if(callSession===state)endCall('Không thiết lập được kết nối. Kiểm tra mạng rồi gọi lại.');},30000);
  if(!state.incoming){await pc.setLocalDescription(await pc.createOffer());if(callSession===state)await sendSignal(state,'offer',pc.localDescription.toJSON());}
 })();
 return state.preparingPeer;
}
async function consumeSignal(state,signal){
 const pc=state.pc;
 if(signal.kind==='candidate'){
  if(pc.remoteDescription)await pc.addIceCandidate(signal.payload);else state.pendingIce.push(signal.payload);
 }else{
  await pc.setRemoteDescription(signal.payload);
  for(const candidate of state.pendingIce)await pc.addIceCandidate(candidate);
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
  if(data.status==='ended'){finishCall(state,callEndLabels[data.reason]||'Cuộc gọi đã kết thúc.');return;}
  state.status=data.status;
  if(!state.incoming||state.status==='accepted'){
   if(!state.heartbeat||Date.now()-state.heartbeat>8000){await api(`/api/calls/${state.id}/action`,{device:state.device,action:'heartbeat'});state.heartbeat=Date.now();}
  }
  if(callSession!==state)return;
  if(state.status==='accepted'){
   if(!state.local){finishCall(state,'Cuộc gọi đã được nhận ở cửa sổ khác.');return;}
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
   const state={...incoming,actor,device:crypto.randomUUID(),lastId:0,signals:Promise.resolve(),pendingIce:[]};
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
 $('call-play').onclick=()=>{$('call-remote').play().then(()=>{$('call-play').hidden=true;}).catch(()=>{});};
 window.addEventListener('pagehide',()=>{
  const state=callSession;if(!state)return;releaseCall(state);
  if(state.id)fetch(`/api/calls/${state.id}/action`,{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json','X-CSRF-Token':me?.csrf||''},body:JSON.stringify({device:state.device,action:'end'})}).catch(()=>{});
 });
 setInterval(()=>{pollCall();pollCallInbox();},1000);
 updateCallButtons();
}
