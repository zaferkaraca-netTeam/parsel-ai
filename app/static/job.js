const jobId = window.PARSEL_JOB_ID;
const jobData = window.PARSEL_DATA;
const statusLabel = document.getElementById("job-status-label");
const progressPanel = document.getElementById("progress-panel");
const progressStep = document.getElementById("progress-step");
const errorPanel = document.getElementById("error-panel");
const errorText = document.getElementById("error-text");
const slowWarning = document.getElementById("slow-warning");
const startedAt = Date.now();
const statusText = { queued: "Sırada", running: "İşleniyor", done: "Tamamlandı", failed: "Hata" };

function showError(message) {
  const title = document.getElementById("job-title");
  if (title) title.textContent = "İş tamamlanamadı";
  if (errorPanel) errorPanel.classList.remove("hidden");
  if (errorText) errorText.textContent = message || "İşlem tamamlanamadı. Bilgileri kontrol edip tekrar deneyin.";
  if (progressPanel) progressPanel.classList.add("hidden");
  const badge = document.getElementById("job-status-badge");
  if (badge) badge.className = "status-badge failed";
  if (statusLabel) statusLabel.textContent = "Hata";
}

function showSlowWarning() {
  if (slowWarning) slowWarning.classList.remove("hidden");
}

function setStep(text) {
  if (progressStep) progressStep.textContent = text;
}

async function poll() {
  try {
    const response = await fetch(`/api/jobs/${jobId}`);
    const data = await response.json();
    if (statusLabel) statusLabel.textContent = statusText[data.status] || data.status;
    if (data.status === "done") {
      window.location.reload();
      return;
    }
    if (data.status === "failed") {
      showError(data.error_user || "İşlem tamamlanamadı. Bilgileri kontrol edip tekrar deneyin.");
      return;
    }
    if (Date.now() - startedAt > 180000) showSlowWarning();
    setStep(data.step || "İşleniyor…");
    setTimeout(poll, 1800);
  } catch (error) {
    setStep("Bağlantı yeniden kuruluyor…");
    setTimeout(poll, 3500);
  }
}

if (!jobData) {
  setTimeout(poll, 1200);
}

if (jobData) {
  setTimeout(() => {
    const fallback = document.querySelector(".map-fallback");
    const map = document.getElementById("parcel-map");
    if (fallback && map && !map.querySelector("*")) fallback.classList.add("show");
  }, 4000);
}

function initParcelMap() {
  if (!jobData) return;
  const container = document.getElementById("parcel-map");
  const fallback = document.querySelector(".map-fallback");
  if (!container || !window.google || !window.google.maps) {
    if (fallback) fallback.classList.add("show");
    return;
  }
  try {
    const center = { lat: jobData.geometry.center.lat, lng: jobData.geometry.center.lon };
    const map = new google.maps.Map(container, {
      center,
      zoom: 17,
      mapTypeId: "satellite",
      tilt: 0,
      streetViewControl: true,
      fullscreenControl: true,
      mapTypeControl: false,
      zoomControl: true,
    });
    const paths = (jobData.geometry.ring || []).map(([lon, lat]) => ({ lat, lng: lon }));
    const polygon = new google.maps.Polygon({
      paths,
      strokeColor: "#ff5b48",
      strokeOpacity: 1,
      strokeWeight: 3,
      fillColor: "#ff5b48",
      fillOpacity: 0.18,
    });
    polygon.setMap(map);
    const bounds = new google.maps.LatLngBounds();
    paths.forEach((point) => bounds.extend(point));
    if (!bounds.isEmpty()) map.fitBounds(bounds, 40);
    google.maps.event.addListenerOnce(map, "idle", () => {
      if (fallback) fallback.classList.remove("show");
    });
  } catch (error) {
    if (fallback) fallback.classList.add("show");
  }
}

function videoVariantKey(aspect, engine) {
  return engine === "mpt" ? aspect : `${aspect}:${engine}`;
}

function setVideoStatus(variantKey, text, progress, stage) {
  document.querySelectorAll("[data-video-box]").forEach((element) => {
    if (element.dataset.videoBox === variantKey) element.classList.remove("hidden");
  });
  document.querySelectorAll(".video-generate").forEach((element) => {
    if (element.dataset.variant === variantKey) element.hidden = true;
  });
  document.querySelectorAll("[data-video-state]").forEach((element) => {
    if (element.dataset.videoState === variantKey) element.textContent = text;
  });
  document.querySelectorAll("[data-video-bar]").forEach((element) => {
    if (element.dataset.videoBar === variantKey) element.style.width = `${progress || 0}%`;
  });
  document.querySelectorAll("[data-video-stage]").forEach((element) => {
    if (element.dataset.videoStage === variantKey && stage) element.textContent = stage;
  });
}

function progressStage(progress) {
  if (progress >= 90) return "Ses profili ve altyazı birleştiriliyor";
  if (progress >= 50) return "Video birleştiriliyor";
  if (progress >= 40) return "Görseller işleniyor";
  if (progress >= 10) return "Ses ve anlatım hazırlanıyor";
  return "Kuyruğa alındı";
}

async function pollVideo() {
  try {
    const response = await fetch(`/api/jobs/${jobId}`);
    const data = await response.json();
    const variants = (data.result && data.result.video_variants) || {};
    const pending = Object.entries(variants).filter(([, variant]) =>
      variant.status === "queued" || variant.status === "processing"
    );
    if (!pending.length) return;
    for (const [variantKey, variant] of pending) {
      if (variant.status === "done" || variant.status === "failed") {
        window.location.reload();
        return;
      }
      const stage = variant.message && variant.message !== "Video işleniyor"
        ? variant.message
        : progressStage(variant.progress || 0);
      setVideoStatus(variantKey, `${variant.progress || 0}%`, variant.progress || 0, stage);
    }
    setTimeout(pollVideo, 2500);
  } catch (error) {
    setTimeout(pollVideo, 4000);
  }
}

async function generateVideo(aspect, button, engine = "mpt") {
  if (button) button.disabled = true;
  const variantKey = videoVariantKey(aspect, engine);
  const stage = engine === "gemini"
    ? "Gemini senaryosu hazırlanıyor"
    : engine === "elevenlabs"
      ? "ElevenLabs sesi hazırlanıyor"
      : "Kuyruğa alındı";
  setVideoStatus(variantKey, "0%", 0, stage);
  try {
    const response = await fetch(`/api/jobs/${jobId}/video`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ aspect, engine, force: button?.dataset.force === "1" }),
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || "Video başlatılamadı.");
    }
    setVideoStatus(variantKey, "0%", 0, stage);
    setTimeout(pollVideo, 1800);
  } catch (error) {
    setVideoStatus(variantKey, "hata", 0, error.message || "Video başlatılamadı");
    if (button) button.disabled = false;
  }
}

document.querySelectorAll(".video-generate").forEach((button) => {
  button.addEventListener("click", () => generateVideo(button.dataset.aspect, button, button.dataset.engine || "mpt"));
});

if (jobData) {
  const initialVariants = (window.PARSEL_VIDEO_VARIANTS && Object.values(window.PARSEL_VIDEO_VARIANTS)) || [];
  if (initialVariants.some((variant) => variant.status === "queued" || variant.status === "processing")) {
    setTimeout(pollVideo, 1800);
  }
}
