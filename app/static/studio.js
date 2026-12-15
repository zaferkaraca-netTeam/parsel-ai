(function () {
  let studioData = window.STUDIO_DATA || {};
  const isShare = !!window.STUDIO_IS_SHARE;
  let hasParcel = !!(studioData.geometry && Array.isArray(studioData.ring) && studioData.ring.length >= 3);

  const $ = (id) => document.getElementById(id);
  const titleEl = $("studio-title");
  const subtitleEl = $("studio-subtitle");
  const emptyEl = $("studio-empty");
  const uploadStatus = $("upload-status");
  const tourStatus = $("tour-status");
  const topoStatus = $("topo-status");
  const shareStatus = $("share-status");
  const mapModeChip = $("map-mode-chip");
  const terrainToggle = $("toggle-terrain");
  const boundaryToggle = $("toggle-boundary");
  const pinToggle = $("toggle-pin");
  const speedInput = $("tour-speed");
  const speedLabel = $("tour-speed-label");

  function formatNumber(value, digits = 0) {
    if (!Number.isFinite(Number(value))) return "—";
    return Number(value).toLocaleString("tr-TR", { maximumFractionDigits: digits, minimumFractionDigits: digits });
  }

  function setText(id, text) {
    const element = $(id);
    if (element) element.textContent = text;
  }

  function setStatus(element, text, tone = "") {
    if (!element) return;
    element.textContent = text || "";
    element.className = "studio-status" + (tone ? " " + tone : "");
  }

  function updateUI() {
    if (titleEl) titleEl.textContent = studioData.title || (hasParcel ? "Parsel" : "Parselini 3D keşfet");
    if (subtitleEl) subtitleEl.textContent = studioData.subtitle || (hasParcel ? "Uydu görüntüsü, yükselti, parsel sınırı ve drone turu." : "Uydu görüntüsü, yükselti, parsel sınırı ve drone turu.");
    if (emptyEl) emptyEl.classList.toggle("studio-hidden", hasParcel);
    setText("stat-area", hasParcel && studioData.area_m2 ? formatNumber(studioData.area_m2) + " m²" : "—");
    setText("stat-perimeter", hasParcel && studioData.perimeter_m ? formatNumber(studioData.perimeter_m) + " m" : "—");
    setText("stat-vertices", hasParcel && studioData.vertex_count ? String(studioData.vertex_count) : "—");
    setText("stat-center", hasParcel && studioData.center ? `${Number(studioData.center.lat).toFixed(5)}, ${Number(studioData.center.lon).toFixed(5)}` : "—");
  }

  function updateModeChip() {
    if (!mapModeChip) return;
    mapModeChip.textContent = terrainToggle && terrainToggle.checked ? "3D ARAZİ AÇIK" : "2D GÖRÜNÜM";
  }

  updateUI();

  if (!window.maplibregl) {
    const container = $("studio-map");
    if (container) container.innerHTML = '<div class="studio-empty-hint"><div><h2>Harita yüklenemedi</h2><p>Tarayıcı 3D harita kütüphanesini yükleyemedi. Sayfayı yenilemeyi deneyin.</p></div></div>';
    return;
  }

  const defaultCenter = [32.85, 39.0];
  const initialCenter = hasParcel && studioData.center ? [studioData.center.lon, studioData.center.lat] : defaultCenter;
  const map = new maplibregl.Map({
    container: "studio-map",
    style: {
      version: 8,
      sources: {
        satellite: {
          type: "raster",
          tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
          tileSize: 256,
          maxzoom: 19,
          attribution: "Tiles &copy; Esri, Maxar, Earthstar Geographics"
        },
        terrain: {
          type: "raster-dem",
          tiles: ["https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x}/{y}.png"],
          encoding: "terrarium",
          tileSize: 256,
          maxzoom: 15,
          attribution: "Elevation &copy; AWS Terrain Tiles / Mapzen"
        }
      },
      layers: [{ id: "satellite", type: "raster", source: "satellite" }]
    },
    center: initialCenter,
    zoom: hasParcel ? 16.5 : 5.2,
    pitch: hasParcel ? 55 : 0,
    bearing: hasParcel ? -20 : 0,
    maxPitch: 85,
    preserveDrawingBuffer: true,
    antialias: true
  });

  window.__parselStudioMap = map;
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
  map.addControl(new maplibregl.ScaleControl({ maxWidth: 100, unit: "metric" }), "bottom-left");
  map.addControl(new maplibregl.FullscreenControl(), "top-right");
  map.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-right");

  const areaPin = document.createElement("div");
  areaPin.className = "studio-area-pin";
  areaPin.textContent = hasParcel && studioData.area_m2 ? formatNumber(studioData.area_m2) + " m²" : "m²";
  const marker = new maplibregl.Marker({ element: areaPin, anchor: "bottom" });
  if (hasParcel && studioData.center) marker.setLngLat([studioData.center.lon, studioData.center.lat]).addTo(map);
  if (pinToggle && !pinToggle.checked) areaPin.style.display = "none";

  let mapReady = false;
  let terrainEnabled = false;
  let tourTimer = null;
  let orbitFrame = null;
  let orbitRunning = false;

  function emptyCollection() {
    return { type: "FeatureCollection", features: [] };
  }

  function parcelCollection() {
    if (!hasParcel || !studioData.geojson) return emptyCollection();
    return { type: "FeatureCollection", features: [studioData.geojson] };
  }

  function cornersCollection() {
    if (!hasParcel || !Array.isArray(studioData.ring)) return emptyCollection();
    const ring = studioData.ring;
    const features = [];
    for (let i = 0; i < ring.length; i += 1) {
      if (i === ring.length - 1 && ring[0][0] === ring[i][0] && ring[0][1] === ring[i][1]) continue;
      features.push({
        type: "Feature",
        properties: { index: i + 1 },
        geometry: { type: "Point", coordinates: ring[i] }
      });
    }
    return { type: "FeatureCollection", features };
  }

  function setTerrain(enabled) {
    if (!mapReady) return;
    try {
      map.setTerrain(enabled ? { source: "terrain", exaggeration: 1.25 } : null);
      terrainEnabled = !!enabled;
      updateModeChip();
    } catch (error) {
      terrainEnabled = false;
      if (terrainToggle) terrainToggle.checked = false;
      updateModeChip();
    }
  }

  function updateMarker() {
    if (!marker) return;
    if (!hasParcel || !studioData.center) {
      if (marker._map) marker.remove();
      return;
    }
    marker.setLngLat([studioData.center.lon, studioData.center.lat]);
    areaPin.textContent = studioData.area_m2 ? formatNumber(studioData.area_m2) + " m²" : "m²";
    if (!marker._map) marker.addTo(map);
    areaPin.style.display = pinToggle && !pinToggle.checked ? "none" : "";
  }

  function setBoundaryVisibility(visible) {
    if (!mapReady) return;
    ["parcel-fill", "parcel-line", "parcel-corners-layer"].forEach((layer) => {
      if (map.getLayer(layer)) map.setLayoutProperty(layer, "visibility", visible ? "visible" : "none");
    });
  }

  function fitParcel(withPitch = true) {
    if (!hasParcel || !studioData.bounds) return;
    const bounds = studioData.bounds;
    map.fitBounds(
      [[bounds.west, bounds.south], [bounds.east, bounds.north]],
      { padding: 64, maxZoom: 17.8, duration: 900, pitch: withPitch ? 55 : 0, bearing: withPitch ? -20 : 0 }
    );
  }

  map.on("load", () => {
    mapReady = true;
    map.addSource("parcel", { type: "geojson", data: parcelCollection() });
    map.addSource("parcel-corners", { type: "geojson", data: cornersCollection() });
    map.addLayer({
      id: "parcel-fill",
      type: "fill",
      source: "parcel",
      paint: { "fill-color": "#ff5b48", "fill-opacity": 0.2 }
    });
    map.addLayer({
      id: "parcel-line",
      type: "line",
      source: "parcel",
      paint: { "line-color": "#ff5b48", "line-width": 3, "line-opacity": 0.98 }
    });
    map.addLayer({
      id: "parcel-corners-layer",
      type: "circle",
      source: "parcel-corners",
      paint: {
        "circle-radius": 4,
        "circle-color": "#ffb347",
        "circle-stroke-color": "#080d18",
        "circle-stroke-width": 1.5
      }
    });
    setTerrain(terrainToggle ? terrainToggle.checked : true);
    setBoundaryVisibility(boundaryToggle ? boundaryToggle.checked : true);
    updateMarker();
    if (hasParcel) fitParcel(true);
    updateModeChip();
  });

  function applyData(data) {
    if (!data || !data.geometry || !Array.isArray(data.ring)) return;
    studioData = Object.assign({}, studioData, data);
    hasParcel = true;
    window.STUDIO_DATA = studioData;
    updateUI();
    if (mapReady) {
      const parcelSource = map.getSource("parcel");
      const cornerSource = map.getSource("parcel-corners");
      if (parcelSource) parcelSource.setData(parcelCollection());
      if (cornerSource) cornerSource.setData(cornersCollection());
      updateMarker();
      fitParcel(true);
    }
  }

  function stopAnimation(message) {
    if (tourTimer) {
      clearTimeout(tourTimer);
      tourTimer = null;
    }
    if (orbitFrame) {
      cancelAnimationFrame(orbitFrame);
      orbitFrame = null;
    }
    orbitRunning = false;
    if (message) setStatus(tourStatus, message);
  }

  function startOrbit(initialBearing = 0) {
    stopAnimation("");
    if (!hasParcel || !studioData.center) {
      setStatus(tourStatus, "Önce bir parsel seçin veya yükleyin.", "error");
      return;
    }
    const center = [studioData.center.lon, studioData.center.lat];
    const speed = Math.max(0.25, Number(speedInput ? speedInput.value : 1) || 1);
    let angle = initialBearing;
    let last = performance.now();
    map.easeTo({ center, zoom: 17.1, pitch: 62, bearing: angle, duration: 900 });
    setStatus(tourStatus, "360° dönüş başladı.");
    tourTimer = setTimeout(() => {
      orbitRunning = true;
      const tick = (timestamp) => {
        if (!orbitRunning) return;
        const delta = Math.min(0.1, (timestamp - last) / 1000);
        last = timestamp;
        angle = (angle + 16 * speed * delta) % 360;
        map.jumpTo({ center, zoom: 17.1, pitch: 62, bearing: angle });
        orbitFrame = requestAnimationFrame(tick);
      };
      orbitFrame = requestAnimationFrame(tick);
    }, 950);
  }

  function startDroneTour() {
    stopAnimation("");
    if (!hasParcel || !studioData.center) {
      setStatus(tourStatus, "Önce bir parsel seçin veya yükleyin.", "error");
      return;
    }
    const center = [studioData.center.lon, studioData.center.lat];
    setStatus(tourStatus, "Sinematik tur başlıyor…");
    map.easeTo({ center, zoom: 13.2, pitch: 0, bearing: -25, duration: 1500 });
    tourTimer = setTimeout(() => {
      map.easeTo({ center, zoom: 17.0, pitch: 58, bearing: 0, duration: 1800 });
      tourTimer = setTimeout(() => startOrbit(0), 1900);
    }, 1650);
  }

  const tourStart = $("tour-start");
  const orbitStart = $("orbit-start");
  const tourStop = $("tour-stop");
  const focusBtn = $("focus-btn");
  const resetNorth = $("reset-north");
  if (tourStart) tourStart.addEventListener("click", startDroneTour);
  if (orbitStart) orbitStart.addEventListener("click", () => startOrbit(0));
  if (tourStop) tourStop.addEventListener("click", () => stopAnimation("Tur durduruldu."));
  if (focusBtn) focusBtn.addEventListener("click", () => {
    stopAnimation("Parsel odaklandı.");
    fitParcel(true);
  });
  if (resetNorth) resetNorth.addEventListener("click", () => {
    map.easeTo({ bearing: 0, pitch: 45, duration: 650 });
  });
  if (speedInput && speedLabel) {
    speedInput.addEventListener("input", () => {
      speedLabel.textContent = Number(speedInput.value).toFixed(1) + "x";
    });
  }

  if (terrainToggle) {
    terrainToggle.addEventListener("change", () => {
      setTerrain(terrainToggle.checked);
      if (terrainToggle.checked) map.easeTo({ pitch: Math.max(map.getPitch(), 45), duration: 500 });
    });
  }
  if (boundaryToggle) boundaryToggle.addEventListener("change", () => setBoundaryVisibility(boundaryToggle.checked));
  if (pinToggle) pinToggle.addEventListener("change", () => {
    areaPin.style.display = pinToggle.checked ? "" : "none";
  });

  function haversine(a, b) {
    const radius = 6371000;
    const toRad = (value) => (value * Math.PI) / 180;
    const dLat = toRad(b[1] - a[1]);
    const dLon = toRad(b[0] - a[0]);
    const lat1 = toRad(a[1]);
    const lat2 = toRad(b[1]);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
    return 2 * radius * Math.asin(Math.sqrt(h));
  }

  function resampleRing(ring, count) {
    const points = ring.slice();
    if (points.length > 1 && points[0][0] === points[points.length - 1][0] && points[0][1] === points[points.length - 1][1]) {
      points.pop();
    }
    if (points.length < 3) return points;
    const closed = points.concat([points[0]]);
    const lengths = [];
    let total = 0;
    for (let i = 0; i < closed.length - 1; i += 1) {
      const length = haversine(closed[i], closed[i + 1]);
      lengths.push(length);
      total += length;
    }
    if (total <= 0) return points;
    const result = [];
    for (let step = 0; step < count; step += 1) {
      let target = (total * step) / count;
      let index = 0;
      while (index < lengths.length - 1 && target > lengths[index]) {
        target -= lengths[index];
        index += 1;
      }
      const ratio = lengths[index] > 0 ? target / lengths[index] : 0;
      const a = closed[index];
      const b = closed[index + 1] || a;
      result.push([a[0] + (b[0] - a[0]) * ratio, a[1] + (b[1] - a[1]) * ratio]);
    }
    result.push(result[0]);
    return result;
  }

  function renderTopography(samples, elevations) {
    const valid = elevations.filter((value) => typeof value === "number" && Number.isFinite(value));
    if (valid.length < 3) {
      setStatus(topoStatus, "Arazi yükseklik verisi henüz hazır değil. 3D araziyi açıp tekrar deneyin.", "error");
      return;
    }
    const min = Math.min(...valid);
    const max = Math.max(...valid);
    const average = valid.reduce((sum, value) => sum + value, 0) / valid.length;
    let ascent = 0;
    let descent = 0;
    let maxGrade = 0;
    let totalDistance = 0;
    for (let i = 1; i < samples.length; i += 1) {
      const distance = haversine(samples[i - 1], samples[i]);
      const previous = elevations[i - 1];
      const current = elevations[i];
      if (typeof previous === "number" && typeof current === "number" && distance > 0.2) {
        const change = current - previous;
        if (change > 0) ascent += change;
        else descent += -change;
        maxGrade = Math.max(maxGrade, Math.abs(change) / distance * 100);
        totalDistance += distance;
      }
    }
    const result = $("topo-result");
    if (result) {
      result.classList.remove("hidden", "studio-hidden");
      result.innerHTML = `
        <div class="studio-topo-grid">
          <div><span>En düşük</span><strong>${formatNumber(min, 1)} m</strong></div>
          <div><span>En yüksek</span><strong>${formatNumber(max, 1)} m</strong></div>
          <div><span>Ortalama</span><strong>${formatNumber(average, 1)} m</strong></div>
          <div><span>Yükselti farkı</span><strong>${formatNumber(max - min, 1)} m</strong></div>
          <div><span>Tırmanış / iniş</span><strong>${formatNumber(ascent, 1)} / ${formatNumber(descent, 1)} m</strong></div>
          <div><span>Maks. eğim</span><strong>${formatNumber(maxGrade, 1)}%</strong></div>
        </div>
        ${renderProfileSvg(elevations)}
      `;
    }
    setStatus(topoStatus, `Çevre boyunca ${valid.length} noktadan yükseklik örneklendi (${formatNumber(totalDistance)} m).`, "ok");
  }

  function renderProfileSvg(elevations) {
    const valid = elevations.map((value) => (typeof value === "number" && Number.isFinite(value) ? value : null));
    const values = valid.filter((value) => value !== null);
    if (values.length < 2) return "";
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = Math.max(1, max - min);
    const width = 300;
    const height = 88;
    const padding = 10;
    const points = [];
    let lastValue = values[0];
    valid.forEach((value, index) => {
      if (value !== null) lastValue = value;
      const x = padding + (index / Math.max(1, valid.length - 1)) * (width - padding * 2);
      const y = height - padding - ((lastValue - min) / span) * (height - padding * 2);
      points.push(`${x.toFixed(1)},${y.toFixed(1)}`);
    });
    const area = `M ${padding},${height - padding} L ${points.join(" L ")} L ${width - padding},${height - padding} Z`;
    return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Yükseklik profili"><path d="${area}" fill="rgba(255,91,72,.2)"/><polyline points="${points.join(" ")}" fill="none" stroke="#ff5b48" stroke-width="2"/><text x="${padding}" y="12" fill="#8fa1bb" font-size="9">${formatNumber(max, 1)} m</text><text x="${padding}" y="${height - 3}" fill="#8fa1bb" font-size="9">${formatNumber(min, 1)} m</text></svg>`;
  }

  function analyzeTopography() {
    if (!hasParcel) {
      setStatus(topoStatus, "Önce bir parsel seçin veya yükleyin.", "error");
      return;
    }
    if (terrainToggle && !terrainToggle.checked) {
      terrainToggle.checked = true;
      setTerrain(true);
    }
    setStatus(topoStatus, "Yükseklikler hesaplanıyor…");
    const button = $("topo-btn");
    if (button) button.disabled = true;
    let finished = false;
    const run = () => {
      if (finished) return;
      finished = true;
      const ring = studioData.ring || [];
      const samples = resampleRing(ring, 36);
      const elevations = samples.map((point) => {
        try {
          const elevation = map.queryTerrainElevation(point);
          return typeof elevation === "number" && Number.isFinite(elevation) ? elevation : null;
        } catch (error) {
          return null;
        }
      });
      renderTopography(samples, elevations);
      if (button) button.disabled = false;
    };
    map.once("idle", () => setTimeout(run, 250));
    setTimeout(run, 2800);
  }

  const topoButton = $("topo-btn");
  if (topoButton) topoButton.addEventListener("click", analyzeTopography);

  const pngButton = $("png-btn");
  if (pngButton) pngButton.addEventListener("click", () => {
    setStatus(shareStatus, "PNG hazırlanıyor…");
    map.once("idle", () => {
      map.getCanvas().toBlob((blob) => {
        if (!blob) {
          setStatus(shareStatus, "PNG oluşturulamadı.", "error");
          return;
        }
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        const name = (studioData.title || "parsel-3d").toLocaleLowerCase("tr").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
        link.href = url;
        link.download = `${name || "parsel-3d"}.png`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
        setStatus(shareStatus, "PNG indirildi.", "ok");
      }, "image/png");
    });
    map.triggerRepaint();
  });

  function showShareLink(url) {
    const wrap = $("share-link-wrap");
    if (!wrap) return;
    wrap.innerHTML = "";
    const link = document.createElement("a");
    link.className = "studio-share-link";
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = url;
    wrap.appendChild(link);
  }

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
    return false;
  }

  const shareButton = $("share-btn");
  if (shareButton) {
    shareButton.addEventListener("click", async () => {
      if (!hasParcel) {
        setStatus(shareStatus, "Önce bir parsel seçin veya yükleyin.", "error");
        return;
      }
      shareButton.disabled = true;
      setStatus(shareStatus, "Paylaşım linki oluşturuluyor…");
      try {
        const response = await fetch("/api/studio/share", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: studioData.title || "Parsel",
            subtitle: studioData.subtitle || "",
            geometry: studioData.geometry
          })
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(payload.detail || "Paylaşım linki oluşturulamadı.");
        showShareLink(payload.url);
        const copied = await copyText(payload.url).catch(() => false);
        setStatus(shareStatus, copied ? "Paylaşım linki oluşturuldu ve kopyalandı." : "Paylaşım linki oluşturuldu; aşağıdan açabilirsiniz.", "ok");
      } catch (error) {
        setStatus(shareStatus, error.message || "Paylaşım linki oluşturulamadı.", "error");
      } finally {
        shareButton.disabled = false;
      }
    });
  }

  const copyLinkButton = $("copy-link-btn");
  if (copyLinkButton) {
    copyLinkButton.addEventListener("click", async () => {
      const copied = await copyText(window.location.href).catch(() => false);
      setStatus(shareStatus, copied ? "Bağlantı kopyalandı." : "Bağlantıyı adres çubuğundan kopyalayabilirsiniz.", copied ? "ok" : "");
    });
  }
  if (isShare) {
    const wrap = $("share-link-wrap");
    if (wrap) {
      const link = document.createElement("a");
      link.className = "studio-share-link";
      link.href = window.location.href;
      link.textContent = window.location.href;
      wrap.appendChild(link);
    }
  }

  const uploadForm = $("studio-upload-form");
  if (uploadForm) {
    uploadForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const fileInput = $("studio-file");
      const file = fileInput && fileInput.files ? fileInput.files[0] : null;
      if (!file) {
        setStatus(uploadStatus, "Önce bir dosya seçin.", "error");
        return;
      }
      const button = uploadForm.querySelector("button[type=submit]");
      if (button) button.disabled = true;
      setStatus(uploadStatus, "Dosya okunuyor ve 3D geometri hazırlanıyor…");
      try {
        const formData = new FormData();
        formData.append("file", file);
        const response = await fetch("/api/studio/parse", { method: "POST", body: formData });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(payload.detail || "Dosya okunamadı.");
        applyData(payload);
        if (fileInput) fileInput.value = "";
        setStatus(uploadStatus, `${payload.title || file.name} yüklendi · ${formatNumber(payload.area_m2)} m²`, "ok");
      } catch (error) {
        setStatus(uploadStatus, error.message || "Dosya okunamadı.", "error");
      } finally {
        if (button) button.disabled = false;
      }
    });
  }

  const jobSelect = $("studio-job-select");
  if (jobSelect) {
    jobSelect.addEventListener("change", () => {
      if (jobSelect.value) window.location.href = `/studio?job=${encodeURIComponent(jobSelect.value)}`;
      else window.location.href = "/studio";
    });
  }
})();
