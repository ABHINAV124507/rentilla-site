/* Rentilla orders map (admin): one pin per active order, coloured by what needs doing; nearby pins merge into
   rings that show the colour mix of an area. Hover a pin for its details, click for actions. Needs Leaflet + markercluster. */
window.RMap = (() => {
  const C = { complaint: "#d93025", late: "#e8710a", due: "#f0b400", out: "#1a73e8", await: "#7b4bb7", ok: "#1e8e3e" };
  const G = { complaint: "!", late: "₹", due: "₹", out: "➜", await: "•", ok: "✓" };
  const ORD = ["complaint", "late", "due", "out", "await", "ok"];
  const LBL = { complaint: "complaint open", late: "late payment", due: "payment due", out: "out for delivery", await: "awaiting delivery", ok: "paid up" };
  let map, cl, plain, vans, marks = {}, opts, el, pickCode = "", fitted = false, grouped = true;

  const pinSvg = (s, approx) => '<svg width="30" height="40" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 38.5S27.5 24.6 27.5 14.2A12.5 12.5 0 0 0 2.5 14.2C2.5 24.6 15 38.5 15 38.5Z" fill="' + C[s] + '"' +
    (approx ? ' fill-opacity=".75" stroke="#fff" stroke-width="2" stroke-dasharray="3 2.2"' : ' stroke="#fff" stroke-width="2"') + '/>' +
    '<text x="15" y="18.7" text-anchor="middle" font-size="12.5" font-weight="800" font-family="Inter,Arial,sans-serif" fill="' + (s === "due" ? "#3b2a00" : "#fff") + '">' + G[s] + '</text></svg>';
  const icon = (s, approx) => L.divIcon({ className: "rpin", html: pinSvg(s, approx), iconSize: [30, 40], iconAnchor: [15, 39], tooltipAnchor: [0, -34], popupAnchor: [0, -34] });
  const vanIcon = () => L.divIcon({ className: "rvan", iconSize: [36, 36], iconAnchor: [18, 18], tooltipAnchor: [0, -16],
    html: '<svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="16" fill="#0d2518" stroke="#fff" stroke-width="2.5"/>' +
      '<path d="M8.5 12.5h11.5v9.5H8.5zM20 15.5h4.3l3.2 3.4v3.1H20z" fill="#fff"/><circle cx="12.5" cy="23.2" r="2.1" fill="#7fd6a0"/><circle cx="23.6" cy="23.2" r="2.1" fill="#7fd6a0"/></svg>' });

  // tooltip/popup body built from text only (customer data is never parsed as HTML)
  function tip(lines) {
    const d = document.createElement("div"); d.className = "rtip";
    for (const [t, c] of lines) {
      const p = document.createElement(c === "h" ? "strong" : "div");
      if (c && c.startsWith("c-")) { const i = document.createElement("i"); i.style.background = C[c.slice(2)]; p.append(i); }
      else if (c && c !== "h") p.className = "t-" + c;
      p.append(document.createTextNode(t)); d.append(p);
    }
    return d;
  }
  function ring(k, n) {
    const R = 17, CI = 2 * Math.PI * R; let a = 0, s = "";
    for (const x of ORD) {
      const v = k[x] || 0; if (!v) continue; const len = v / n * CI;
      s += '<circle r="' + R + '" cx="22" cy="22" fill="none" stroke="' + C[x] + '" stroke-width="7" stroke-dasharray="' + len.toFixed(2) + " " + (CI - len).toFixed(2) +
        '" stroke-dashoffset="' + (-a).toFixed(2) + '" transform="rotate(-90 22 22)"/>'; a += len;
    }
    return '<span class="vh">' + n + ' orders here</span><svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true"><circle r="21" cx="22" cy="22" fill="#fff"/>' + s +
      '<text x="22" y="26.4" text-anchor="middle" font-size="13" font-weight="800" font-family="Inter,Arial,sans-serif" fill="#0d2518">' + n + "</text></svg>";
  }
  function summary(ms) {
    const k = {}, A = {};
    ms.forEach(m => { k[m.options.st] = (k[m.options.st] || 0) + 1; A[m.options.area] = (A[m.options.area] || 0) + 1; });
    const top = Object.entries(A).sort((a, b) => b[1] - a[1]).slice(0, 2).map(x => x[0]).join(", ");
    return [[ms.length + " orders · " + top, "h"]].concat(ORD.filter(s => k[s]).map(s => [k[s] + " " + LBL[s], "c-" + s]));
  }
  function label(m, text) { m.on("add", () => { const e = m.getElement(); if (e) e.setAttribute("aria-label", text); }); }
  function mkCluster() {
    const g = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 48, disableClusteringAtZoom: 15, spiderfyOnMaxZoom: true,
      iconCreateFunction: c => {
        const ms = c.getAllChildMarkers(), k = {}; ms.forEach(m => k[m.options.st] = (k[m.options.st] || 0) + 1);
        return L.divIcon({ className: "rclu", html: ring(k, ms.length), iconSize: [44, 44], iconAnchor: [22, 22] });
      } });
    g.on("clustermouseover", e => { e.layer.bindTooltip(tip(summary(e.layer.getAllChildMarkers())), { direction: "top", offset: [0, -20], className: "rtipw", opacity: 1 }).openTooltip(); });
    g.on("clustermouseout", e => { e.layer.closeTooltip(); e.layer.unbindTooltip(); });
    return g;
  }
  function popup(it) {
    const d = tip(it.tip), a = document.createElement("div"); a.className = "racts";
    const b = (t, f) => { const x = document.createElement("button"); x.type = "button"; x.textContent = t; x.addEventListener("click", f); a.append(x); };
    b("Open order", () => opts.onOpen(it.code));
    b(it.approx ? "Place exact pin" : "Move pin", () => { map.closePopup(); pick(it.code); if (opts.onPickStart) opts.onPickStart(it.code); });
    if (it.dir) { const l = document.createElement("a"); l.href = "https://www.google.com/maps/dir/?api=1&destination=" + it.dir[0] + "," + it.dir[1]; l.target = "_blank"; l.rel = "noopener"; l.textContent = "Directions"; a.append(l); }
    d.append(a); return d;
  }
  function pick(code) { pickCode = code || ""; el.classList.toggle("picking", !!pickCode); if (!pickCode && opts.onHidePick) opts.onHidePick(); }
  function update(d, o) {
    map.invalidateSize();
    const g = !o || o.grouped !== false;
    if (g !== grouped) { grouped = g; if (g) { map.removeLayer(plain); cl.addTo(map); } else { map.removeLayer(cl); plain.addTo(map); } }
    marks = {}; cl.clearLayers(); plain.clearLayers(); vans.clearLayers();
    const ms = [];
    d.items.forEach(it => {
      if (o && o.hidden && o.hidden.has(it.state)) return;
      const m = L.marker([it.lat, it.lng], { icon: icon(it.state, it.approx), st: it.state, area: it.area, riseOnHover: true });
      m.bindTooltip(tip(it.tip), { direction: "top", className: "rtipw", opacity: 1 });
      m.bindPopup(() => popup(it), { maxWidth: 290 });
      m.on("click", () => m.closeTooltip());
      label(m, it.code + ", " + LBL[it.state]);
      marks[it.code] = m; ms.push(m);
    });
    if (grouped) cl.addLayers(ms); else ms.forEach(m => plain.addLayer(m));
    d.vans.forEach(v => {
      if (v.trail && v.trail.length > 1) L.polyline(v.trail, { color: "#0d2518", weight: 3, opacity: .5, dashArray: "6 7" }).addTo(vans);
      const m = L.marker([v.lat, v.lng], { icon: vanIcon(), zIndexOffset: 1000 });
      m.bindTooltip(tip(v.tip), { direction: "top", className: "rtipw", opacity: 1 }); label(m, "Van: " + v.tip[0][0]);
      m.addTo(vans); marks["van:" + v.id] = m;
    });
    if (!fitted && ms.length) { map.fitBounds(L.latLngBounds(ms.map(m => m.getLatLng())).pad(.12), { maxZoom: 13 }); fitted = true; }
  }
  function fitTo(lls) {
    lls = lls.filter(Boolean); if (!lls.length) return;
    if (lls.length === 1) map.setView(lls[0], 15); else map.fitBounds(L.latLngBounds(lls).pad(.25), { maxZoom: 15 });
  }
  const api = {
    update, pick,
    fit: codes => fitTo(codes.map(c => marks[c] && marks[c].getLatLng())),
    fitRun: (id, codes) => fitTo(codes.map(c => marks[c] && marks[c].getLatLng()).concat([marks["van:" + id] && marks["van:" + id].getLatLng()])),
  };
  function mount(container, o) {
    el = container; opts = o || {};
    map = L.map(el, { scrollWheelZoom: true }).setView([28.61, 77.21], 10);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(map);
    cl = mkCluster(); plain = L.featureGroup(); vans = L.featureGroup().addTo(map); cl.addTo(map);
    map.on("click", e => { if (!pickCode) return; const c = pickCode; pick(""); opts.onPick(c, e.latlng.lat, e.latlng.lng); });
    return api;
  }
  return { mount };
})();
