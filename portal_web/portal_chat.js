'use strict';
let chatSession=null,chatGeneration=0,chatInboxSequence=0,chatInboxSignature='',chatThreads=[],chatHelpSequence=0;
const chatDrafts=new Map();
// Curated product guidance, separate from messages sent by customers or staff.
const chatHelpTopics={
 consent:{title:'Xác nhận thông tin',items:[
  ['Tôi cần chuẩn bị những gì?','Chuẩn bị ảnh rõ nét của hai mặt căn cước của chính bạn và thiết bị có camera. Bạn sẽ đối chiếu thông tin giấy tờ, chụp chân dung và trả lời các câu hỏi trước khi gửi hồ sơ.'],
  ['Vì sao nút Tiếp tục bị mờ?','Bạn cần đọc nội dung và tích ô đồng ý xử lý thông tin. Sau khi tích, nút Tiếp tục sẽ sáng. Nếu chưa đồng ý, bạn có thể quay lại.'],
  ['Tôi có thể làm tiếp vào lúc khác không?','Khi rời trang, chọn Lưu nháp để giữ hồ sơ. Sau đó mở Hồ sơ của tôi và chọn Tiếp tục hồ sơ. Ảnh mới chọn nhưng chưa xử lý cần chọn lại.'],
  ['Tôi không muốn tiếp tục hồ sơ này','Chọn Lưu nháp / Hủy hồ sơ, rồi chọn Hủy hồ sơ. Thao tác này xóa bản nháp và ảnh đã tải lên; hãy chọn Lưu nháp nếu bạn muốn làm tiếp sau.']
 ]},
 documents:{title:'Giấy tờ và đọc thông tin',items:[
  ['Không đọc được thông tin giấy tờ','Chọn ảnh JPG hoặc PNG, tối đa 8 MB mỗi ảnh. Chụp đủ bốn góc, chữ rõ, không lóa và không bị che. Tải đúng hai mặt căn cước, rồi bấm Tiếp tục để đọc lại. Nếu vẫn lỗi, gửi nội dung thông báo cho nhân viên.'],
  ['Họ tên hoặc số định danh bị đọc sai','Đối chiếu kết quả với giấy tờ gốc và chưa tích xác nhận nếu thông tin chưa đúng. Chọn lại hoặc kéo ảnh rõ nét vào khung cần thay, rồi bấm Tiếp tục để đọc lại. Bạn có thể bấm × để bỏ ảnh; mặt còn lại đã lưu được giữ nguyên. Nếu lỗi lặp lại, liên hệ nhân viên để được hỗ trợ.'],
  ['Ảnh bị xoay hoặc mất một góc','Hệ thống có hỗ trợ căn chỉnh ảnh. Nếu ảnh kết quả vẫn bị cắt mất chữ hoặc sai chiều, hãy chọn lại ảnh chụp thẳng, có đủ bốn góc và một khoảng nền nhỏ quanh thẻ. Không dùng ảnh đã cắt mất thông tin.'],
  ['Đã tải ảnh nhưng chưa chuyển tiếp được','Cần chọn đủ mặt trước và mặt sau, sau đó bấm Tiếp tục để đọc thông tin. Chờ xử lý hoàn tất, kiểm tra kết quả và tích ô xác nhận trước khi tiếp tục. Lần đầu có thể cần thêm thời gian nạp mô hình.']
 ]},
 portrait:{title:'Ảnh chân dung',items:[
  ['Không mở được camera','Kiểm tra thiết bị có camera, cho phép trình duyệt dùng camera và đóng ứng dụng đang chiếm camera. Sau đó bấm Mở camera lần nữa. Nếu máy báo không tìm thấy thiết bị, hãy dùng thiết bị có camera hoặc liên hệ nhân viên.'],
  ['Tôi cần chụp chân dung như thế nào?','Nhìn thẳng vào camera, giữ khuôn mặt trong khung và đủ ánh sáng. Chỉ có một người trong ảnh, không che mặt. Bấm Chụp ảnh; hệ thống sẽ tự so khớp và hiển thị kết quả tại đây.'],
  ['Kết quả báo khuôn mặt chưa khớp','Kiểm tra giấy tờ có thuộc về chính bạn và ảnh mặt trước có rõ khuôn mặt không. Chụp lại chân dung rõ nét, chính diện. Ảnh căn cước mẫu có nhân vật minh họa không dùng để đối chiếu với khuôn mặt thật của bạn.'],
  ['Đã chụp nhưng chưa thấy kết quả','Chờ quá trình đối chiếu hoàn tất tại bước này. Nếu có thông báo lỗi, thử chụp lại hoặc gửi thông báo đó cho nhân viên. Khi kết quả đạt điều kiện, bạn tự bấm Tiếp tục; hệ thống không tự chuyển bước.']
 ]},
 risk:{title:'Cảnh báo an toàn',items:[
  ['Vì sao cần xác nhận đã đọc lưu ý?','Phần lưu ý giúp bạn nhận biết các tình huống có thể làm mất quyền kiểm soát tài khoản. Đọc nội dung, tích Tôi đã đọc và hiểu các lưu ý an toàn trên, rồi bấm Tiếp tục để mở bộ câu hỏi.'],
  ['Tôi nên chọn Có hay Không?','Chọn theo hoàn cảnh thực tế của bạn. Nếu chưa rõ một câu, hãy mô tả điều bạn đang được yêu cầu làm cho nhân viên hỗ trợ. Không chọn câu trả lời chỉ để giảm mức cảnh báo.'],
  ['Các ô mô tả có bắt buộc không?','Các ô thông tin bổ sung không bắt buộc và chỉ xuất hiện theo câu trả lời của bạn. Mỗi ô tối đa 500 ký tự. Không nhập mật khẩu, mã OTP hoặc thông tin tài khoản ngân hàng.'],
  ['Tôi đã trả lời nhưng chưa tiếp tục được','Kiểm tra đã chọn Có hoặc Không cho đủ 7 câu hỏi. Khi bấm Tiếp tục, câu còn thiếu sẽ được đánh dấu đỏ và đưa con trỏ tới. Bạn có thể theo dõi số câu đã trả lời phía trên.']
 ]},
 review:{title:'Kiểm tra và gửi hồ sơ',items:[
  ['Vì sao chưa bấm Gửi hồ sơ được?','Cần hoàn tất đối chiếu giấy tờ, đạt điều kiện so khớp khuôn mặt và trả lời bộ câu hỏi. Đọc cảnh báo, rồi tích ô xác nhận trước khi gửi. Hồ sơ kiểm thử bỏ qua camera chưa được gửi nếu chưa hoàn tất đối chiếu.'],
  ['Cảnh báo cao có nghĩa là bị từ chối không?','Mức cảnh báo phản ánh các dấu hiệu từ câu trả lời, không phải kết luận gian lận hay quyết định mở tài khoản. Đọc kỹ lý do và khuyến nghị; bạn có thể trao đổi với nhân viên trước khi quyết định tiếp tục.'],
  ['Làm sao biết nhân viên đã nhận hồ sơ?','Sau khi gửi thành công, hồ sơ chuyển sang Đã gửi và xuất hiện trong hàng đợi nhân viên. Khi nhân viên nhận xử lý, trạng thái đổi sang Đang xem xét. Bạn có thể theo dõi trong danh sách hồ sơ và thông báo.'],
  ['Chat với nhân viên có tự gửi hồ sơ không?','Không. Chat dùng để trao đổi và hỗ trợ. Bạn vẫn cần kiểm tra thông tin, xác nhận đã đọc cảnh báo và bấm Gửi hồ sơ để gửi bản chính thức cho nhân viên xem xét.']
 ]},
 tracking:{title:'Theo dõi hồ sơ',items:[
  ['Hồ sơ đã gửi đang ở đâu?','Mở Hồ sơ của tôi để xem trạng thái. Đã gửi nghĩa là hồ sơ đang chờ tiếp nhận; Đang xem xét nghĩa là nhân viên đã nhận xử lý. Danh sách và thông báo tự cập nhật khi trang đang mở.'],
  ['Nhân viên yêu cầu bổ sung thì làm gì?','Mở hồ sơ có trạng thái Cần bổ sung, đọc yêu cầu của nhân viên và cập nhật phần được yêu cầu. Sau đó kiểm tra lại thông tin, xác nhận cảnh báo và gửi lại hồ sơ.'],
  ['Tôi đã nhắn nhưng chưa có phản hồi','Tin nhắn được lưu trong cuộc trò chuyện. Khi nhân viên tiếp nhận hoặc trả lời, nội dung sẽ tự cập nhật. Hướng dẫn tự động này không có nghĩa là nhân viên đang trực; bạn có thể để lại mô tả cụ thể để được hỗ trợ.'],
  ['Tôi muốn xem lại tin nhắn cũ','Bấm icon liên hệ, chọn đúng hồ sơ và cuộn lên trong phần trò chuyện. Tin nhắn đã gửi vẫn được giữ sau khi tải lại trang. Nếu xóa hồ sơ, cuộc trò chuyện liên quan cũng bị xóa.']
 ]},
 general:{title:'Hỗ trợ hồ sơ',items:[
  ['Tôi có thể nhờ nhân viên hỗ trợ việc gì?','Bạn có thể hỏi về ảnh giấy tờ, kết quả đọc thông tin, camera, câu hỏi cảnh báo hoặc việc gửi hồ sơ. Mô tả bước đang thực hiện và thông báo lỗi; không gửi mật khẩu hoặc mã OTP.'],
  ['Tôi cần chọn hồ sơ nào để trao đổi?','Chọn hồ sơ bạn đang gặp vấn đề. Mỗi hồ sơ có cuộc trò chuyện riêng để nhân viên theo dõi đúng nội dung và quá trình xử lý.'],
  ['Tin nhắn chưa gửi được thì làm gì?','Kiểm tra kết nối và thông báo trong khung chat. Nội dung sẽ được giữ nếu gửi lỗi; bấm Gửi để thử lại. Việc chọn câu hỏi gợi ý chỉ hiển thị hướng dẫn tự động, không tự gửi câu hỏi cho nhân viên.']
 ]}
};
function renderHelpAnswer(question,answerText,topicLabel,{confidence=null,facts=[],loading=false}={}){
 const box=$('chat-help-answer'),state=chatSession,section=$('chat-help');
 box.hidden=false;
 const meta=confidence==null?'':`<span class="chat-ai-meta">AI · Khớp ${Math.round(confidence*100)}%</span>`;
 const factsHtml=facts.length?`<div class="chat-ai-facts">${facts.map(f=>`<span>${esc(f)}</span>`).join('')}</div>`:'';
 box.innerHTML=`<span class="chat-auto-label">Hướng dẫn tự động</span>${meta}<h3 tabindex="-1">${esc(question)}</h3>${factsHtml}<p>${esc(answerText)}</p>${loading?'':`<button type="button" id="chat-help-forward">Hỏi nhân viên về vấn đề này</button><small>Điền câu hỏi vào ô tin nhắn; bạn bấm Gửi khi sẵn sàng.</small>`}`;
 box.querySelector('h3').focus({preventScroll:true});box.scrollIntoView({block:'nearest'});
 const forward=$('chat-help-forward');
 if(forward)forward.onclick=()=>{
  const input=$('chat-input'),text=`[${topicLabel}] ${question}`;
  if(!input.value.includes(text)){
   const next=(input.value.trim()?input.value.trim()+'\n':'')+text;
   if(next.length>input.maxLength){$('chat-error').textContent='Tin nhắn đang nhập quá dài để thêm câu hỏi. Vui lòng rút gọn trước.';input.focus();return;}
   input.value=next;
  }
  clearFieldError(input);section.open=false;input.focus({preventScroll:true});
 };
 return box;
}
async function askSupportAssistant(question,topicTitle,fallbackAnswer=''){
 const state=chatSession;if(!state)return;
 const seq=++chatHelpSequence,pid=state.pid,actor=state.actor;
 renderHelpAnswer(question,'Đang phân tích dữ liệu hồ sơ hiện tại…',topicTitle,{loading:true});
 try{
  const result=await api(`/api/profiles/${pid}/assistant`,{question});
  if(seq!==chatHelpSequence||chatSession!==state||me?.id!==actor)return;
  renderHelpAnswer(question,result.answer||fallbackAnswer,result.topic||topicTitle,{confidence:result.confidence,facts:result.facts||[]});
 }catch(_){
  if(seq!==chatHelpSequence||chatSession!==state||me?.id!==actor)return;
  renderHelpAnswer(question,fallbackAnswer||'Chưa thể phân tích tự động. Bạn có thể gửi câu hỏi trực tiếp cho nhân viên bên dưới.',topicTitle);
 }
}
function closeHelpAnswer(){
 chatHelpSequence++;
 const box=$('chat-help-answer');
 box.hidden=true;box.replaceChildren();delete box.dataset.activeQuestion;
 $('chat-help-questions').querySelectorAll('button').forEach(b=>{b.classList.remove('is-active');b.setAttribute('aria-expanded','false');});
}
function syncChatHelp(force=false){
 const state=chatSession,section=$('chat-help');
 if(!state||me?.role!=='customer'){section.hidden=true;return;}
 if(current?.id===state.pid)state.helpProfile={status:current.status,draft:{step:current.draft?.step}};
 const profile=state.helpProfile;
 const key=profile?(!['draft','needs_info'].includes(profile.status)?'tracking':profile.status==='needs_info'?'tracking':({0:'consent',1:'documents',2:'documents',3:'portrait',4:'risk',5:'review'}[profile.draft?.step]||'general')):'general';
 section.hidden=false;if(!force&&state.helpKey===key)return;state.helpKey=key;
 const topic=chatHelpTopics[key];$('chat-help-title').textContent='Gợi ý hỗ trợ · '+topic.title;
 closeHelpAnswer();
 $('chat-help-questions').innerHTML=topic.items.map(([question],i)=>`<button type="button" data-help-question="${i}" aria-expanded="false">${esc(question)}</button>`).join('');
 $('chat-help-questions').querySelectorAll('button').forEach(button=>button.onclick=()=>{
  const idx=button.dataset.helpQuestion,box=$('chat-help-answer');
  if(!box.hidden&&box.dataset.activeQuestion===idx){closeHelpAnswer();return;}
  closeHelpAnswer();
  box.dataset.activeQuestion=idx;
  button.classList.add('is-active');button.setAttribute('aria-expanded','true');
  const [question,answer]=topic.items[Number(idx)];
  askSupportAssistant(question,topic.title,answer);
 });
 section.open=true;
}
function updateChatLauncher(){
 const button=$('chat-launcher');button.hidden=!me||!$('chat-panel').hidden;
 const count=chatThreads.reduce((sum,c)=>sum+c.unread,0),label=me?.role==='staff'?'Trao đổi với khách hàng':'Liên hệ nhân viên';
 button.title=label;button.setAttribute('aria-label',label+(count?`, ${count} tin nhắn chưa đọc`:''));
 button.setAttribute('aria-expanded',String(!$('chat-panel').hidden||!$('chat-menu').hidden));
 $('chat-launcher-unread').hidden=!count;$('chat-launcher-unread').textContent=count>99?'99+':String(count);
 if(!me)$('chat-menu').hidden=true;
 updateCallButtons();
}
function renderChatMenu(){
 const choices=new Map(chatThreads.map(c=>[c.profile_id,{id:c.profile_id,status:c.status,unread:c.unread,action:me.role==='staff'&&!c.staff_id?'claim':null}]));
 for(const p of profileRows)if(!choices.has(p.id)&&(me.role==='customer'||p.assigned_id===me.id))choices.set(p.id,{id:p.id,status:p.status,unread:0,action:'open'});
 $('chat-menu-title').textContent=me.role==='staff'?'Trao đổi với khách hàng':'Liên hệ nhân viên';
 $('chat-menu-items').innerHTML=choices.size?Array.from(choices.values()).map(c=>`<button data-chat-choice="${c.id}"><span>Hồ sơ CV-${esc(c.id.slice(0,8).toUpperCase())}</span><small>${esc(statuses[c.status]||c.status)}${c.unread?' · '+c.unread+' tin mới':''}</small></button>`).join(''):'<p class="muted">'+(me.role==='staff'?'Yêu cầu hỗ trợ sẽ xuất hiện khi khách hàng liên hệ.':'Mở hoặc tạo hồ sơ để bắt đầu trao đổi với nhân viên.')+'</p>';
 $('chat-menu-items').querySelectorAll('button').forEach(button=>button.onclick=()=>safe(async()=>{button.disabled=true;const c=choices.get(button.dataset.chatChoice);try{await openChat(c.id,c.action);}finally{button.disabled=false;}}));
}
 function closeChat(){
  if(chatSession){const key=chatSession.actor+':'+chatSession.pid;const draft=chatDrafts.get(key)||{};chatDrafts.set(key,{...draft,body:$('chat-input').value});}
  chatSession=null;chatGeneration++;chatHelpSequence++;$('chat-panel').hidden=true;$('chat-messages').replaceChildren();$('chat-error').textContent='';$('chat-input').value='';
  $('chat-help').hidden=true;closeHelpAnswer();resetCallHistory();
  updateChatLauncher();
 }
