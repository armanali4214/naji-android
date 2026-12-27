const $ = s => document.querySelector(s);
const state = {token:null,user:null,chats:[],activeChat:null,adminToken:null,wheelNext:0,replyTo:null,chatSocket:null,chatSocketId:null};
const products = [
  ["plus","بسته پلاس","۱ هفته پلاس + ۱۵ نوبی","۵۰٬۰۰۰ تومان"],
  ["normal","بسته عادی","۱۰ نوبی","۱۰٬۰۰۰ تومان"],
  ["special","بسته خاص","۳۰ نوبی","۲۸٬۰۰۰ تومان"],
  ["rare","بسته کمیاب","۶۰ نوبی","۵۵٬۰۰۰ تومان"],
  ["legendary","بسته افسانه‌ای","۱۰۰ نوبی + ۲۴ ساعت پلاس","۹۰٬۰۰۰ تومان"]
];
const themes = [
 ["default","پیش‌فرض","سفید و قرمز",["#fff","#d92f3b"],"رایگان"],
 ["blue","آبی","آبی روشن",["#8fc0f5","#1769c2"],"رایگان"],
 ["purple","بنفش و آبی","بنفش و آبی پررنگ",["#5534c8","#1674d1"],"رایگان"],
 ["blackred","مشکی و قرمز","مشکی و قرمز",["#171717","#d92f3b"],"۲ نوبی"],
 ["yellowred","زرد و قرمز","زرد و قرمز",["#f0c928","#d92f3b"],"۱ نوبی"]
];
function toast(msg){const t=$("#toast");t.textContent=msg;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),2600)}
function mediaSrc(value){
 if(!value)return "";
 try{
  const raw=String(value).trim();
  if(/^https?:\/\//i.test(raw))return raw;
  return new URL(raw.startsWith("/")?raw:`/${raw}`,location.origin).href;
 }catch(_){return ""}
}
async function api(path,opts={}) {
 const headers={"Content-Type":"application/json",...(opts.headers||{})};
 if(state.token) headers["X-Device-Token"]=state.token;
 if(state.adminToken) headers["X-Admin-Token"]=state.adminToken;
 const res=await fetch(path,{...opts,headers});
 const data=await res.json().catch(()=>({}));
 if(!res.ok) throw new Error(data.detail||"خطایی رخ داد.");
 return data;
}
async function boot(){
 const savedToken=localStorage.getItem("naji_device_token");
 state.token=savedToken||null;
 try{
  if(state.token){
   const d=await api("/api/bootstrap");
   applyBootstrap(d);
   return;
  }
 }catch(e){
  // A stale token can remain after the server database is reset or replaced.
  state.token=null;
  localStorage.removeItem("naji_device_token");
 }
 const response=await fetch("/api/device",{method:"POST"});
 const d=await response.json().catch(()=>({}));
 if(!response.ok||!d.token) throw new Error(d.detail||"ساخت شناسه دستگاه ناموفق بود. صفحه را دوباره بارگذاری کن.");
 state.token=d.token;
 localStorage.setItem("naji_device_token",d.token);
 const fresh=await api("/api/bootstrap");
 applyBootstrap(fresh);
}
function applyBootstrap(d){
 state.user=d.user;state.chats=d.chats;state.wheelNext=d.wheel_next||0;
 $("#userId").textContent=state.user.id;$("#nameEdit").innerHTML=`${esc(state.user.name)} <span>✎</span>`;
 $("#avatarText").textContent=state.user.avatar? "":(state.user.name||"ن").slice(0,1);
 if(state.user.avatar) $("#avatarText").innerHTML=`<img src="${esc(mediaSrc(state.user.avatar))}" style="width:100%;height:100%;object-fit:cover;border-radius:50%">`;
 $("#balance").textContent=state.user.nobi.toLocaleString("fa-IR");
 $("#plusTag").classList.toggle("hidden",!state.user.plus);
 let adminTag=document.getElementById("adminTag");if(!adminTag){adminTag=document.createElement("span");adminTag.id="adminTag";adminTag.className="admin-tag hidden";$("#plusTag").after(adminTag)}
 adminTag.classList.toggle("hidden",!state.user.admin);adminTag.textContent="ADMIN";
 document.body.className=`theme-${state.user.theme||"default"}`;
 renderChats();updateWheelTimer();
}
function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function renderChats(){
 const q=$("#chatSearch").value.trim().toLowerCase();
 const list=state.chats.filter(c=>(c.title||"").toLowerCase().includes(q));
 $("#chatList").innerHTML=list.length?list.map(c=>`<div class="chat-item ${state.activeChat===c.id?"selected":""} ${c.kind==="global"?"global-chat-item":""}" data-id="${c.id}">
 <div class="chat-avatar">${c.avatar?`<img src="${esc(mediaSrc(c.avatar))}">`:esc((c.title||"؟").slice(0,1))}</div>
 <div class="chat-meta"><b>${esc(c.title)} ${c.kind==="global"?'<span class="pinned-label">ثابت</span>':""}</b><small>${c.kind==="group"||c.kind==="global"?`${Number(c.member_count||0).toLocaleString("fa-IR")} عضو`:(c.kind==="support"?"پشتیبانی خرید و فروش":c.kind==="management"?"مدیریت گروه":(c.last_message?esc(c.last_message):"گفتگوی خصوصی"))}</small></div>
 <span class="chat-status">${c.kind==="global"?"جهانی":c.kind==="group"?"گروه":"●"}</span></div>`).join(""):`<div class="empty-state">گفتگویی پیدا نشد.</div>`;
 document.querySelectorAll(".chat-item").forEach(el=>el.onclick=()=>openChat(Number(el.dataset.id)));
}
function updateWheelTimer(){
 const tick=()=>{const remain=state.wheelNext-Date.now()/1000;if(remain<=0){$("#wheelTimer").textContent="آماده استفاده";return}
 const h=Math.floor(remain/3600),m=Math.floor(remain%3600/60),s=Math.floor(remain%60);
 $("#wheelTimer").textContent=`${h} ساعت و ${m} دقیقه دیگر`;};
 tick();setInterval(tick,30000);
}
function showModal(html){$("#modalContent").innerHTML=html;$("#modalBackdrop").classList.remove("hidden")}
function closeModal(){$("#modalBackdrop").classList.add("hidden")}
function openStore(){
 showModal(`<h2>فروشگاه ناجی</h2><p>بسته موردنظرت رو انتخاب کن. پس از ثبت سفارش، گفتگوی اختصاصی پشتیبانی ساخته می‌شه.</p><div class="product-list">${products.map(p=>`<button class="product" data-product="${p[0]}"><span><b>${p[1]}</b><small>${p[2]}</small></span><span class="price">${p[3]}</span></button>`).join("")}</div>`);
 document.querySelectorAll("[data-product]").forEach(b=>b.onclick=()=>createOrder(b.dataset.product));
}
async function createOrder(key){try{const d=await api("/api/orders",{method:"POST",body:JSON.stringify({product_key:key})});closeModal();await refresh();await openChat(d.chat_id);toast("سفارش ثبت شد؛ با پشتیبانی هماهنگ کن.")}catch(e){toast(e.message)}}
function openThemes(){
 showModal(`<h2>انتخاب تم</h2><p>تم‌های خریداری‌شده برای همیشه در حساب شما می‌مانند.</p><div class="theme-list">${themes.map(t=>{const owned=(state.user.owned_themes||[]).includes(t[0])||["default","blue","purple"].includes(t[0]);return `<button class="theme-option" data-theme="${t[0]}"><span><b>${t[1]}</b><small>${t[2]} · ${owned?"خریداری‌شده":t[4]}</small></span><span class="swatches"><i style="background:${t[3][0]};border:1px solid #ddd"></i><i style="background:${t[3][1]}"></i></span></button>`}).join("")}</div>`);
 document.querySelectorAll("[data-theme]").forEach(b=>b.onclick=()=>setTheme(b.dataset.theme));
}
async function setTheme(theme){
 const cost=theme==="blackred"?2:theme==="yellowred"?1:0;
 const owned=(state.user.owned_themes||[]).includes(theme);
 if(cost&&!owned&&cost>state.user.nobi){toast("نوبی کافی نیست.");return}
 try{if(cost){await api("/api/themes/purchase",{method:"POST",body:JSON.stringify({theme})});}
  else{await api("/api/profile",{method:"POST",body:JSON.stringify({name:state.user.name,avatar:state.user.avatar,theme})})}
  closeModal();await refresh();toast("تم فعال شد.");
 }catch(e){toast(e.message)}
}
async function refresh(){const d=await api("/api/bootstrap");applyBootstrap(d)}
function closeChatSocket(){
 if(state.chatSocket){try{state.chatSocket.close()}catch(e){}state.chatSocket=null;state.chatSocketId=null;}
}
function connectChatSocket(id){
 closeChatSocket();
 if(!state.token)return;
 const scheme=location.protocol==="https:"?"wss":"ws";
 const socket=new WebSocket(`${scheme}://${location.host}/ws/chats/${id}?token=${encodeURIComponent(state.token)}`);
 state.chatSocket=socket;state.chatSocketId=id;
 socket.onmessage=(event)=>{
  if(state.activeChat!==id||state.chatSocket!==socket)return;
  let packet;try{packet=JSON.parse(event.data)}catch(e){return}
  if(packet.type!=="message"||!packet.message)return;
  appendLiveMessage(packet.message);
 };
 socket.onclose=()=>{if(state.chatSocket===socket){state.chatSocket=null;state.chatSocketId=null;}};
}
function appendLiveMessage(m){
 const box=$("#messages");if(!box||box.querySelector(`[data-message-id="${Number(m.id)}"]`))return;
 const nearBottom=box.scrollHeight-box.scrollTop-box.clientHeight<120;
 const mine=m.sender_id===state.user.id;
 const senderPlus=Number(m.plus_until||0)>(Date.now()/1000);
 const cls=`bubble ${mine?"mine":""} ${m.sender_is_admin?"admin-bubble":senderPlus?"plus-bubble":""} ${m.message_type==="gift"?"gift":m.message_type==="system"?"system":""}`;
 let content=esc(m.body||"");
 if(m.message_type==="image")content=`<div class="media-message"><img src="${esc(mediaSrc(m.body))}" alt="تصویر ارسالی" loading="lazy"></div>`;
 if(m.message_type==="video")content=`<div class="media-message"><video src="${esc(mediaSrc(m.body))}" controls playsinline preload="metadata"></video></div>`;
 if(m.message_type==="audio")content=`<div class="media-message"><button class="mini-btn play-audio" data-audio="${esc(mediaSrc(m.body))}">▶ پخش صدا</button></div>`;
 const row=document.createElement("div");row.className=`message-row ${mine?"mine":""}`;
 row.innerHTML=`<button class="message-avatar" data-profile="${esc(m.sender_id)}" title="نمایش بیو">${m.avatar?`<img src="${esc(mediaSrc(m.avatar))}" onerror="this.remove()">`:esc((m.name||"ن").slice(0,1))}</button><div class="${cls}" data-message-id="${Number(m.id)}" data-sender="${esc(m.sender_id)}">${m.reply_to?`<div class="reply-quote">پاسخ به پیام شماره ${Number(m.reply_to)}</div>`:""}${content}<small class="message-sender">${esc(m.name||"")}</small></div>`;
 box.appendChild(row);
 row.querySelector("[data-profile]")?.addEventListener("click",()=>showUserProfile(m.sender_id));
 row.querySelector(".play-audio")?.addEventListener("click",b=>playAudio(b.currentTarget.dataset.audio,"پیام صوتی"));
 row.querySelector(".bubble")?.addEventListener("click",()=>{
  state.replyTo=Number(m.id);$("#replyPreview")?.remove();
  const preview=document.createElement("div");preview.id="replyPreview";preview.className="reply-preview";
  preview.innerHTML=`پاسخ به ${esc(m.name||"کاربر")}: ${esc((m.body||"").slice(0,90))} <button type="button" id="cancelReply">×</button>`;
  $(".composer")?.before(preview);$("#cancelReply").onclick=()=>{state.replyTo=null;preview.remove()};
 });
 if(nearBottom||mine)box.scrollTop=box.scrollHeight;
}
async function openChat(id){
 closeChatSocket();
 state.activeChat=id;
 const layout=document.querySelector(".chat-layout");layout.classList.add("chat-open");
 const data=await api(`/api/chats/${id}`);
 const c=data.chat;
 $("#conversation").innerHTML=`<div class="conversation-head"><div class="chat-avatar">${c.avatar?`<img src="${esc(mediaSrc(c.avatar))}">`:esc((c.title||"؟").slice(0,1))}</div><div><b>${esc(c.title)} ${c.kind==="global"?'<span class="pinned-label">گفتگوی ثابت</span>':""}</b><small>${c.kind==="group"||c.kind==="global"?`${Number(data.member_count||0).toLocaleString("fa-IR")} عضو`:c.kind==="support"?"پشتیبانی خرید و فروش":c.kind==="management"?"مدیریت گروه":"گفتگوی خصوصی"}</small></div>
 <div class="conversation-tools">${c.kind==="dm"?'<button class="mini-btn" id="giftBtn">ارسال نوبی</button><button class="mini-btn" id="dmOptionsBtn">⋯</button>':""}${c.kind==="group"&&data.is_owner?'<button class="mini-btn" id="groupEditBtn">مدیریت گروه</button>':""}${c.kind==="group"&&!data.is_owner?'<button class="mini-btn" id="leaveGroupBtn">خروج از گروه</button>':""}<button class="mini-btn" id="backChats">بازگشت</button></div></div>
 <div class="messages" id="messages"></div><form class="composer" id="sendForm"><input id="messageInput" autocomplete="off" placeholder="پیامت رو بنویس..."><div class="composer-tools"><button type="button" class="attach-btn" id="attachMedia" title="ارسال عکس، ویدیو یا صدا">＋</button><input id="mediaFile" type="file" accept="image/*,video/mp4,video/webm,audio/*" hidden></div><button class="send-btn">➤</button></form>`;
 $("#messages").innerHTML=data.messages.map(m=>{
  const senderPlus=Number(m.plus_until||0)>(Date.now()/1000);
  const cls=`bubble ${m.sender_id===state.user.id?"mine":""} ${m.sender_is_admin?"admin-bubble":senderPlus?"plus-bubble":""} ${m.message_type==="gift"?"gift":m.message_type==="system"?"system":""}`;
  let content=esc(m.body);
  if(m.message_type==="image") content=`<div class="media-message"><img src="${esc(mediaSrc(m.body))}" alt="تصویر ارسالی" loading="lazy"></div>`;
  if(m.message_type==="video") content=`<div class="media-message"><video src="${esc(mediaSrc(m.body))}" controls playsinline preload="metadata"></video></div>`;
  if(m.message_type==="audio") content=`<div class="media-message"><button class="mini-btn play-audio" data-audio="${esc(mediaSrc(m.body))}">▶ پخش صدا</button></div>`;
  const reply=m.reply_to?data.messages.find(x=>x.id===m.reply_to):null;
  return `<div class="message-row ${m.sender_id===state.user.id?"mine":""}"><button class="message-avatar" data-profile="${esc(m.sender_id)}" title="نمایش بیو">${m.avatar?`<img src="${esc(mediaSrc(m.avatar))}" onerror="this.remove()">`:esc((m.name||"ن").slice(0,1))}</button><div class="${cls}" data-message-id="${m.id}" data-sender="${esc(m.sender_id)}">${reply?`<div class="reply-quote">پاسخ به ${esc(reply.name)}: ${esc(reply.body.slice(0,90))}</div>`:""}${content}${c.kind==="management"&&data.transfer_request_id?`<button class="mini-btn accept-transfer" data-request="${data.transfer_request_id}">تأیید انتقال مالکیت</button>`:""}<small class="message-sender">${esc(m.name||"")}</small></div></div>`;
 }).join("");
 document.querySelectorAll("[data-profile]").forEach(b=>b.onclick=()=>showUserProfile(b.dataset.profile));
 document.querySelectorAll(".accept-transfer").forEach(b=>b.onclick=async(ev)=>{ev.stopPropagation();if(!confirm("مالکیت این گروه به شما منتقل شود؟"))return;try{await api(`/api/group-transfer/${b.dataset.request}/accept`,{method:"POST"});b.remove();toast("انتقال مالکیت تأیید شد.");await refresh()}catch(e){toast(e.message)}});
 document.querySelectorAll(".bubble[data-message-id]").forEach(el=>{
  el.addEventListener("click",()=>{
   const messageId=Number(el.dataset.messageId);
   state.replyTo=messageId;
   const msg=data.messages.find(x=>x.id===messageId);
   $("#replyPreview")?.remove();
   const preview=document.createElement("div");preview.id="replyPreview";preview.className="reply-preview";
   preview.innerHTML=`پاسخ به ${esc(msg?.name||"کاربر")}: ${esc((msg?.body||"").slice(0,90))} <button type="button" id="cancelReply">×</button>`;
   $(".composer").before(preview);
   $("#cancelReply").onclick=()=>{state.replyTo=null;preview.remove()};
  });
 });
 document.querySelectorAll(".play-audio").forEach(b=>b.onclick=()=>playAudio(b.dataset.audio,"پیام صوتی"));
 $("#messages").scrollTop=$("#messages").scrollHeight;
 $("#sendForm").onsubmit=async e=>{e.preventDefault();const input=$("#messageInput"),body=input.value.trim();if(!body)return;try{const sent=await api(`/api/chats/${id}/messages`,{method:"POST",body:JSON.stringify({body,reply_to:state.replyTo})});appendLiveMessage({id:sent.id,sender_id:state.user.id,body,message_type:"text",name:state.user.name,avatar:state.user.avatar,plus_until:state.user.plus_until,sender_is_admin:!!state.user.admin,reply_to:state.replyTo});input.value="";state.replyTo=null;$("#replyPreview")?.remove()}catch(err){toast(err.message)}};
 connectChatSocket(id);
 $("#backChats").onclick=()=>{closeChatSocket();state.activeChat=null;layout.classList.remove("chat-open")};
 $("#attachMedia").onclick=()=>$("#mediaFile").click();
 $("#mediaFile").onchange=async()=>{
   const file=$("#mediaFile").files[0]; if(!file)return;
   try{
     const form=new FormData();form.append("file",file);
     const headers={};if(state.token)headers["X-Device-Token"]=state.token;
     const up=await fetch("/api/upload",{method:"POST",headers,body:form});
     const result=await up.json();if(!up.ok)throw new Error(result.detail||"آپلود انجام نشد.");
     const sent=await api(`/api/chats/${id}/messages`,{method:"POST",body:JSON.stringify({body:result.url,message_type:result.kind})});
     appendLiveMessage({id:sent.id,sender_id:state.user.id,body:result.url,message_type:result.kind,name:state.user.name,avatar:state.user.avatar,plus_until:state.user.plus_until,sender_is_admin:!!state.user.admin});
     toast("رسانه ارسال شد.");
   }catch(err){toast(err.message)}finally{$("#mediaFile").value=""}
 };
 if($("#giftBtn"))$("#giftBtn").onclick=openGift;
 if($("#groupEditBtn"))$("#groupEditBtn").onclick=()=>openGroupManager(c,data);
 if($("#leaveGroupBtn"))$("#leaveGroupBtn").onclick=async()=>{if(!confirm("از این گروه خارج می‌شوی؟"))return;try{await api(`/api/groups/${id}/leave`,{method:"POST"});closeChatSocket();state.activeChat=null;await refresh();layout.classList.remove("chat-open");toast("از گروه خارج شدی.")}catch(e){toast(e.message)}};
 if($("#dmOptionsBtn"))$("#dmOptionsBtn").onclick=()=>openDMOptions(id,c);
 renderChats();
}
function openDMOptions(chatId,chat){
 showModal(`<h2>مدیریت گفتگوی خصوصی</h2><p>گفتگو با ${esc(chat.title||"کاربر")}</p><div class="product-list"><button class="product" id="hideDM"><span><b>حذف گفتگو</b><small>فقط از فهرست شما حذف می‌شود.</small></span></button><button class="product" id="blockDM"><span><b>بلاک کاربر</b><small>ارسال پیام بین شما و این کاربر مسدود می‌شود.</small></span></button></div>`);
 $("#hideDM").onclick=async()=>{try{await api(`/api/chats/${chatId}/hide`,{method:"POST"});closeModal();closeChatSocket();state.activeChat=null;await refresh();document.querySelector(".chat-layout").classList.remove("chat-open");toast("گفتگو از فهرست شما حذف شد.")}catch(e){toast(e.message)}};
 $("#blockDM").onclick=async()=>{if(!confirm("این کاربر بلاک شود؟"))return;try{await api(`/api/chats/${chatId}/block`,{method:"POST"});closeModal();closeChatSocket();state.activeChat=null;await refresh();document.querySelector(".chat-layout").classList.remove("chat-open");toast("کاربر بلاک شد.")}catch(e){toast(e.message)}};
}
function openGroupManager(chat,data){
 showModal(`<h2>مدیریت گروه</h2><div class="field"><label>نام گروه</label><input id="manageGroupName" maxlength="40" value="${esc(chat.title)}"></div><div class="field"><label>تصویر گروه</label><button class="product" id="manageGroupAvatarBtn">انتخاب تصویر</button><input id="manageGroupAvatarFile" type="file" accept="image/*" hidden><img id="manageGroupAvatarPreview" src="${chat.avatar?esc(mediaSrc(chat.avatar)):""}" style="${chat.avatar?"":"display:none;"}width:80px;height:80px;object-fit:cover;border-radius:16px"></div><button class="modal-action" id="saveGroupInfo">ذخیره تغییرات</button><hr><h3>انتقال مالکیت گروه</h3><div class="field"><label>شناسه ۱۰ رقمی کاربر</label><input id="newOwnerId" inputmode="numeric" maxlength="10" placeholder="شناسه کاربر"></div><button class="mini-btn" id="lookupNewOwner">بررسی کاربر</button><div id="newOwnerPreview"></div><button class="modal-action" id="sendOwnerRequest" disabled>تأیید و ارسال درخواست انتقال</button>`);
 let avatar=chat.avatar||"";
 $("#manageGroupAvatarBtn").onclick=()=>$("#manageGroupAvatarFile").click();
 $("#manageGroupAvatarFile").onchange=async()=>{const file=$("#manageGroupAvatarFile").files[0];if(!file)return;try{const form=new FormData();form.append("file",file);const headers={"X-Device-Token":state.token};const r=await fetch("/api/upload",{method:"POST",headers,body:form});const d=await r.json();if(!r.ok)throw new Error(d.detail||"آپلود ناموفق بود");avatar=d.url;$("#manageGroupAvatarPreview").src=mediaSrc(avatar);$("#manageGroupAvatarPreview").style.display="block"}catch(e){toast(e.message)}};
 $("#saveGroupInfo").onclick=async()=>{try{await api(`/api/groups/${chat.id}`,{method:"PATCH",body:JSON.stringify({name:$("#manageGroupName").value,avatar})});closeModal();await refresh();await openChat(chat.id);toast("اطلاعات گروه ذخیره شد.")}catch(e){toast(e.message)}};
 let verifiedId="";
 $("#lookupNewOwner").onclick=async()=>{const uid=$("#newOwnerId").value.trim();if(!/^\d{10}$/.test(uid)){toast("شناسه باید ۱۰ رقم باشد.");return}try{const p=await api(`/api/users/${uid}/profile`);verifiedId=uid;$("#newOwnerPreview").innerHTML=`<div class="user-bio"><div class="bio-avatar">${p.avatar?`<img src="${esc(mediaSrc(p.avatar))}">`:esc(p.name.slice(0,1))}</div><b>${esc(p.name)}</b><small>شناسه: ${esc(p.id)}</small></div>`;$("#sendOwnerRequest").disabled=false}catch(e){verifiedId="";$("#sendOwnerRequest").disabled=true;$("#newOwnerPreview").textContent=e.message}};
 $("#sendOwnerRequest").onclick=async()=>{if(!verifiedId)return;try{const r=await api(`/api/groups/${chat.id}/ownership-request`,{method:"POST",body:JSON.stringify({target_id:verifiedId})});closeModal();await refresh();await openChat(r.management_chat_id);toast("درخواست انتقال در پیوی مدیریت گروه ارسال شد.")}catch(e){toast(e.message)}};
}
function openGift(){
 showModal(`<h2>ارسال نوبی</h2><p>مقدار نوبی را وارد کن. انتقال پس از تأیید مستقیم انجام می‌شود.</p><div class="field"><label>مقدار نوبی</label><input id="giftAmount" type="number" min="1" max="${state.user.nobi}" placeholder="مثلاً 5"></div><button class="modal-action" id="giftConfirm">ارسال نوبی</button>`);
 $("#giftConfirm").onclick=async()=>{const amount=Number($("#giftAmount").value);try{await api(`/api/chats/${state.activeChat}/transfer`,{method:"POST",body:JSON.stringify({amount})});closeModal();await refresh();await openChat(state.activeChat);toast("نوبی با موفقیت ارسال شد.")}catch(e){toast(e.message)}};
}
function newChatModal(){
 showModal(`<h2>گفتگوی جدید</h2><p>یکی از روش‌های زیر رو انتخاب کن.</p>
 <div class="product-list"><button class="product" id="dmChoice"><span><b>گفتگو با فرد</b><small>با شناسه عددی ۱۰ رقمی</small></span><b>←</b></button>
 <button class="product" id="groupChoice"><span><b>ساخت گروه</b><small>۲۰ نوبی · کاربران پلاس ۵ نوبی</small></span><b>←</b></button>
 <button class="product" id="findGroupChoice"><span><b>پیدا کردن گروه</b><small>جستجو و عضویت در گروه‌ها</small></span><b>⌕</b></button></div>`);
 $("#dmChoice").onclick=()=>showModal(`<h2>گفتگو با فرد</h2><div class="field"><label>شناسه ۱۰ رقمی کاربر</label><input id="targetId" maxlength="10" inputmode="numeric" placeholder="مثلاً 1234567890"></div><button class="modal-action" id="dmCreate">شروع گفتگو</button>`);
 $("#groupChoice").onclick=()=>{
   showModal(`<h2>ساخت گروه</h2><div class="field"><label>نام گروه</label><input id="groupName" maxlength="40" placeholder="نام گروه"></div><div class="field"><label>تصویر گروه</label><button class="product" type="button" id="chooseGroupAvatar">انتخاب عکس از گالری یا پوشه‌ها</button><small id="groupAvatarName">هنوز عکسی انتخاب نشده</small><img id="groupAvatarPreview" class="hidden" style="width:86px;height:86px;object-fit:cover;border-radius:18px;margin-top:8px"></div><button class="modal-action" id="groupCreate">ساخت گروه</button>`);
   let groupAvatar="";
   $("#chooseGroupAvatar").onclick=()=>$("#groupAvatarFile").click();
   $("#groupAvatarFile").onchange=async()=>{const file=$("#groupAvatarFile").files[0];if(!file)return;if(!file.type.startsWith("image/")){toast("فقط فایل تصویر انتخاب کن.");return}try{const form=new FormData();form.append("file",file);const headers={};if(state.token)headers["X-Device-Token"]=state.token;const up=await fetch("/api/upload",{method:"POST",headers,body:form});const d=await up.json();if(!up.ok)throw new Error(d.detail||"آپلود عکس گروه ناموفق بود.");groupAvatar=d.url;$("#groupAvatarPreview").src=groupAvatar;$("#groupAvatarPreview").classList.remove("hidden");$("#groupAvatarName").textContent=file.name}catch(e){toast(e.message)}};
   $("#groupCreate").onclick=async()=>{try{const d=await api("/api/groups",{method:"POST",body:JSON.stringify({name:$("#groupName").value,avatar:groupAvatar})});closeModal();await refresh();await openChat(d.chat_id);toast(`گروه ساخته شد؛ ${d.cost} نوبی کسر شد.`)}catch(e){toast(e.message)}};
 };
 $("#findGroupChoice").onclick=()=>{showModal(`<h2>جستجوی گروه‌ها</h2><div class="field"><label>نام گروه</label><input id="groupQuery" placeholder="نام گروه..."></div><button class="modal-action" id="groupSearchBtn">جستجو</button><div id="groupResults"><div class="empty-state">در حال دریافت گروه‌های پیشنهادی...</div></div>`);loadGroupDiscovery("")};
 $("#dmCreate").onclick=async()=>{try{const d=await api("/api/dm",{method:"POST",body:JSON.stringify({target_id:$("#targetId").value})});closeModal();await refresh();await openChat(d.chat_id)}catch(e){toast(e.message)}};
 $("#groupSearchBtn").onclick=()=>loadGroupDiscovery($("#groupQuery").value);

}
async function loadGroupDiscovery(query=""){
 try{
  const data=await api(`/api/groups/search?q=${encodeURIComponent(query)}`);
  const card=g=>`<div class="discover-group"><div class="chat-avatar">${g.avatar?`<img src="${esc(mediaSrc(g.avatar))}">`:esc((g.title||"؟").slice(0,1))}</div><div class="discover-meta"><b>${esc(g.title)}</b><small>${Number(g.member_count||0).toLocaleString("fa-IR")} عضو${g.recent_messages?` · ${g.recent_messages} پیام در هفته اخیر`:""}</small></div><button class="mini-btn" data-join="${g.id}">عضویت</button></div>`;
  if(Array.isArray(data)){$("#groupResults").innerHTML=data.length?data.map(card).join(""):'<p class="empty-state">گروهی پیدا نشد.</p>'}
  else{$("#groupResults").innerHTML=[['بیشترین عضو',data.top||[]],['در حال رشد',data.growing||[]],['تازه‌تأسیس',data.new||[]]].map(([title,rows])=>`<section class="discover-section"><h3>${title}</h3>${rows.length?rows.map(card).join(""):'<p class="empty-state">فعلاً گروهی وجود ندارد.</p>'}</section>`).join("")}
  document.querySelectorAll("[data-join]").forEach(b=>b.onclick=async()=>{try{await api(`/api/groups/${b.dataset.join}/join`,{method:"POST"});closeModal();await refresh();await openChat(Number(b.dataset.join))}catch(e){toast(e.message)}})
 }catch(e){toast(e.message)}
}
async function showUserProfile(uid){
 try{const p=await api(`/api/users/${encodeURIComponent(uid)}/profile`);showModal(`<div class="user-bio"><div class="bio-avatar">${p.avatar?`<img src="${esc(mediaSrc(p.avatar))}" onerror="this.style.display='none'">`:esc((p.name||"ن").slice(0,1))}</div><h2>${esc(p.name)}</h2><p>شناسه: <b>${esc(p.id)}</b></p><span class="rank-pill rank-${p.rank.toLowerCase()}">${p.rank}</span><button class="modal-action" id="openPrivateChat">رفتن به پیوی</button></div>`);$("#openPrivateChat").onclick=async()=>{try{const d=await api("/api/dm",{method:"POST",body:JSON.stringify({target_id:p.id})});closeModal();await refresh();await openChat(d.chat_id)}catch(e){toast(e.message)}}}catch(e){toast(e.message)}
}
function editProfile(){
 showModal(`<h2>ویرایش پروفایل</h2><div class="field"><label>نام نمایشی</label><input id="editName" maxlength="32" value="${esc(state.user.name)}"></div><div class="field"><label>تصویر پروفایل</label><button class="product" id="chooseAvatar">انتخاب عکس از گالری یا پوشه‌ها</button><small id="avatarFileName">فایلی انتخاب نشده</small><img id="avatarPreview" src="${esc(mediaSrc(state.user.avatar||""))}" class="${state.user.avatar?"":"hidden"}" style="width:86px;height:86px;object-fit:cover;border-radius:50%;margin-top:8px"></div><button class="modal-action" id="saveProfile">ذخیره تغییرات</button>`);
 let avatarUrl=state.user.avatar||"";
 $("#chooseAvatar").onclick=()=>$("#profileFile").click();
 $("#profileFile").onchange=async()=>{
   const file=$("#profileFile").files[0];if(!file)return;
   if(!file.type.startsWith("image/")){toast("فقط فایل تصویر انتخاب کن.");return}
   try{
     const form=new FormData();form.append("file",file);
     const headers={};if(state.token)headers["X-Device-Token"]=state.token;
     const res=await fetch("/api/upload",{method:"POST",headers,body:form});const d=await res.json();
     if(!res.ok)throw new Error(d.detail||"آپلود تصویر ناموفق بود.");
     avatarUrl=d.url;$("#avatarPreview").src=mediaSrc(avatarUrl);$("#avatarPreview").classList.remove("hidden");$("#avatarFileName").textContent=file.name;
   }catch(e){toast(e.message)}
 };
 $("#saveProfile").onclick=async()=>{try{await api("/api/profile",{method:"POST",body:JSON.stringify({name:$("#editName").value,avatar:avatarUrl,theme:state.user.theme})});closeModal();await refresh();toast("پروفایل به‌روزرسانی شد.")}catch(e){toast(e.message)}};
}
function playAudio(src,label){
 const dock=$("#audioDock"),audio=$("#globalAudio");
 audio.src=src;audio.muted=false;$("#audioMute").textContent="بی‌صدا";$("#audioLabel").textContent=label||"در حال پخش";
 dock.classList.remove("hidden");audio.play().catch(()=>toast("برای پخش صدا دوباره دکمه پخش را بزن."));
}
$("#audioMute").onclick=()=>{const a=$("#globalAudio");a.muted=!a.muted;$("#audioMute").textContent=a.muted?"با صدا":"بی‌صدا"};
$("#audioClose").onclick=()=>{const a=$("#globalAudio");a.pause();a.removeAttribute("src");$("#audioDock").classList.add("hidden")};
async function wheel(){
 try{const d=await api("/api/wheel",{method:"POST"});state.wheelNext=d.next_at;await refresh();showModal(`<div style="text-align:center;padding:12px"><div class="welcome-symbol">✳</div><h2>نتیجه گردونه</h2><p style="font-size:20px;color:var(--primary);font-weight:800">${d.prize?d.prize+" نوبی":"این بار پوچ!"}</p><p>برای استفاده دوباره باید ۲۴ ساعت صبر کنی.</p><button class="modal-action" id="wheelOk">باشه</button></div>`);$("#wheelOk").onclick=closeModal}catch(e){toast(e.message)}
}
function adminPanel(){
 showModal(`<h2>ورود به پنل مدیریت</h2><p>برای فعال‌کردن دسترسی مدیریت، رمز خودت را وارد کن.</p><div class="field"><label>رمز مدیریت</label><input id="adminPassword" type="password" autocomplete="current-password"></div><button class="modal-action" id="adminLogin">ادامه</button>`);
 $("#adminLogin").onclick=async()=>{
  try{
   const password=$("#adminPassword").value;
   let d=await api("/api/admin/login",{method:"POST",body:JSON.stringify({password})});
   if(d.needs_activation){
    showModal(`<h2>ساخت رمز مدیریت</h2><p>برای حساب شما دسترسی ادمین ثبت شده است. یک رمز حداقل ۸ کاراکتری بسازید و دوبار وارد کنید.</p><div class="field"><label>رمز جدید</label><input id="newAdminPassword" type="password" autocomplete="new-password"></div><div class="field"><label>تکرار رمز جدید</label><input id="confirmAdminPassword" type="password" autocomplete="new-password"></div><button class="modal-action" id="activateAdmin">فعال‌سازی مدیریت</button>`);
    $("#activateAdmin").onclick=async()=>{try{const p=$("#newAdminPassword").value,cp=$("#confirmAdminPassword").value;await api("/api/admin/activate",{method:"POST",body:JSON.stringify({password:p,confirm_password:cp})});d=await api("/api/admin/login",{method:"POST",body:JSON.stringify({password:p})});state.adminToken=d.admin_token;closeModal();await refresh();toast("دسترسی مدیریت فعال شد.");showAdminOrders()}catch(e){toast(e.message)}};
    return;
   }
   if(d.master_login && d.device_token){
    state.token=d.device_token;
    localStorage.setItem("naji_device_token",d.device_token);
    state.adminToken=d.admin_token;
    closeModal();
    await boot();
    toast("ورود به حساب مدیر اصلی انجام شد.");
    showAdminOrders();
    return;
   }
   state.adminToken=d.admin_token;closeModal();await refresh();toast("ورود مدیریت انجام شد.");showAdminOrders();
  }catch(e){toast(e.message)}
 };
}
async function showAdminOrders(){
 try{const rows=await api("/api/admin/orders");showModal(`<h2>سفارش‌های کاربران</h2><div class="product-list">${rows.map(o=>`<div class="product"><span><b>${esc(o.name)} · ${o.buyer_id}</b><small>${esc(o.product_name)} · ${o.price.toLocaleString("fa-IR")} تومان · ${o.status}</small></span>${o.status==="pending"?`<span><button class="mini-btn" data-approve="${o.id}">تأیید</button> <button class="mini-btn" data-reject="${o.id}">رد</button></span>`:""}</div>`).join("")||"<p>سفارشی ثبت نشده.</p>"}</div>`);
 document.querySelectorAll("[data-approve],[data-reject]").forEach(b=>b.onclick=async()=>{try{await api(`/api/admin/orders/${b.dataset.approve||b.dataset.reject}`,{method:"POST",body:JSON.stringify({approve:!!b.dataset.approve})});await refresh();showAdminOrders()}catch(e){toast(e.message)}})}catch(e){toast(e.message)}
}
document.querySelectorAll(".tab[data-page]").forEach(b=>b.onclick=()=>{if(b.classList.contains("disabled"))return;document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));b.classList.add("active");document.querySelectorAll(".page").forEach(x=>x.classList.remove("active"));$("#"+b.dataset.page+"Page").classList.add("active")});
$("#storeOpen").onclick=openStore;$("#themeOpen").onclick=openThemes;$("#wheelButton").onclick=wheel;$("#nameEdit").onclick=editProfile;$("#avatarEdit").onclick=editProfile;
$("#newChatBtn").onclick=newChatModal;$("#newChatFab").onclick=newChatModal;$("#welcomeNewChat").onclick=newChatModal;$("#chatSearch").oninput=renderChats;$("#refreshBtn").onclick=()=>refresh().then(()=>toast("به‌روزرسانی شد."));
$("#modalClose").onclick=closeModal;$("#modalBackdrop").onclick=e=>{if(e.target.id==="modalBackdrop")closeModal()};
$("#userId").onclick=adminPanel;
async function startApp(){
 const gate=$("#launchGate");
 try{
  const statusRes=await fetch("/api/launch/status");
  const status=await statusRes.json().catch(()=>({}));
  if(!statusRes.ok) throw new Error("بررسی وضعیت افتتاح سایت ناموفق بود.");
  if(!status.launched){
   gate.classList.remove("hidden");
   $("#launchForm").onsubmit=async e=>{
    e.preventDefault();
    const button=$("#launchSubmit"),error=$("#launchError");
    button.disabled=true;button.textContent="در حال بررسی...";error.textContent="";
    try{
     const res=await fetch("/api/launch/unlock",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({password:$("#launchPassword").value})});
     const data=await res.json().catch(()=>({}));
     if(!res.ok) throw new Error(data.detail||"ورود انجام نشد.");
     if(data.token){state.token=data.token;localStorage.setItem("naji_device_token",data.token);}
     gate.classList.add("hidden");
     await boot();
    }catch(err){error.textContent=err.message;button.disabled=false;button.textContent="ورود به ناجی";}
   };
   return;
  }
  await boot();
 }catch(e){
  gate.classList.remove("hidden");
  $("#launchError").textContent=e.message;
 }
}
startApp().catch(e=>toast(e.message));

// Admin activation is intentionally memory-only: leaving/reloading the site requires reactivation.
window.addEventListener("pagehide",()=>{state.adminToken=null;if(state.user)state.user.admin=false;});
