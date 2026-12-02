(() => {
  let jwt = sessionStorage.getItem("audio_jwt") || "";

  function showToast(msg, isError) {
    const t = document.getElementById("toast");
    t.textContent = msg;
    t.className = isError ? "toast error" : "toast";
    setTimeout(() => { t.className = "toast hidden"; }, 3500);
  }

  function clearEl(el) {
    while (el.firstChild) el.removeChild(el.firstChild);
  }

  function appendRow(parent, left, right, cls, sub) {
    const row = document.createElement("div");
    row.className = "row-item";
    const top = document.createElement("div");
    top.className = "row-top";
    const l = document.createElement("span");
    l.textContent = left;
    const r = document.createElement("span");
    r.textContent = right;
    if (cls) r.className = cls;
    top.appendChild(l);
    top.appendChild(r);
    row.appendChild(top);
    if (sub) {
      const s = document.createElement("div");
      s.className = "row-sub";
      s.textContent = sub;
      row.appendChild(s);
    }
    parent.appendChild(row);
  }

  function updateAuthUI() {
    const st = document.getElementById("authStatus");
    if (jwt) {
      st.textContent = "FORENSICS VERIFIED";
      st.className = "pill pill-ready";
    } else {
      st.textContent = "OPERATOR LOCKED";
      st.className = "pill pill-locked";
    }
  }

  function drawSpectrum(bins, verdict) {
    const canvas = document.getElementById("spectrumCanvas");
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    ctx.fillStyle = "#080d17";
    ctx.fillRect(0, 0, w, h);

    const n = bins.length || 24;
    const gap = 4;
    const barW = Math.floor((w - 24 - gap * (n - 1)) / n);
    const barColor = verdict === "SYNTHETIC_DEEPFAKE" ? "#f43f5e" : "#10b981";

    for (let i = 0; i < n; i += 1) {
      const val = Math.max(0.04, Math.min(1.0, bins[i] || 0));
      const bh = Math.round(val * (h - 34));
      const x = 12 + i * (barW + gap);
      const y = h - 18 - bh;
      ctx.fillStyle = barColor;
      ctx.fillRect(x, y, barW, bh);
    }
  }

  function renderAnalysis(rep) {
    const badge = document.getElementById("verdictBadge");
    badge.textContent = `${rep.verdict} (${rep.deepfake_probability}%)`;
    badge.className = rep.verdict === "AUTHENTIC_HUMAN" ? "pill pill-ready" : "pill pill-locked";
    document.getElementById("sampleMetaBadge").textContent = `${rep.sample_rate} Hz • ${rep.duration_ms}ms`;

    drawSpectrum(rep.spectrum_bins || [], rep.verdict);

    const f = rep.features;
    const stats = document.getElementById("acousticStats");
    clearEl(stats);
    [
      `Centroid: ${f.spectral_centroid_hz} Hz`,
      `Pitch Jitter σ: ${f.centroid_jitter_hz} Hz`,
      `ZCR Var: ${f.zcr_variance}`,
      `Flatness: ${f.spectral_flatness}`,
      `HF Ratio: ${f.high_freq_energy_ratio}`,
      `Energy CV: ${f.energy_variation_cv}`,
    ].forEach((txt) => {
      const chip = document.createElement("div");
      chip.className = "stat-chip";
      chip.textContent = txt;
      stats.appendChild(chip);
    });

    const sigBox = document.getElementById("signalsList");
    clearEl(sigBox);
    (f.signals || []).forEach((s) => {
      appendRow(
        sigBox,
        s.signal,
        `${s.contribution}% anomaly weight`,
        "v-" + rep.verdict,
        `SHA-256: ${rep.sha256_digest.slice(0, 24)}...`
      );
    });
  }

  async function apiReq(url, opts = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    if (jwt) headers.Authorization = "Bearer " + jwt;
    const res = await fetch(url, Object.assign({}, opts, { headers }));
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || data.error || "Request failed " + res.status);
    return data;
  }

  function arrayBufToBase64(buf) {
    const bytes = new Uint8Array(buf);
    let bin = "";
    for (let i = 0; i < bytes.length; i += 1) {
      bin += String.fromCharCode(bytes[i]);
    }
    return btoa(bin);
  }

  async function loadHistory() {
    if (!jwt) return;
    try {
      const data = await apiReq("/api/analyses");
      const items = data.analyses || [];
      document.getElementById("kpiTotal").textContent = String(items.length);
      document.getElementById("kpiFakes").textContent = String(items.filter((x) => x.verdict === "SYNTHETIC_DEEPFAKE").length);
      if (items.length > 0) {
        document.getElementById("kpiCentroid").textContent = `${items[0].features.spectral_centroid_hz} Hz`;
        document.getElementById("kpiProb").textContent = `${items[0].deepfake_probability}%`;
      }

      const hBox = document.getElementById("historyList");
      clearEl(hBox);
      if (items.length === 0) {
        appendRow(hBox, "No audio samples audited yet", "READY", "v-AUTHENTIC_HUMAN", "");
      } else {
        items.forEach((a) => {
          appendRow(
            hBox,
            `${a.filename} (${a.sample_rate}Hz)`,
            `${a.verdict} (${a.deepfake_probability}%)`,
            "v-" + a.verdict,
            `SHA-256: ${a.sha256_digest.slice(0, 28)}... • ${a.created_at}`
          );
        });
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(tab.dataset.tab).classList.add("active");
    });
  });

  document.getElementById("authBtn").addEventListener("click", async () => {
    const key = document.getElementById("apiKeyInput").value.trim();
    if (!key) return showToast("Enter Audio Forensics Key", true);
    try {
      const res = await apiReq("/api/auth/session", { method: "POST", body: JSON.stringify({ api_key: key }) });
      jwt = res.token;
      sessionStorage.setItem("audio_jwt", jwt);
      document.getElementById("apiKeyInput").value = "";
      updateAuthUI();
      showToast("Authenticated as " + res.actor, false);
      await loadHistory();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("runProbeBtn").addEventListener("click", async () => {
    const profile = document.getElementById("probeProfile").value;
    try {
      const rep = await apiReq("/api/analyze/probe", {
        method: "POST",
        body: JSON.stringify({ profile, label: `${profile}_sample.wav` }),
      });
      renderAnalysis(rep);
      showToast(`${rep.verdict}: ${rep.deepfake_probability}%`, rep.verdict === "SYNTHETIC_DEEPFAKE");
      await loadHistory();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("wavUpload").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const buf = await file.arrayBuffer();
      const wavB64 = arrayBufToBase64(buf);
      const rep = await apiReq("/api/analyze/upload", {
        method: "POST",
        body: JSON.stringify({ filename: file.name, wav_base64: wavB64 }),
      });
      renderAnalysis(rep);
      showToast(`Analyzed ${file.name}: ${rep.verdict}`, rep.verdict === "SYNTHETIC_DEEPFAKE");
      await loadHistory();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("refreshBtn").addEventListener("click", loadHistory);
  updateAuthUI();
  drawSpectrum(new Array(24).fill(0.08), "AUTHENTIC_HUMAN");
  if (jwt) loadHistory();
})();
