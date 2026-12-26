(() => {
  const views = [...document.querySelectorAll('.page-view')];
  const navItems = [...document.querySelectorAll('.nav-item')];
  const pageTitle = document.querySelector('#pageTitle');
  const toast = document.querySelector('#toast');
  let toastTimer;
  let status = null;
  const api = async (url, options = {}) => {
    const response = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...options });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    return data;
  };
  const showToast = (message) => {
    toast.textContent = message; toast.classList.add('show'); clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('show'), 2800);
  };
  const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[char]));
  const formatTime = (ts) => ts ? new Date(ts * 1000).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' }) : '—';

  function showView(viewName) {
    const target = document.querySelector(`#${viewName}`); if (!target) return;
    views.forEach(view => view.classList.toggle('is-visible', view === target));
    navItems.forEach(item => item.classList.toggle('is-active', item.dataset.view === viewName));
    pageTitle.textContent = target.dataset.title || 'Overview'; window.scrollTo({ top: 0, behavior: 'smooth' });
    if (viewName === 'activity') refreshActivity();
    if (viewName === 'quarantine') refreshQuarantine();
    if (viewName === 'web') refreshSites();
  }
  document.addEventListener('click', event => {
    const nav = event.target.closest('[data-view]'); const link = event.target.closest('[data-view-link]');
    if (nav) showView(nav.dataset.view); if (link) showView(link.dataset.viewLink);
  });

  async function refreshStatus() {
    try {
      status = await api('/api/status');
      const monitor = status.monitor || {}; const processes = monitor.processes || [];
      const protection = status.protection || {};
      const paused = status.paused_until || {};
      const activeFeatures = Object.entries(protection).filter(([key, enabled]) => enabled && !paused[key]).length;
      const totalFeatures = Object.keys(protection).filter(key => key !== 'background_widget').length;
      const hasFindings = Boolean(status.last_scan?.findings);
      const operationalScore = status.last_scan ? Math.max(0, Math.min(100, 100 - (status.last_scan.findings * 8) - ((totalFeatures - activeFeatures) * 12))) : null;
      const footer = document.querySelector('.connection-footer');
      if (footer) footer.innerHTML = `<span><b>${processes.length}</b> observed processes</span><span><b>${(monitor.connections || []).length}</b> connections</span><span class="warning-text"><b>${(status.last_scan?.findings || 0)}</b> findings</span>`;
      const ram = status.resources?.memory_mb; const resourceScore = document.querySelector('#resourcePercent');
      if (resourceScore) resourceScore.textContent = ram == null ? '—' : `${Math.min(100, Math.round((ram / 670) * 100))}%`;
      const usage = document.querySelector('#budgetUsage');
      if (usage) usage.textContent = ram == null ? 'Consumption unavailable · 1 core' : `Using ${ram} MB · 1 core`;
      const last = status.last_scan?.ts; const copy = document.querySelector('#protectionCopy');
      if (copy) copy.innerHTML = last ? `Last scan <strong>${Math.max(0, Math.round((Date.now() / 1000 - last) / 60))} min</strong>. ${hasFindings ? 'Some items require review.' : 'No findings were detected.'}` : 'No scan has been recorded yet.';
      const headline = document.querySelector('#protectionHeadline');
      if (headline) headline.textContent = hasFindings ? 'Review required' : activeFeatures < totalFeatures ? 'Partial protection' : 'Sensor active';
      const icon = document.querySelector('#protectionIcon');
      if (icon) icon.textContent = hasFindings ? '!' : '✓';
      const pill = document.querySelector('#statusPill span');
      if (pill) pill.textContent = hasFindings ? 'Review required' : activeFeatures < totalFeatures ? 'Partial protection' : 'Sensor active';
      const score = document.querySelector('#securityScore'); const scoreRing = document.querySelector('#securityScoreRing');
      if (score) score.textContent = operationalScore == null ? '—' : operationalScore;
      if (scoreRing) scoreRing.textContent = operationalScore == null ? '—' : operationalScore;
      const scoreCopy = document.querySelector('.score-card .card-copy');
      if (scoreCopy) scoreCopy.textContent = operationalScore == null ? 'The score appears after the first scan.' : 'Local operational score based on active protections and recent findings.';
      const signatureStatus = document.querySelector('#signatureStatus');
      if (signatureStatus) signatureStatus.textContent = status.engines?.clamav ? 'ClamAV available' : 'Local heuristics';
      const relationshipStatus = document.querySelector('#relationshipStatus');
      if (relationshipStatus) relationshipStatus.textContent = monitor.available ? 'Observing' : 'No provider';
      const firstMemory = document.querySelector('#realtimeMemory');
      if (firstMemory) firstMemory.textContent = ram == null ? '—' : `${ram} MB`;
      const relationshipMemory = document.querySelector('#relationshipMemory');
      if (relationshipMemory) relationshipMemory.textContent = monitor.available ? 'Included' : '—';
      const scanMemory = document.querySelector('#scanMemory');
      if (scanMemory) scanMemory.textContent = status.last_scan ? `${status.last_scan.duration_ms} ms` : 'On demand';
      document.querySelectorAll('.protection-list strong').forEach((item, index) => {
        const key = ['real_time', 'web_guard', 'mini_scans'][index]; const enabled = protection[key] !== false && !paused[key];
        item.textContent = enabled ? 'Active' : 'Paused'; item.classList.toggle('state-paused', !enabled);
      });
      const stateIds = ['appProtectionState', 'webProtectionState', 'miniScanState'];
      ['real_time', 'web_guard', 'mini_scans'].forEach((key, index) => {
        const stateEl = document.querySelector(`#${stateIds[index]}`); if (!stateEl) return;
        const enabled = protection[key] !== false && !paused[key]; stateEl.textContent = enabled ? 'Active' : 'Paused'; stateEl.classList.toggle('state-paused', !enabled);
      });
      updateProtectionToggles(protection); updateMonitorTable(processes); updateAppsList(processes, monitor.relationships || []); updateRelationMap(processes, monitor.relationships || []);
    } catch (error) { showToast(`Could not read status: ${error.message}`); }
  }
  function updateRelationMap(processes, relationships) {
    const svg = document.querySelector('#relationSvg'); if (!svg) return;
    if (!processes.length) {
      svg.innerHTML = '<text x="290" y="95" text-anchor="middle" fill="#9b918b" font-size="11">No observed processes</text>';
      return;
    }
    const nodes = processes.slice(0, 6);
    const positens = nodes.map((_, index) => [150 + (index % 3) * 145, 48 + Math.floor(index / 3) * 86]);
    const nodeByPid = new Map(nodes.map((proc, index) => [String(proc.pid), positens[index]]));
    const edges = relationships.filter(edge => nodeByPid.has(String(edge.parent)) && nodeByPid.has(String(edge.child)));
    const paths = edges.map(edge => {
      const from = nodeByPid.get(String(edge.parent)); const to = nodeByPid.get(String(edge.child));
      return `<path d="M${from[0]} ${from[1]} C${from[0] + 45} ${from[1]}, ${to[0] - 45} ${to[1]}, ${to[0]} ${to[1]}"/>`;
    }).join('');
    const circles = nodes.map((proc, index) => {
      const [x, y] = positens[index]; const badge = escapeHtml(String(proc.name || '?').slice(0, 1).toUpperCase());
      return `<g><title>${escapeHtml(proc.name)} · PID ${escapeHtml(proc.pid)}</title><circle class="map-node ${index === 0 ? 'root' : 'safe'}" cx="${x}" cy="${y}" r="20"/><text x="${x}" y="${y + 4}">${badge}</text></g>`;
    }).join('');
    const empty = edges.length ? '' : '<text x="290" y="177" text-anchor="middle" fill="#9b918b" font-size="10">No parent-child relationships in the current sample</text>';
    svg.innerHTML = `<defs><linearGradient id="lineGlow" x1="0" x2="1"><stop offset="0" stop-color="#f5a623"/><stop offset="1" stop-color="#e6402b"/></linearGradient></defs>${paths}${circles}${empty}`;
  }

  function updateProtectionToggles(protection) {
    const keys = ['relationship_agent', 'web_guard', 'mini_scans', 'background_widget'];
    document.querySelectorAll('#settings .setting-row .toggle').forEach((toggle, index) => {
      if (keys[index] === undefined) return; const on = protection[keys[index]] !== false;
      toggle.classList.toggle('on', on); toggle.setAttribute('aria-checked', String(on)); toggle.dataset.feature = keys[index]; toggle.setAttribute('aria-label', keys[index].replaceAll('_', ' '));
    });
  }
  function updateMonitorTable(processes) {
    const table = document.querySelector('.task-table'); if (!table) return;
    if (!processes.length) { table.innerHTML = '<div class="empty-inline">The sensor has not received a sample yet.</div>'; return; }
    table.innerHTML = `<div class="task-row task-head"><span>Application</span><span>RAM</span><span>CPU</span><span>Status</span></div>` + processes.slice(0, 8).map(proc => { const badge = escapeHtml(String(proc.name || '?').slice(0, 1).toUpperCase()); return `<div class="task-row"><span class="app-name"><i class="process-badge">${badge}</i>${escapeHtml(proc.name)}</span><strong>${proc.memory_mb == null ? '—' : `${proc.memory_mb} MB`}</strong><strong>${proc.cpu == null ? '—' : `${proc.cpu}%`}</strong><em class="state-safe">Observed</em></div>`; }).join('');
  }
  function updateAppsList(processes, relationships) {
    const list = document.querySelector('#appListRows'); if (!list) return;
    if (!processes.length) { list.innerHTML = '<div class="empty-inline">The sensor has not received a sample yet.</div>'; return; }
    const names = new Map(processes.map(proc => [String(proc.pid), proc.name]));
    list.innerHTML = processes.slice(0, 12).map(proc => {
      const related = relationships.filter(edge => edge.parent === proc.pid || edge.child === proc.pid);
      const children = related.filter(edge => edge.parent === proc.pid).map(edge => names.get(String(edge.child)) || edge.name || `PID ${edge.child}`);
      const parent = related.find(edge => edge.child === proc.pid);
      const location = proc.exe || 'Path unavailable from this provider';
      const badge = escapeHtml(String(proc.name || '?').slice(0, 1).toUpperCase());
      const branch = children.length ? children.map(child => `<li>${escapeHtml(child)}</li>`).join('') : '<li>No observed child processes</li>';
      return `<div class="app-list-row"><span class="app-name"><i class="process-badge">${badge}</i><strong>${escapeHtml(proc.name)}</strong><small>${escapeHtml(location)}</small><small>PID ${escapeHtml(proc.pid)} · ${proc.cpu == null ? 'CPU —' : `CPU ${proc.cpu}%`} · ${proc.memory_mb == null ? 'RAM —' : `${proc.memory_mb} MB`}</small></span><span>Now</span><span>${related.length} relationships</span><details class="process-details"><summary>View branch</summary><div><span>Parent: ${escapeHtml(parent ? (names.get(String(parent.parent)) || `PID ${parent.parent}`) : 'observed root')}</span><ul>${branch}</ul></div></details></div>`;
    }).join('');
  }

  async function toggleProtection(toggle) {
    const feature = toggle.dataset.feature || 'real_time'; const on = !toggle.classList.contains('on');
    toggle.classList.toggle('on', on); toggle.setAttribute('aria-checked', String(on));
    try { await api('/api/settings', { method: 'POST', body: JSON.stringify({ protection: { [feature]: on } }) }); showToast(on ? 'Protection enabled' : 'Protection paused'); }
    catch (error) { toggle.classList.toggle('on', !on); showToast(error.message); }
  }
  document.querySelectorAll('.toggle').forEach(toggle => {
    toggle.addEventListener('click', () => toggleProtection(toggle));
    toggle.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); toggleProtection(toggle); } });
  });
  document.querySelectorAll('#web .toggle').forEach((toggle, index) => { toggle.dataset.feature = 'web_guard'; toggle.setAttribute('aria-label', ['Browsing protection', 'Block suspicious downloads', 'Warn about new sites', 'Quiet mode'][index] || 'Web protection'); });
  const settingsCard = document.querySelector('#settings .settings-card');
  if (settingsCard && !document.querySelector('#backgroundWidgetRow')) {
    settingsCard.insertAdjacentHTML('beforeend', '<div class="setting-row" id="backgroundWidgetRow"><span><strong>Background widget</strong><small>Shows status without opening the dashboard</small></span><span class="toggle" data-feature="background_widget" role="switch" aria-checked="false" tabindex="0"></span></div>');
    const widgetToggle = document.querySelector('#backgroundWidgetRow .toggle');
    widgetToggle.addEventListener('click', () => toggleProtection(widgetToggle));
    widgetToggle.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); toggleProtection(widgetToggle); } });
  }
  const pauseCard = document.querySelectorAll('#settings .settings-card')[1];
  if (pauseCard && !document.querySelector('#miniScanConfig')) {
    pauseCard.insertAdjacentHTML('beforeend', '<div class="mini-scan-config" id="miniScanConfig"><label>Mini-scan path<input id="miniScanPath" type="text" placeholder="C:\\Users\\your-user\\Documents"></label><label>Interval (min)<input id="miniScanInterval" type="number" min="15" value="60"></label><button class="outline-button" id="saveMiniScan">Save mini-scan</button></div>');
    document.querySelector('#saveMiniScan').addEventListener('click', async () => {
      const path = document.querySelector('#miniScanPath').value.trim(); const interval = Number(document.querySelector('#miniScanInterval').value || 60);
      if (!path) { showToast('Enter a mini-scan path'); return; }
      try { await api('/api/settings', { method: 'POST', body: JSON.stringify({ scan_paths: [path], scan_interval_minutes: interval }) }); showToast('Mini-scan scheduled'); }
      catch (error) { showToast(error.message); }
    });
  }

  async function runScan() {
    showView('scan'); const path = document.querySelector('#scanPath')?.value.trim() || '.';
    const progressCircle = document.querySelector('#progressCircle'); const progressText = document.querySelector('#progressText');
    const filesScanned = document.querySelector('#filesScanned'); const scanEta = document.querySelector('#scanEta');
    const scanStatus = document.querySelector('#scanStatus'); const scanState = document.querySelector('#scanState');
    progressCircle.style.strokeDasharray = '0 365'; progressText.textContent = '0%'; filesScanned.textContent = '0'; scanStatus.textContent = 'Scanning files'; scanState.textContent = 'Running'; scanState.classList.add('running'); scanEta.textContent = 'Running'; showToast('Scan started in low-power mode');
    try {
      const result = await api('/api/scan', { method: 'POST', body: JSON.stringify({ path, clamav: true }) });
      progressCircle.style.strokeDasharray = '365 365'; progressText.textContent = '100%'; filesScanned.textContent = Number(result.files || 0).toLocaleString('en-US'); scanStatus.textContent = result.findings ? 'Review required' : 'Scan complete'; scanState.textContent = result.findings ? `${result.findings} findings` : 'No findings'; scanState.classList.remove('running'); scanEta.textContent = `${result.duration_ms} ms`; showToast(result.findings ? `Scan complete · ${result.findings} items to review` : 'Scan complete · no threats detected'); await refreshStatus();
    } catch (error) { scanStatus.textContent = 'Could not complete'; scanState.textContent = 'Error'; scanState.classList.remove('running'); showToast(`Scan: ${error.message}`); }
  }
  document.querySelector('#startScan')?.addEventListener('click', runScan); document.querySelector('#quickScan')?.addEventListener('click', runScan);
  document.querySelectorAll('input[name="scanType"]').forEach(input => input.addEventListener('change', () => document.querySelectorAll('.scan-option').forEach(option => option.classList.toggle('selected', option.contains(input) && input.checked))));

  async function refreshActivity() {
    try {
      const result = await api('/api/activity'); const list = document.querySelector('#eventList'); if (!list) return;
      list.innerHTML = result.items.length ? result.items.map(item => `<div class="event-row"><span class="event-icon ${item.kind.includes('quarantine') ? 'warning' : item.kind === 'scan' ? 'safe' : 'info'}">${item.kind.includes('quarantine') ? '!' : item.kind === 'scan' ? '✓' : '↗'}</span><div><strong>${escapeHtml(item.kind)}</strong><p>${escapeHtml(item.message)}</p></div><time>${formatTime(item.ts)}</time></div>`).join('') : '<div class="event-row"><span class="event-icon info">↗</span><div><strong>No activity recorded</strong><p>Local events are kept for four days.</p></div><time>Now</time></div>';
    } catch (error) { showToast(error.message); }
  }
  document.querySelector('#clearLog')?.addEventListener('click', async () => { try { await api('/api/activity/clear', { method: 'POST', body: '{}' }); showToast('Local log cleared'); await refreshActivity(); } catch (error) { showToast(error.message); } });

  async function refreshSites() {
    try { const result = await api('/api/status'); const sites = result.allowed_domains || []; const list = document.querySelector('#siteList'); const count = document.querySelector('#siteCount'); if (!list) return; list.innerHTML = sites.map(domain => `<div class="site-row"><span class="site-icon">↗</span><div><strong>${escapeHtml(domain)}</strong><small>Stored locally</small></div><button class="remove-site" data-domain="${escapeHtml(domain)}" aria-label="Remove ${escapeHtml(domain)}">×</button></div>`).join(''); if (count) count.textContent = `${sites.length} ${sites.length === 1 ? 'site' : 'sites'}`; }
    catch (error) { showToast(error.message); }
  }
  document.querySelector('#siteList')?.addEventListener('click', async event => { const button = event.target.closest('.remove-site'); if (!button) return; const current = [...document.querySelectorAll('.site-row strong')].map(item => item.textContent).filter(item => item !== button.dataset.domain); await api('/api/settings', { method: 'POST', body: JSON.stringify({ allowed_domains: current }) }); await refreshSites(); showToast('Site removed from the list'); });
  document.querySelector('#addSiteForm')?.addEventListener('submit', async event => { event.preventDefault(); const input = document.querySelector('#siteInput'); const domain = input.value.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/$/, ''); if (!/^(?=.{3,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,63}$/i.test(domain)) { showToast('Enter a valid domain'); input.focus(); return; } const current = [...document.querySelectorAll('.site-row strong')].map(item => item.textContent); if (!current.includes(domain)) current.push(domain); await api('/api/settings', { method: 'POST', body: JSON.stringify({ allowed_domains: current }) }); input.value = ''; await refreshSites(); showToast(`${domain} added to allowed sites`); });

  document.querySelectorAll('.pause-button').forEach(button => button.addEventListener('click', async () => {
    try {
      const minutes = button.dataset.duration.includes('4 hours') ? 240 : button.dataset.duration.includes('hour') ? 60 : 15;
      const selected = document.querySelector('#shieldSelect')?.value || 'App shield';
      const feature = { 'App shield': 'real_time', 'Relationship map': 'relationship_agent', 'Periodic mini-scans': 'mini_scans', 'Browsing protection': 'web_guard' }[selected] || 'real_time';
      await api('/api/protection/pause', { method: 'POST', body: JSON.stringify({ feature, minutes }) });
      document.querySelector('#pauseStatus').textContent = `${selected} paused for ${button.dataset.duration}`;
      showToast(`Pause configured · ${selected}`);
    } catch (error) { showToast(error.message); }
  }));
  document.querySelector('#refreshApps')?.addEventListener('click', async event => { await refreshStatus(); event.currentTarget.textContent = 'List updated'; showToast('Observed applications updated'); setTimeout(() => { event.currentTarget.textContent = 'Refresh list'; }, 1800); });

  async function refreshQuarantine() {
    try {
      const result = await api('/api/quarantine'); const empty = document.querySelector('#quarantine .empty-state');
      const count = document.querySelector('#quarantineCount'); if (count) count.textContent = result.items.length;
      const quickCount = document.querySelector('#quarantineQuickCount'); if (quickCount) quickCount.textContent = result.items.length;
      if (!empty) return;
      if (!result.items.length) {
        empty.innerHTML = '<div class="empty-icon">✓</div><h2 id="quarantineTitle">Quarantine is empty</h2><p id="quarantineCopy">Findings appear here after an explicit isolation action.</p><button class="outline-button" data-view-link="scan">Run a scan</button>';
        return;
      }
      empty.innerHTML = `<div class="empty-icon">!</div><h2>${result.items.length} isolated item(s)</h2><p>Review each item and restore or permanently delete it.</p>` + result.items.map(item => `<div class="event-row"><span class="event-icon warning">!</span><div><strong>${escapeHtml(item.original_path)}</strong><p>${escapeHtml(item.reason)}</p></div><button class="small-button" data-quarantine-id="${item.id}">Restore</button></div>`).join('');
    } catch (error) { showToast(error.message); }
  }
  document.querySelector('#quarantine')?.addEventListener('click', async event => { const button = event.target.closest('[data-quarantine-id]'); if (!button) return; try { await api(`/api/quarantine/${button.dataset.quarantineId}`, { method: 'POST', body: JSON.stringify({ action: 'restore' }) }); showToast('Item restored'); await refreshQuarantine(); } catch (error) { showToast(error.message); } });

  refreshStatus(); refreshActivity(); refreshQuarantine();
})();



