const $ = (id) => document.getElementById(id);
const chat = $('chat');

function addChat(text, who = 'ai') {
  const bubble = document.createElement('div');
  bubble.className = `bubble ${who}`;
  bubble.textContent = text;
  chat.appendChild(bubble);
  chat.scrollTop = chat.scrollHeight;
}

function renderProcess(target, items) {
  target.innerHTML = '<h3>' + (target.id === 'producers' ? 'Producers' : 'Consumers') + '</h3>';
  items.forEach(item => {
    const state = item.state.toLowerCase();
    const el = document.createElement('div');
    el.className = `process ${state}`;
    el.innerHTML = `<div class="process-id"><span>${item.id}</span><span>●</span></div><div class="state">${item.state}</div>`;
    target.appendChild(el);
  });
}

function render(state) {
  $('runBadge').textContent = state.running ? 'RUNNING' : 'IDLE';
  $('runBadge').className = `badge ${state.running ? 'running' : 'idle'}`;
  $('occupancy').textContent = `${state.stats.occupancy} / ${state.capacity}`;
  $('bufferState').textContent = state.stats.occupancy === 0 ? 'Empty' : state.stats.occupancy === state.capacity ? 'Full' : 'Receiving items';
  const buffer = $('buffer');
  buffer.style.gridTemplateColumns = `repeat(${Math.min(state.capacity, 6)}, 1fr)`;
  buffer.innerHTML = '';
  for (let i = 0; i < state.capacity; i++) {
    const slot = document.createElement('div');
    slot.className = `slot ${state.buffer[i] ? 'filled' : ''}`;
    slot.textContent = state.buffer[i] || '—';
    buffer.appendChild(slot);
  }
  renderProcess($('producers'), state.producers);
  renderProcess($('consumers'), state.consumers);
  $('emptySem').textContent = state.semaphores.empty;
  $('fullSem').textContent = state.semaphores.full;
  $('mutexSem').textContent = state.semaphores.mutex;
  $('produced').textContent = state.stats.produced;
  $('consumed').textContent = state.stats.consumed;
  $('operations').textContent = state.stats.operations;
  $('capacity').value = state.capacity;
  $('producersInput').value = state.producers.length;
  $('consumersInput').value = state.consumers.length;
  $('speed').value = state.speed;
  $('speedValue').textContent = `${state.speed}×`;
  $('events').innerHTML = state.events.map(e => `<div class="event"><time>${e.time}</time><span>${escapeHtml(e.text)}</span></div>`).join('');
}

function escapeHtml(value) { return value.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c])); }

async function api(path, body = {}) {
  const response = await fetch(path, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) });
  const data = await response.json();
  if (data.state) render(data.state);
  if (!response.ok) throw new Error(data.message || data.error || 'Request failed');
  return data;
}

async function action(path) {
  try { const result = await api(path); if (result.message) addChat(result.message); }
  catch (error) { addChat(error.message); }
}

$('play').onclick = () => action('/api/play');
$('pause').onclick = () => action('/api/pause');
$('step').onclick = () => action('/api/step');
$('reset').onclick = () => action('/api/reset');
$('speed').oninput = () => $('speedValue').textContent = `${$('speed').value}×`;
$('applyConfig').onclick = async () => {
  try {
    const result = await api('/api/config', {capacity: $('capacity').value, producers: $('producersInput').value, consumers: $('consumersInput').value, speed: $('speed').value});
    addChat(result.message);
  } catch (error) { addChat(error.message); }
};

$('chatForm').onsubmit = async (event) => {
  event.preventDefault();
  const input = $('chatInput');
  const message = input.value.trim();
  if (!message) return;
  addChat(message, 'user');
  input.value = '';
  try {
    const result = await api('/api/assistant', {message});
    addChat(result.reply || 'No response received.');
  } catch (error) { addChat(error.message); }
};

async function refresh() {
  try {
    const response = await fetch('/api/state');
    const data = await response.json();
    render(data.state);
  } catch (error) { addChat('Unable to reach the simulation backend. Start the app with python app.py.'); }
}

addChat('Welcome to ProcessFlow. I can explain the synchronization model or operate the simulation with approved commands.');
refresh();
setInterval(refresh, 700);
