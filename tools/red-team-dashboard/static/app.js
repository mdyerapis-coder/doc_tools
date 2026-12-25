const $ = (s) => document.querySelector(s);

async function api(path, opts) {
  const r = await fetch(path, opts);
  return r.json();
}

async function load() {
  const d = await api('/api/status');
  const tor = d.tor || {};
  $('#tor').textContent = `tor: ${tor.service || '?'} · ${tor.is_tor ? 'IsTor' : 'not tor'} · ${tor.ip || 'no ip'}`;
  $('#status-pre').textContent = JSON.stringify(tor, null, 2);
  renderTargets(d.targets || []);
  renderFindings(d.findings || []);
  $('#evidence-pre').textContent = (d.evidence || [])
    .map((e) => `${e.ts || ''} ${e.kind || ''} ${e.url || ''} ${e.result ? JSON.stringify(e.result) : ''}`)
    .join('\n') || '(empty)';
}

function renderTargets(targets) {
  const tb = $('#targets-table tbody');
  tb.innerHTML = '';
  for (const t of targets) {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${esc(t.name)}</td>
      <td class="mono">${esc(t.url)}</td>
      <td>${esc(t.kind)}</td>
      <td><button data-act="probe" data-url="${esc(t.url)}">Probe</button></td>
      <td><button data-act="fetch" data-url="${esc(t.url)}">Fetch</button></td>
      <td><button data-act="delete" data-id="${esc(t.id)}">Delete</button></td>`;
    tb.appendChild(tr);
  }
}

function renderFindings(list) {
  $('#findings-list').innerHTML = list.map((f, i) =>
    `<li><b class="sev-${esc(f.severity)}">${esc(f.severity)}</b> ${esc(f.title)}
     <span class="muted">${esc(f.target || '')}</span>
     <button data-act="del-finding" data-index="${i}">Delete</button><br><small>${esc(f.detail || '')}</small></li>`
  ).reverse().join('');
}

$('#findings-list').onclick = async (e) => {
  const btn = e.target.closest('button[data-act="del-finding"]');
  if (!btn) return;
  await api('/api/findings/delete', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({index: Number(btn.dataset.index)}),
  });
  load();
};

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

$('#refresh').onclick = load;

$('#newexit').onclick = async () => {
  const r = await api('/api/rotatenext');
  $('#status-pre').textContent = JSON.stringify(r, null, 2);
  setTimeout(load, 12000);
};

$('#search-form').onsubmit = async (e) => {
  e.preventDefault();
  const q = $('#q').value.trim();
  if (!q) return;
  $('#search-out').textContent = 'searching via Tor…';
  const r = await api(`/api/discover?q=${encodeURIComponent(q)}`);
  $('#search-out').textContent = r.ok ? (r.out || '(no results)') : ('ERR: ' + (r.err || r.out));
};

$('#target-form').onsubmit = async (e) => {
  e.preventDefault();
  const body = {
    name: $('#t-name').value.trim(),
    url: $('#t-url').value.trim(),
    kind: $('#t-kind').value,
  };
  const r = await api('/api/targets', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
  });
  $('#target-out').textContent = JSON.stringify(r);
  if (r.ok) { e.target.reset(); load(); }
};

$('#targets-table').onclick = async (e) => {
  const btn = e.target.closest('button[data-act]');
  if (!btn) return;
  const url = btn.dataset.url;
  const act = btn.dataset.act;
  if (act === 'delete') {
    const r = await api('/api/targets/delete', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({id: btn.dataset.id}),
    });
    $('#target-out').textContent = JSON.stringify(r);
    load();
    return;
  }
  $('#target-out').textContent = `${act}: ${url} …`;
  const r = await api(`/api/${act}?url=${encodeURIComponent(url)}${act === 'fetch' ? '&text=1' : ''}`);
  $('#target-out').textContent = JSON.stringify(r, null, 2).slice(0, 4000);
  load();
};

$('#finding-form').onsubmit = async (e) => {
  e.preventDefault();
  const body = {
    title: $('#f-title').value.trim(),
    severity: $('#f-sev').value,
    target: $('#f-target').value.trim(),
    detail: $('#f-detail').value.trim(),
  };
  const r = await api('/api/findings', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
  });
  if (r.ok) { e.target.reset(); load(); }
};

load();
