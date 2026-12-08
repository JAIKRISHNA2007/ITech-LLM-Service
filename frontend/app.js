const form = document.querySelector('#chat');
const input = document.querySelector('#message');
const send = document.querySelector('#send');
const status = document.querySelector('#status');
const messages = document.querySelector('#messages');
let firstRequest = true;
function addBubble(kind, text) {
  messages.querySelector('.welcome')?.remove();
  const box = document.createElement('article'); box.className = `bubble ${kind}`;
  const body = document.createElement('div'); body.textContent = text; box.append(body);
  messages.append(box); messages.scrollTop = messages.scrollHeight;
  return {box, body};
}
form.addEventListener('submit', async (event) => {
  event.preventDefault(); const message = input.value.trim(); if (!message || send.disabled) return;
  if (!window.RENDER_API_URL) {status.textContent = 'Backend URL is missing.';return;}
  addBubble('user', message); const reply = addBubble('assistant', '');
  input.value = ''; send.disabled = true;
  status.textContent = firstRequest ? 'Waking up the server, please wait' : 'Connecting to the server…';
  firstRequest = false;
  try {
    const response = await fetch(`${window.RENDER_API_URL}/chat`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message})});
    if (!response.ok) throw new Error(`Server returned HTTP ${response.status}`);
    if (!response.body) throw new Error('Streaming unavailable');
    const reader = response.body.getReader(), decoder = new TextDecoder();
    let buffer = '', doneEvent = false, cache = '';
    const handle = (frame) => {
      let type = '', data = [];
      for (const line of frame.split(/\r?\n/)) {
        if (line.startsWith('event:')) type = line.slice(6).trim();
        if (line.startsWith('data:')) data.push(line.slice(5).trimStart());
      }
      if (!data.length) return;
      const obj = JSON.parse(data.join('\n'));
      if (type === 'token') { reply.body.textContent += obj.text ?? ''; status.textContent = 'Receiving answer…'; messages.scrollTop = messages.scrollHeight; }
      else if (type === 'done') {doneEvent = true; cache = obj.cached ? 'HIT' : 'MISS';}
      else if (type === 'error') throw new Error(obj.message || 'Stream interrupted');
    };
    try {
      while (true) {
        const {value, done} = await reader.read();
        buffer += decoder.decode(value, {stream:!done});
        const frames = buffer.split(/\r?\n\r?\n/); buffer = frames.pop() ?? '';
        for (const frame of frames) handle(frame);
        if (done) { if (buffer.trim()) handle(buffer); break; }
      }
    } finally { await reader.cancel().catch(()=>{}); reader.releaseLock(); }
    if (!doneEvent) throw new Error('Incomplete response');
    const meta = document.createElement('small');meta.className='meta';
    meta.textContent = [response.headers.get('x-provider'),response.headers.get('x-model'),`Cache: ${cache}`].filter(Boolean).join(' · ');reply.box.append(meta);
    status.textContent = 'Response complete.';
  } catch (error) { status.textContent = `Request failed: ${error.message}. Please try again.`; if (!reply.body.textContent) reply.body.textContent = 'No answer received.'; }
  finally {send.disabled=false;input.focus();}
});