function resetChats(){closeChat();chatDrafts.clear();chatThreads=[];chatInboxSequence++;chatInboxSignature='';$('chat-threads').replaceChildren();$('chat-menu').hidden=true;updateChatLauncher();}
async function refreshChats(){
 if(!me)return;const actor=me.id,sequence=++chatInboxSequence;
 const data=await api('/api/chats');if(me?.id!==actor||sequence!==chatInboxSequence)return;
 chatThreads=data.conversations;updateChatLauncher();
 const signature=actor+JSON.stringify(data);if(signature===chatInboxSignature)return;chatInboxSignature=signature;
 if(!$('chat-menu').hidden)renderChatMenu();
 $('chat-inbox-title').textContent=me.role==='staff'?'Tin nhắn':'Trao đổi với nhân viên';
 $('chat-threads').innerHTML=data.conversations.length?data.conversations.map(c=>`<div class="chat-thread"><div><strong>CV-${esc(c.profile_id.slice(0,8).toUpperCase())}</strong><p>${esc(statuses[c.status]||c.status)} · ${c.staff_id?'Đã có nhân viên hỗ trợ':'Chờ nhân viên tiếp nhận'}${c.unread?` <span class="chat-unread">${c.unread} tin mới</span>`:''}</p></div><button data-chat="${c.profile_id}" data-claim="${me.role==='staff'&&!c.staff_id?'yes':'no'}">${me.role==='staff'&&!c.staff_id?'Tiếp nhận hỗ trợ':'Mở trò chuyện'}</button></div>`).join(''):'<p class="muted">'+(me.role==='staff'?'Chưa có yêu cầu hỗ trợ.':'Chọn “Liên hệ nhân viên” trong hồ sơ khi cần hỗ trợ.')+'</p>';
 $('chat-threads').querySelectorAll('[data-chat]').forEach(button=>button.onclick=()=>safe(async()=>{button.disabled=true;try{await openChat(button.dataset.chat,button.dataset.claim==='yes'?'claim':null);}finally{button.disabled=false;}}));
}
async function openChat(pid,action='open'){
 $('chat-menu').hidden=true;
 if(chatSession?.pid===pid&&chatSession.actor===me?.id){$('chat-input').focus({preventScroll:true});return;}
 closeChat();const generation=chatGeneration,actor=me?.id;if(!actor)return;
 if(action)await api(`/api/profiles/${pid}/chat/${action}`,{});
 if(generation!==chatGeneration||me?.id!==actor)return;
 const state={pid,actor,generation,lastId:0,readId:0,busy:false,sending:false};chatSession=state;
 $('chat-panel').hidden=false;$('chat-title').textContent='Hồ sơ CV-'+pid.slice(0,8).toUpperCase();
 updateChatLauncher();
 $('chat-person').textContent=me.role==='staff'?'Trao đổi với khách hàng':'Liên hệ nhân viên';
 $('chat-connection').textContent='Đang kết nối…';$('chat-messages').innerHTML='<p class="chat-empty">Chưa có tin nhắn. Bạn có thể gửi nội dung cần hỗ trợ tại đây.</p>';
 $('chat-new-messages').hidden=true;$('chat-send').disabled=false;$('chat-input').disabled=false;
 $('chat-input').value=chatDrafts.get(actor+':'+pid)?.body||'';clearFieldError($('chat-input'));
 refreshCallHistory(pid);
 if(me.role==='customer'&&current?.id!==pid){try{state.helpProfile=await api('/api/profiles/'+pid);}catch(error){if(chatSession===state)$('chat-error').textContent=error.message;}}
 if(chatSession!==state)return;syncChatHelp(true);
 await pollChat();if(chatSession===state)(me.role==='customer'?$('chat-help-questions').querySelector('button')||$('chat-input'):$('chat-input')).focus({preventScroll:true});
 await refreshChats();
}
function appendChatMessages(state,messages){
 const log=$('chat-messages'),nearBottom=log.scrollHeight-log.scrollTop-log.clientHeight<75,initial=state.lastId===0;
 for(const message of messages){
  if(message.id<=state.lastId)continue;
  log.querySelector('.chat-empty')?.remove();
  const bubble=document.createElement('article');bubble.className='chat-bubble'+(message.sender_id===me.id?' mine':'')+(message.role==='assistant'?' is-ai':'');
  const who=document.createElement('strong');who.textContent=message.sender_id===me.id?'Bạn':(message.role==='staff'?'Nhân viên · ':'')+message.display_name;
  const body=document.createElement('p');body.textContent=message.body;
  const stamp=document.createElement('time');stamp.dateTime=new Date(message.created*1000).toISOString();stamp.textContent=when(message.created);
  bubble.append(who,body,stamp);log.append(bubble);state.lastId=message.id;
 }
 if(messages.length){if(nearBottom||initial){log.scrollTop=log.scrollHeight;$('chat-new-messages').hidden=true;}else $('chat-new-messages').hidden=false;}
}
async function pollChat(){
 const state=chatSession;if(!state||state.busy||me?.id!==state.actor)return;state.busy=true;
 try{
  let more=true;
  while(more&&chatSession===state){
   const data=await api(`/api/profiles/${state.pid}/chat?after=${state.lastId}`);
   if(chatSession!==state||me?.id!==state.actor)return;
   appendChatMessages(state,data.messages);more=data.has_more;
   if(state.helpProfile)state.helpProfile.status=data.profile_status;syncChatHelp();
   $('chat-person').textContent=me.role==='customer'?(data.staff_name?'Nhân viên hỗ trợ: '+data.staff_name:'Đang chờ nhân viên tiếp nhận'):'Trao đổi với khách hàng · '+(statuses[data.profile_status]||data.profile_status);
  }
  if(chatSession!==state)return;
  $('chat-connection').textContent='Đã kết nối · Tự cập nhật mỗi 2 giây';
  const log=$('chat-messages');
  if(state.lastId>state.readId&&!document.hidden&&log.scrollHeight-log.scrollTop-log.clientHeight<75){await api(`/api/profiles/${state.pid}/chat/read`,{last_id:state.lastId});state.readId=state.lastId;}
  refreshCallHistory(state.pid);
 }catch(error){if(chatSession!==state)return;if(error.status===404){$('chat-error').textContent=error.message;$('chat-input').disabled=true;$('chat-send').disabled=true;chatSession=null;}else $('chat-connection').textContent='Kết nối bị gián đoạn. Đang thử kết nối lại…';}
 finally{state.busy=false;}
}
async function sendChat(event){
 event.preventDefault();const state=chatSession;if(!state||state.sending)return;
 const input=$('chat-input'),body=input.value.trim();if(!body){fieldError(input,'Vui lòng nhập nội dung tin nhắn.');focusField(input);return;}
 const key=state.actor+':'+state.pid,previous=chatDrafts.get(key);
 const pending=previous?.body===body&&previous.client_id?previous:{body,client_id:randomUUID()};chatDrafts.set(key,pending);
 state.sending=true;$('chat-send').disabled=true;$('chat-error').textContent='';
 try{
  await api(`/api/profiles/${state.pid}/chat/messages`,pending);
  if(chatDrafts.get(key)===pending)chatDrafts.delete(key);
  if(chatSession!==state)return;
  if(input.value.trim()===body)input.value='';
  await pollChat();await refreshChats();
 }catch(error){if(chatSession===state)$('chat-error').textContent='Chưa gửi được tin nhắn. Nội dung vẫn được giữ; hãy bấm Gửi để thử lại. '+error.message;}
 finally{state.sending=false;if(chatSession===state){$('chat-send').disabled=false;input.focus({preventScroll:true});}}
}
function initChat(){
 $('chat-close').onclick=()=>{closeChat();$('chat-launcher').focus({preventScroll:true});};$('chat-form').onsubmit=sendChat;
 $('chat-launcher').onclick=()=>safe(async()=>{
  if(current){$('chat-launcher').disabled=true;try{await openChat(current.id);}finally{$('chat-launcher').disabled=false;}return;}
  $('chat-menu').hidden=!$('chat-menu').hidden;if(!$('chat-menu').hidden)renderChatMenu();updateChatLauncher();
 });
 document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!$('chat-menu').hidden){$('chat-menu').hidden=true;updateChatLauncher();$('chat-launcher').focus();}});
 document.addEventListener('click',event=>{if(!event.target.closest('#chat-menu,#chat-launcher')){$('chat-menu').hidden=true;updateChatLauncher();}});
 updateChatLauncher();
 $('chat-input').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();$('chat-form').requestSubmit();}});
 $('chat-new-messages').onclick=()=>{$('chat-messages').scrollTop=$('chat-messages').scrollHeight;$('chat-new-messages').hidden=true;};
 setInterval(()=>{if(me&&!document.hidden)pollChat();},2000);
}
