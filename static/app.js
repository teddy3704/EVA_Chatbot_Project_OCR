const chatEl = document.getElementById('chat');
const inputEl = document.getElementById('prompt');
const sendBtn = document.getElementById('sendBtn');
const streamSwitch = document.getElementById('streamSwitch');

// ---- helper UI ----
function appendMessage(role, text){
  const wrapper = document.createElement('div');
  wrapper.className = `msg ${role}`;
  wrapper.innerHTML = `
    <div class="avatar">${role === 'user' ? '🧑' : '🤖'}</div>
    <div class="bubble"><div class="bubble-inner"><div class="md"></div></div></div>
  `;
  const md = wrapper.querySelector('.md');
  setMdText(md, text || '');
  chatEl.appendChild(wrapper);
  wrapper.scrollIntoView({behavior:'smooth', block:'end'});
  return md;
}

function setMdText(node, text){
  // hỗ trợ **bold** đơn giản, xuống dòng
  const safe = text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  node.innerHTML = safe;
}

// ---- healthz ----
(async () => {
  try{
    const r = await fetch('/healthz');
    const j = await r.json();
    document.getElementById('sys-model').textContent = j.lm || '—';
    document.getElementById('sys-api').textContent = j.api || '—';
    const chip = document.getElementById('sys-chip');
    chip.textContent = 'Sẵn sàng';
    chip.classList.add('ok');
  }catch(e){
    const chip = document.getElementById('sys-chip');
    chip.textContent = 'Không kết nối API';
    chip.style.background = 'rgba(255,117,117,.12)';
    chip.style.color = '#ffc4c4';
    chip.style.borderColor = 'rgba(255,117,117,.35)';
  }
})();

// ---- send ----
async function send(){
  const q = inputEl.value.trim();
  if(!q) return;
  appendMessage('user', q);
  inputEl.value = '';
  inputEl.focus();

  const md = appendMessage('assistant', '');

  let res;
  try{
    res = await fetch('/ask_stream', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ q, stream: streamSwitch.checked })
    });
  }catch(e){
    setMdText(md, 'Lỗi máy chủ. Không thể kết nối.');
    return;
  }
  if(!res.ok){
    setMdText(md, `Lỗi máy chủ. HTTP ${res.status}`);
    return;
  }

  if(!streamSwitch.checked){
    const j = await res.json();
    setMdText(md, j.answer || '');
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let acc = '';
  while(true){
    const {value, done} = await reader.read();
    if(done) break;
    acc += decoder.decode(value, {stream:true});
    setMdText(md, acc);
  }
}

// Enter to send
inputEl.addEventListener('keydown', (e) => {
  if(e.key === 'Enter' && !e.shiftKey){
    e.preventDefault();
    send();
  }
});
sendBtn.addEventListener('click', send);

// Quick chips
document.querySelectorAll('.chip[data-q]').forEach(btn=>{
  btn.addEventListener('click', ()=>{
    inputEl.value = btn.getAttribute('data-q');
    inputEl.focus();
  });
});
