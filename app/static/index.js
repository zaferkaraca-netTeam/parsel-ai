const $ = (id) => document.getElementById(id);

const statusBox = $("form-status");
const parcelForm = $("parcel-form");
const coordForm = $("coord-form");

function setStatus(text, kind = "") {
  if (!statusBox) return;
  statusBox.textContent = text || "";
  statusBox.className = `form-status ${kind}`;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  return response.json();
}

function fillSelect(select, items, placeholder) {
  select.innerHTML = "";
  const first = document.createElement("option");
  first.value = "";
  first.textContent = placeholder;
  select.appendChild(first);
  for (const item of items) {
    const option = document.createElement("option");
    option.value = item.id;
    option.textContent = item.name;
    select.appendChild(option);
  }
  select.disabled = false;
}

async function loadProvinces() {
  const select = $("il");
  try {
    const data = await api("/api/geo/provinces");
    fillSelect(select, data.items, "İl seç");
    const istanbul = data.items.find((item) => item.name.toLowerCase().includes("stanbul"));
    if (istanbul) {
      select.value = istanbul.id;
      await loadDistricts();
    }
  } catch (error) {
    select.innerHTML = '<option value="">İl listesi alınamadı</option>';
    setStatus(error.message, "error");
  }
}

async function loadDistricts() {
  const il = $("il").value;
  const ilce = $("ilce");
  const mahalle = $("mahalle");
  ilce.innerHTML = '<option value="">Yükleniyor…</option>';
  ilce.disabled = true;
  mahalle.innerHTML = '<option value="">Önce ilçe seç</option>';
  mahalle.disabled = true;
  if (!il) return;
  try {
    const data = await api(`/api/geo/districts/${il}`);
    fillSelect(ilce, data.items, "İlçe seç");
  } catch (error) {
    ilce.innerHTML = '<option value="">İlçe listesi alınamadı</option>';
    setStatus(error.message, "error");
  }
}

async function loadNeighborhoods() {
  const ilce = $("ilce").value;
  const mahalle = $("mahalle");
  mahalle.innerHTML = '<option value="">Yükleniyor…</option>';
  mahalle.disabled = true;
  if (!ilce) return;
  try {
    const data = await api(`/api/geo/neighborhoods/${ilce}`);
    fillSelect(mahalle, data.items, "Mahalle seç");
  } catch (error) {
    mahalle.innerHTML = '<option value="">Mahalle listesi alınamadı</option>';
    setStatus(error.message, "error");
  }
}

async function submitJob(payload, button) {
  const original = button.innerHTML;
  button.disabled = true;
  button.innerHTML = "Üretim başlatılıyor…";
  setStatus("İş oluşturuluyor…");
  try {
    const data = await api("/api/jobs", { method: "POST", body: JSON.stringify(payload) });
    setStatus("İş oluşturuldu, yönlendiriliyorsun…", "success");
    window.location.href = data.url;
  } catch (error) {
    setStatus(error.message, "error");
    button.disabled = false;
    button.innerHTML = original;
  }
}

$("il").addEventListener("change", loadDistricts);
$("ilce").addEventListener("change", loadNeighborhoods);

parcelForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const payload = {
    il_id: $("il").value,
    ilce_id: $("ilce").value,
    mahalle_id: $("mahalle").value,
    il: $("il").selectedOptions[0]?.textContent || undefined,
    ilce: $("ilce").selectedOptions[0]?.textContent || undefined,
    mahalle: $("mahalle").selectedOptions[0]?.textContent || undefined,
    ada: $("ada").value.trim(),
    parsel: $("parsel").value.trim(),
    building_name: ($("building_name")?.value || "").trim() || undefined,
    price: ($("price")?.value || "").trim() || undefined,
  };
  if (!payload.mahalle_id || !payload.ada || !payload.parsel) {
    setStatus("İl, ilçe, mahalle, ada ve parsel zorunludur.", "error");
    return;
  }
  submitJob(payload, parcelForm.querySelector("button[type=submit]"));
});

coordForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const lat = Number($("lat").value.replace(",", "."));
  const lon = Number($("lon").value.replace(",", "."));
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
    setStatus("Geçerli enlem ve boylam gir.", "error");
    return;
  }
  submitJob({ lat, lon, building_name: ($("building_name")?.value || "").trim() || undefined, price: ($("price")?.value || "").trim() || undefined }, coordForm.querySelector("button[type=submit]"));
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((item) => item.classList.remove("active"));
    tab.classList.add("active");
    const isParcel = tab.dataset.tab === "parcel";
    parcelForm.classList.toggle("hidden", !isParcel);
    coordForm.classList.toggle("hidden", isParcel);
    setStatus("");
  });
});

loadProvinces();

let pickMap = null;
let pickMarker = null;

function setPickedLocation(lat, lon, moveMap = true) {
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
  $("lat").value = lat.toFixed(7);
  $("lon").value = lon.toFixed(7);
  if (pickMap) {
    const position = { lat, lng: lon };
    if (pickMarker) pickMarker.setPosition(position);
    else pickMarker = new google.maps.Marker({ position, map: pickMap });
    if (moveMap) {
      pickMap.setCenter(position);
      if (pickMap.getZoom() < 15) pickMap.setZoom(17);
    }
  }
}

function initLocationPicker() {
  const element = $("pick-map");
  if (!element || !window.google || !window.google.maps) return;
  pickMap = new google.maps.Map(element, {
    center: { lat: 39.0, lng: 35.0 },
    zoom: 5,
    mapTypeId: "hybrid",
    streetViewControl: false,
    fullscreenControl: false,
    mapTypeControl: false,
    gestureHandling: "greedy",
    clickableIcons: false,
  });
  pickMap.addListener("click", (event) => {
    setPickedLocation(event.latLng.lat(), event.latLng.lng());
    setStatus("Haritadan konum seçildi.", "success");
  });
}
window.initLocationPicker = initLocationPicker;

const locationButton = $("use-location");
if (locationButton) {
  locationButton.addEventListener("click", () => {
    if (!navigator.geolocation) {
      setStatus("Tarayıcı konum servisini desteklemiyor.", "error");
      return;
    }
    locationButton.disabled = true;
    locationButton.textContent = "Konum alınıyor…";
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setPickedLocation(position.coords.latitude, position.coords.longitude);
        setStatus("Konumunuz alındı; koordinatları kontrol edip üretebilirsiniz.", "success");
        locationButton.disabled = false;
        locationButton.textContent = "Konumumu kullan";
      },
      (error) => {
        const message = error.code === error.PERMISSION_DENIED
          ? "Konum izni verilmedi. Tarayıcı ayarlarından izin verebilir veya koordinat girebilirsiniz."
          : "Konum alınamadı. Haritadan seçebilir veya koordinat girebilirsiniz.";
        setStatus(message, "error");
        locationButton.disabled = false;
        locationButton.textContent = "Konumumu kullan";
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
    );
  });
}

// Koordinat sekmesi açılınca gizli başlatılan haritanın boyutunu düzelt.
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    if (tab.dataset.tab === "coord" && pickMap && window.google && window.google.maps) {
      setTimeout(() => google.maps.event.trigger(pickMap, "resize"), 30);
    }
  });
});
