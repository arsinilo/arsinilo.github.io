// Interactivity: publication filters (by topic or type, also via #topic in the URL) and the talks map.
(function () {
  const S = window.SITE || {};

  // Home: career timeline collapsed to the height of the bio, with a button to expand
  const wrap = document.querySelector('.career-wrap'), bio = document.querySelector('.intro .bio'),
        btn = document.querySelector('.expand');
  if (wrap && bio && btn) {
    let open = false;
    const fit = () => {
      const side = getComputedStyle(document.querySelector('.intro')).gridTemplateColumns.split(' ').length > 1;
      const lim = Math.max(side ? bio.offsetHeight : 0, 150);
      const full = wrap.scrollHeight > lim + 30;
      btn.hidden = !full;
      wrap.classList.toggle('collapsed', full && !open);
      wrap.style.maxHeight = full && !open ? lim + 'px' : wrap.scrollHeight + 'px';
    };
    btn.addEventListener('click', () => {
      open = !open;
      btn.setAttribute('aria-expanded', open);
      btn.textContent = open ? 'Show less ↑' : 'Show full career ↓';
      fit();
    });
    addEventListener('resize', fit);
    addEventListener('load', fit);
    fit();
  }

  const btns = [...document.querySelectorAll('.filters button')];
  function apply(f) {
    const b = btns.find(x => x.dataset.f === f) || btns[0];
    if (!b) return;
    btns.forEach(x => x.classList.toggle('on', x === b));
    const k = b.dataset.k;
    document.querySelectorAll('.pub').forEach(li => {
      const ok = b.dataset.f === 'all' || (k === 'topic' ? li.dataset.topics.split(' ').includes(b.dataset.f) : li.dataset.type === b.dataset.f);
      li.hidden = !ok;
    });
    document.querySelectorAll('h3.year').forEach(h => { h.hidden = ![...h.nextElementSibling.children].some(li => !li.hidden); });
  }
  btns.forEach(b => b.addEventListener('click', () => {
    history.replaceState(null, '', b.dataset.f === 'all' ? location.pathname : '#' + b.dataset.f);
    apply(b.dataset.f);
  }));
  if (btns.length) apply(location.hash.slice(1) || 'all');

  const m = document.getElementById('map');
  if (m && window.L) {
    const map = L.map(m, { scrollWheelZoom: false, worldCopyJump: true });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(map);
    const byCity = {};
    (S.talks || []).forEach(t => { (byCity[t.lat + ',' + t.lon] ||= []).push(t); });
    const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const pts = Object.values(byCity).map(ts => {
      const t = ts[0];
      L.circleMarker([t.lat, t.lon], { radius: 5 + 2 * ts.length, color: '#1f5fd6', weight: 2, fillOpacity: .55 })
        .bindPopup(`<b>${esc(t.city)}</b><br>` + ts.map(x => `${x.date.slice(0, 7)} · ${esc(x.event)}`).join('<br>')).addTo(map);
      return [t.lat, t.lon];
    });
    pts.length ? map.fitBounds(pts, { padding: [30, 30] }) : map.setView([45, 10], 2);
  }
})();
