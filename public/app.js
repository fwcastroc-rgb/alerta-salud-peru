let riskData = null;
let eessData = [];
let map = null;
let activeMarker = null;
let reachCircle = null;
let deferredPrompt = null;

const COLORS = {
  bajo: '#10b981',
  precaucion: '#f59e0b',
  alerta: '#ef4444'
};

function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) * Math.cos((lat2 * Math.PI) / 180) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function findNearestDistrict(lat, lon) {
  let nearestUbigeo = '150115';
  let minDist = Infinity;
  for (const [ubigeo, d] of Object.entries(riskData.distritos)) {
    const dist = haversineKm(lat, lon, d.lat, d.lon);
    if (dist < minDist) {
      minDist = dist;
      nearestUbigeo = ubigeo;
    }
  }
  return nearestUbigeo;
}

function findNearestEess(lat, lon) {
  if (!eessData.length) return null;
  let nearest = eessData[0];
  let minDist = Infinity;
  for (const item of eessData) {
    const dist = haversineKm(lat, lon, item.lat, item.lon);
    if (dist < minDist) {
      minDist = dist;
      nearest = { ...item, distKm: dist };
    }
  }
  return nearest;
}

function updateUIForPoint(lat, lon, forcedUbigeo = null) {
  const ubigeo = forcedUbigeo || findNearestDistrict(lat, lon);
  const d = riskData.distritos[ubigeo];
  if (!d) return;

  document.getElementById('districtSelector').value = ubigeo;
  document.getElementById('locationLabel').textContent = `${d.nombre}, ${d.provincia}`;
  document.getElementById('statusTitle').textContent = d.titulo;
  document.getElementById('statusDesc').textContent = d.resumen;

  const card = document.getElementById('statusCard');
  card.className = `status-card ${d.nivel}`;

  const vecinosTexto = d.vecinos && d.vecinos.length ? d.vecinos.join(', ') : 'Distritos colindantes inmediatos';
  document.getElementById('neighborsInfo').innerHTML = `<strong>Ámbito vecinal evaluado:</strong> ${vecinosTexto}`;

  const actionsList = document.getElementById('actionsList');
  actionsList.innerHTML = d.acciones
    .map((txt, idx) => `<li><span class="action-num">${idx + 1}</span><span>${txt}</span></li>`)
    .join('');

  const color = COLORS[d.nivel] || COLORS.precaucion;
  map.setView([lat, lon], 14);
  if (activeMarker) map.removeLayer(activeMarker);
  if (reachCircle) map.removeLayer(reachCircle);

  activeMarker = L.marker([lat, lon]).addTo(map).bindPopup(`<strong>${d.nombre}</strong><br>${d.titulo}`);
  reachCircle = L.circle([lat, lon], {
    radius: 1800,
    color,
    fillColor: color,
    fillOpacity: 0.18,
    weight: 2
  }).addTo(map);

  const eess = findNearestEess(lat, lon);
  if (eess) {
    const distLabel = eess.distKm < 1 ? `${Math.round(eess.distKm * 1000)} m` : `${eess.distKm.toFixed(1)} km`;
    document.getElementById('eessInfo').innerHTML = `<strong>${eess.nombre}</strong> (${eess.categoria})<br>${eess.direccion} · A aprox. <strong>${distLabel}</strong> de este punto.`;
    document.getElementById('eessMapLink').href = `https://www.google.com/maps/dir/?api=1&destination=${eess.lat},${eess.lon}`;
  }
}

function locateUser() {
  const fallback = riskData.distritos['150115'] || Object.values(riskData.distritos)[0];
  if (!navigator.geolocation) {
    updateUIForPoint(fallback.lat, fallback.lon, '150115');
    return;
  }
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      // Si la precisión es mayor a 15 km (típico de IP en PC), usar Lima como referencia inicial
      if (pos.coords.accuracy > 15000) {
        updateUIForPoint(fallback.lat, fallback.lon, '150115');
      } else {
        updateUIForPoint(pos.coords.latitude, pos.coords.longitude);
      }
    },
    () => updateUIForPoint(fallback.lat, fallback.lon, '150115'),
    { enableHighAccuracy: true, timeout: 7000 }
  );
}

async function loadDatasets() {
  const [riskRes, eessRes] = await Promise.all([
    fetch('/data/riesgo_peru.json', { cache: 'no-store' }),
    fetch('/data/eess_minsa.json', { cache: 'no-store' })
  ]);
  riskData = await riskRes.json();
  eessData = await eessRes.json();
  document.getElementById('lastUpdated').textContent = `Actualizado: ${riskData.actualizado}`;

  const selector = document.getElementById('districtSelector');
  selector.innerHTML = Object.entries(riskData.distritos)
    .sort((a, b) => a[1].nombre.localeCompare(b[1].nombre))
    .map(([ubigeo, d]) => `<option value="${ubigeo}">${d.nombre} (${d.departamento})</option>`)
    .join('');
}

async function initApp() {
  await loadDatasets();

  map = L.map('map', { zoomControl: false }).setView([-12.0653, -77.0311], 14);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap'
  }).addTo(map);

  map.on('click', (e) => updateUIForPoint(e.latlng.lat, e.latlng.lng));

  document.getElementById('districtSelector').addEventListener('change', (e) => {
    const d = riskData.distritos[e.target.value];
    if (d) updateUIForPoint(d.lat, d.lon, e.target.value);
  });

  document.getElementById('btnMyLocation').addEventListener('click', locateUser);
  locateUser();

  document.addEventListener('visibilitychange', async () => {
    if (document.visibilityState === 'visible') {
      await loadDatasets();
      const currentUbigeo = document.getElementById('districtSelector').value;
      const d = riskData.distritos[currentUbigeo];
      if (d) updateUIForPoint(d.lat, d.lon, currentUbigeo);
    }
  });
}

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js');
}

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;
  const banner = document.getElementById('installBanner');
  banner.style.display = 'flex';
  setTimeout(() => { banner.style.display = 'none'; }, 10000);
});

document.getElementById('btnInstallApp').addEventListener('click', async () => {
  if (!deferredPrompt) return;
  deferredPrompt.prompt();
  await deferredPrompt.userChoice;
  deferredPrompt = null;
  document.getElementById('installBanner').style.display = 'none';
});

initApp();
