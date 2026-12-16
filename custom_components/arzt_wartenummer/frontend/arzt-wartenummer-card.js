// Arzt-Wartenummer – Scan-Karte (wird von der Integration automatisch geladen)
// Karte: type: custom:arzt-wartenummer-card
// Optional: entity: sensor.arzt_wartenummer_<person>_personen_vor_mir
//           (ohne Angabe: Sensor des angemeldeten Benutzers)
// Autostart des Scanners: Dashboard-URL mit ?scan=1 öffnen.

const RE_TICKET = /https?:\/\/[^\s]*oxygenq\.com\/t\/[A-Za-z0-9]+/;
const PASTELL = { info: "#B8D8EE", bald: "#F6D9A8" };
const uhr = (d) => d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });

class ArztWartenummerCard extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, min_rows: 4 };
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
    if (!this._autoChecked) {
      this._autoChecked = true;
      const params = new URLSearchParams(window.location.search);
      if (params.get("scan") === "1") {
        params.delete("scan");
        const qs = params.toString();
        history.replaceState(history.state, "", window.location.pathname + (qs ? "?" + qs : "") + window.location.hash);
        setTimeout(() => this._scan(), 400);
      }
    }
  }

  get _sensorId() {
    if (!this._hass) return undefined;
    if (this._config.entity) return this._config.entity;
    const uid = this._hass.user && this._hass.user.id;
    return Object.keys(this._hass.states).find((id) => {
      const a = this._hass.states[id].attributes || {};
      return id.startsWith("sensor.") && a.integration === "arzt_wartenummer" && a.user_id === uid;
    });
  }

  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `
        <style>
          :host { --arzt-primary: var(--primary-color); }
          ha-card {
            padding: 16px; border: none; box-shadow: none;
            border-radius: var(--ha-card-border-radius, 24px);
            background: color-mix(in srgb, var(--arzt-primary) 10%, var(--card-background-color, #fff));
          }
          .kopf { display: flex; align-items: center; gap: 12px; }
          .symbol {
            width: 40px; height: 40px; border-radius: 50%; flex: none;
            display: flex; align-items: center; justify-content: center;
            background: color-mix(in srgb, var(--arzt-primary) 18%, transparent); color: var(--arzt-primary);
          }
          .titel { font-weight: 600; font-size: 16px; color: var(--primary-text-color); }
          .unter { font-size: 13px; color: var(--secondary-text-color); margin-top: 2px; }
          .zahlen { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 16px; }
          .zahl { border-radius: 16px; padding: 10px 12px; background: var(--card-background-color, #fff); }
          .label { font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
          .wert { font-size: 22px; font-weight: 600; color: var(--primary-text-color); margin-top: 4px; line-height: 1.1; }
          .wert.gross { font-size: 30px; color: var(--arzt-primary); }
          .klein { font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
          .chip { display: inline-flex; align-items: center; gap: 6px; margin-top: 12px; padding: 6px 12px; border-radius: 999px; font-size: 13px; font-weight: 500; color: #1f2933; }
          .chip ha-icon { --mdc-icon-size: 16px; }
          .leer { margin-top: 12px; font-size: 14px; color: var(--secondary-text-color); }
          .knopf {
            margin-top: 16px; width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;
            border: none; border-radius: 999px; padding: 14px; font-size: 15px; font-weight: 600; cursor: pointer;
            background: var(--arzt-primary); color: var(--text-primary-color, #fff); font-family: inherit;
          }
          .neben { margin-top: 8px; width: 100%; border: none; border-radius: 999px; padding: 10px; cursor: pointer; background: transparent; color: var(--secondary-text-color); font-size: 13px; font-family: inherit; }
          .meldung { margin-top: 6px; font-size: 13px; text-align: center; color: var(--secondary-text-color); min-height: 1em; }
          [hidden] { display: none !important; }
        </style>
        <ha-card>
          <div class="kopf">
            <div class="symbol"><ha-icon icon="mdi:doctor"></ha-icon></div>
            <div style="flex:1; min-width:0">
              <div class="titel">Arzt-Wartenummer</div>
              <div class="unter" id="unter"></div>
            </div>
          </div>
          <div class="zahlen" id="zahlen" hidden>
            <div class="zahl"><div class="label">Vor dir</div><div class="wert gross" id="vor"></div></div>
            <div class="zahl"><div class="label">Zuletzt</div><div class="wert" id="zuletzt"></div><div class="klein" id="zuletztZeit"></div></div>
            <div class="zahl"><div class="label">Dran ca.</div><div class="wert" id="dran"></div><div class="klein" id="dranMin"></div></div>
          </div>
          <div class="chip" id="chip" hidden></div>
          <div class="leer" id="leer" hidden>Keine aktive Wartenummer. QR-Code auf dem Wartezettel scannen oder den Link an die Home-Assistant-App teilen.</div>
          <button class="knopf" id="scan"><ha-icon icon="mdi:qrcode-scan"></ha-icon><span>QR-Code scannen</span></button>
          <button class="neben" id="clip">Link aus Zwischenablage einfügen</button>
          <button class="neben" id="ende" hidden>Wartenummer beenden</button>
          <div class="meldung" id="meldung"></div>
        </ha-card>`;
      this.shadowRoot.getElementById("scan").addEventListener("click", () => this._scan());
      this.shadowRoot.getElementById("ende").addEventListener("click", () => this._beenden());
      this.shadowRoot.getElementById("clip").addEventListener("click", () => this._ausZwischenablage());
    }
    const $ = (id) => this.shadowRoot.getElementById(id);
    const id = this._sensorId;
    const s = id ? this._hass.states[id] : undefined;
    if (!s) {
      $("unter").textContent = "Für diesen Benutzer ist keine Wartenummer eingerichtet.";
      for (const k of ["zahlen", "chip", "leer", "ende"]) $(k).hidden = true;
      return;
    }
    const a = s.attributes;
    const name = (a.person && this._hass.states[a.person] && this._hass.states[a.person].attributes.friendly_name) || "";
    const aktiv = !!(a.link && RE_TICKET.test(a.link));
    const daten = aktiv && !["unknown", "unavailable"].includes(s.state);

    $("ende").hidden = !aktiv;
    $("leer").hidden = aktiv;
    $("zahlen").hidden = !daten;
    $("chip").hidden = !daten;
    $("scan").querySelector("span").textContent = aktiv ? "Neue Nummer scannen" : "QR-Code scannen";

    if (!aktiv) {
      $("unter").textContent = name;
      return;
    }
    if (!daten) {
      $("unter").textContent = `${name} · wird geladen …`;
      return;
    }
    $("unter").textContent = `${name} · Nummer ${a.ticket || "?"}`;
    $("vor").textContent = s.state;
    $("zuletzt").textContent = a.last_call || "–";
    $("zuletztZeit").textContent = a.last_call_time ? `um ${uhr(new Date(a.last_call_time))} Uhr` : "";
    if (a.eta_minutes != null) {
      $("dran").textContent = uhr(new Date(Date.now() + a.eta_minutes * 60000));
      const h = Math.floor(a.eta_minutes / 60), m = a.eta_minutes % 60;
      $("dranMin").textContent = `in ${h > 0 ? h + " Std. " : ""}${m} Min.`;
    } else {
      $("dran").textContent = "–";
      $("dranMin").textContent = "";
    }
    const chip = $("chip");
    const los = Number(a.losgehen_min || 0);
    if (a.eta_minutes != null && los > 0 && a.eta_minutes <= los) {
      chip.style.background = PASTELL.bald;
      chip.innerHTML = `<ha-icon icon="mdi:walk"></ha-icon><span>Zeit loszugehen</span>`;
    } else {
      chip.style.background = PASTELL.info;
      const mpp = a.minutes_per_patient != null ? `${String(a.minutes_per_patient).replace(".", ",")} Min. pro Patient` : "Schätzung folgt";
      chip.innerHTML = `<ha-icon icon="mdi:information-outline"></ha-icon><span>${mpp}</span>`;
    }
  }

  _meldung(t) {
    const el = this.shadowRoot && this.shadowRoot.getElementById("meldung");
    if (el) el.textContent = t || "";
  }

  async _ausZwischenablage() {
    let url = "";
    try {
      url = await navigator.clipboard.readText();
    } catch (e) {
      url = window.prompt("Link der Wartenummer einfügen:") || "";
    }
    if (url) this._uebernehmen(url.trim());
  }

  async _uebernehmen(url) {
    const m = (url || "").match(RE_TICKET);
    if (!m) {
      this._meldung("Das war kein Oxygen.queue-QR-Code.");
      return false;
    }
    try {
      await this._hass.callService("arzt_wartenummer", "uebernehmen", { url: m[0], entity_id: [this._sensorId] });
      this._meldung("Wartenummer übernommen ✔");
      return true;
    } catch (e) {
      this._meldung("Fehler: " + (e && e.message ? e.message : e));
      return false;
    }
  }

  async _beenden() {
    try {
      await this._hass.callService("arzt_wartenummer", "beenden", { entity_id: [this._sensorId] });
      this._meldung("Wartenummer beendet.");
    } catch (e) {
      this._meldung("Fehler: " + (e && e.message ? e.message : e));
    }
  }

  _scan() {
    if (!this._sensorId) {
      this._meldung("Für diesen Benutzer ist keine Wartenummer eingerichtet.");
      return;
    }
    return this._kameraScanner();
  }

  async _kameraScanner() {
    if (this._scanLaeuft) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      this._meldung("Kamera hier nicht verfügbar – bitte über die Home-Assistant-App (https) öffnen.");
      return;
    }
    this._scanLaeuft = true;
    const ov = document.createElement("div");
    ov.style.cssText = "position:fixed;inset:0;z-index:99999;background:#000;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:Roboto,sans-serif";
    ov.innerHTML = `
      <video playsinline muted autoplay style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover"></video>
      <div style="position:relative;width:min(70vw,300px);aspect-ratio:1;border:3px solid rgba(255,255,255,.9);border-radius:24px;box-shadow:0 0 0 9999px rgba(0,0,0,.45)"></div>
      <div class="txt" style="position:relative;margin-top:24px;color:#fff;font-size:15px;text-align:center;padding:0 24px">QR-Code vom Wartezettel in den Rahmen halten</div>
      <button class="zu" style="position:absolute;bottom:40px;left:50%;transform:translateX(-50%);border:none;border-radius:999px;padding:14px 28px;font-size:15px;font-weight:600;background:rgba(255,255,255,.9);color:#111">Abbrechen</button>`;
    document.body.appendChild(ov);
    const video = ov.querySelector("video");
    const txt = ov.querySelector(".txt");
    let stream = null, aktiv = true, timer = null;
    const stop = () => {
      aktiv = false;
      if (timer) clearTimeout(timer);
      if (stream) stream.getTracks().forEach((t) => t.stop());
      ov.remove();
      this._scanLaeuft = false;
    };
    ov.querySelector(".zu").addEventListener("click", stop);
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
      video.srcObject = stream;
      await video.play();
    } catch (e) {
      stop();
      this._meldung("Kein Kamerazugriff. Bitte der Home-Assistant-App die Kamera erlauben.");
      return;
    }
    let erkennen = null;
    try {
      if ("BarcodeDetector" in window) {
        const fm = await window.BarcodeDetector.getSupportedFormats();
        if (fm.includes("qr_code")) {
          const det = new window.BarcodeDetector({ formats: ["qr_code"] });
          erkennen = async () => (await det.detect(video)).map((x) => x.rawValue);
        }
      }
    } catch (e) { /* Rückfall auf jsQR */ }
    if (!erkennen) {
      try {
        const mod = await import("https://cdn.jsdelivr.net/npm/jsqr@1.4.0/+esm");
        const jsQR = mod.default || mod;
        const cv = document.createElement("canvas");
        const ctx = cv.getContext("2d", { willReadFrequently: true });
        erkennen = async () => {
          const w = video.videoWidth, h = video.videoHeight;
          if (!w || !h) return [];
          const f = Math.min(1, 800 / Math.max(w, h));
          cv.width = Math.round(w * f); cv.height = Math.round(h * f);
          ctx.drawImage(video, 0, 0, cv.width, cv.height);
          const img = ctx.getImageData(0, 0, cv.width, cv.height);
          const r = jsQR(img.data, cv.width, cv.height, { inversionAttempts: "attemptBoth" });
          return r ? [r.data] : [];
        };
      } catch (e) {
        txt.textContent = "QR-Erkennung nicht verfügbar.";
        return;
      }
    }
    const schleife = async () => {
      if (!aktiv) return;
      try {
        const werte = await erkennen();
        const treffer = werte.find((v) => RE_TICKET.test(v || ""));
        if (treffer) {
          if (navigator.vibrate) navigator.vibrate(80);
          txt.textContent = "Erkannt ✔";
          setTimeout(stop, 300);
          this._uebernehmen(treffer);
          return;
        }
        if (werte.length) txt.textContent = "Das ist kein Wartenummer-Code";
      } catch (e) { /* nächster Versuch */ }
      timer = setTimeout(schleife, 200);
    };
    schleife();
  }
}

if (!customElements.get("arzt-wartenummer-card")) customElements.define("arzt-wartenummer-card", ArztWartenummerCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "arzt-wartenummer-card")) {
  window.customCards.push({ type: "arzt-wartenummer-card", name: "Arzt-Wartenummer", description: "QR-Code der Oxygen.queue-Wartenummer scannen und Stand anzeigen" });
}
