// Oxygen.Q Warteschlange – Karte (wird von der Integration automatisch geladen)
// type: custom:oxygenq-card
// Optionen:
//   entity: sensor.oxygen_q_<person>_personen_vor_mir   (eine bestimmte Person)
//   alle: true                                          (alle eingerichteten Personen)
//   einstellungen: false                                (Einstellungen ausblenden)
// Ohne entity/alle: Person des angemeldeten Benutzers.
// Autostart des Scanners: Seite mit ?scan=1 öffnen (gilt für die eigene Person).

const RE_TICKET = /https?:\/\/[^\s]*oxygenq\.com\/t\/[A-Za-z0-9]+/;
const PASTELL = { info: "#B8D8EE", bald: "#F6D9A8", praxis: "#C8E6C9" };
const uhr = (d) => d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
const km = (m) => (m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(1).replace(".", ",")} km`);
const SCHALTER = [
  ["erinnerung", "Erinnerung", "mdi:bell-ring-outline"],
  ["teilen", "Teilen", "mdi:share-variant-outline"],
  ["leise_in_zone", "Leise", "mdi:volume-off"],
];
const ZAHLEN = [
  ["vorwarnung_min", "Vorwarnung"],
  ["losgehen_min", "Losgehen"],
];

function oxygenqSensoren(hass) {
  return Object.keys(hass.states).filter((id) => {
    const a = hass.states[id].attributes || {};
    return id.startsWith("sensor.") && a.integration === "oxygenq";
  });
}

// ---------------------------------------------------------------------------
// Eine Person
// ---------------------------------------------------------------------------
class OxygenqPerson extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  get _sensorId() {
    return this._config && this._config.entity;
  }

  // Zugehörige Entitäten (gleiches Gerät) über translation_key finden
  _verwandte() {
    const h = this._hass;
    const sid = this._sensorId;
    if (this._verw && this._verwFuer === sid && this._verwAnzahl === Object.keys(h.entities || {}).length) return this._verw;
    const res = {};
    const reg = h.entities || {};
    const dev = reg[sid] && reg[sid].device_id;
    if (dev) {
      for (const [eid, e] of Object.entries(reg)) {
        if (e.device_id === dev && e.platform === "oxygenq" && e.translation_key) res[e.translation_key] = eid;
      }
    }
    this._verw = res;
    this._verwFuer = sid;
    this._verwAnzahl = Object.keys(reg).length;
    return res;
  }

  _aufbauen() {
    this.attachShadow({ mode: "open" });
    const zeigeEinst = this._config.einstellungen !== false;
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; --arzt-primary: var(--primary-color); }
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
        .zahn { border: none; background: transparent; color: var(--secondary-text-color); cursor: pointer; padding: 8px; border-radius: 50%; }
        .zahn.an { color: var(--arzt-primary); background: color-mix(in srgb, var(--arzt-primary) 14%, transparent); }
        .zahlen { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 16px; }
        .zahl { border-radius: 16px; padding: 10px 12px; background: var(--card-background-color, #fff); }
        .label { font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
        .wert { font-size: 22px; font-weight: 600; color: var(--primary-text-color); margin-top: 4px; line-height: 1.1; }
        .wert.gross { font-size: 30px; color: var(--arzt-primary); }
        .klein { font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
        .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
        .chip { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px; font-size: 13px; font-weight: 500; color: #1f2933; }
        .chip ha-icon { --mdc-icon-size: 16px; }
        .leer { margin-top: 12px; font-size: 14px; color: var(--secondary-text-color); }
        .knopf {
          margin-top: 16px; width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;
          border: none; border-radius: 999px; padding: 14px; font-size: 15px; font-weight: 600; cursor: pointer;
          background: var(--arzt-primary); color: var(--text-primary-color, #fff); font-family: inherit;
        }
        .zeile { display: flex; gap: 8px; margin-top: 8px; }
        .neben { flex: 1; border: none; border-radius: 999px; padding: 10px; cursor: pointer; background: var(--card-background-color, #fff); color: var(--primary-text-color); font-size: 13px; font-weight: 500; font-family: inherit; display: flex; align-items: center; justify-content: center; gap: 6px; }
        .neben ha-icon { --mdc-icon-size: 18px; }
        .neben.warn { color: var(--error-color, #db4437); }
        .meldung { margin-top: 6px; font-size: 13px; text-align: center; color: var(--secondary-text-color); min-height: 1em; }
        .einst { margin-top: 12px; padding-top: 12px; border-top: 1px solid color-mix(in srgb, var(--arzt-primary) 18%, transparent); }
        .schalter { display: flex; flex-wrap: wrap; gap: 8px; }
        .sch { display: inline-flex; align-items: center; gap: 6px; border: none; border-radius: 999px; padding: 8px 14px; cursor: pointer; font-size: 13px; font-weight: 500; font-family: inherit; background: var(--card-background-color, #fff); color: var(--secondary-text-color); }
        .sch ha-icon { --mdc-icon-size: 18px; }
        .sch.an { background: color-mix(in srgb, var(--arzt-primary) 22%, var(--card-background-color, #fff)); color: var(--primary-text-color); }
        .stepper { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
        .step { border-radius: 16px; padding: 8px 10px; background: var(--card-background-color, #fff); }
        .step .reihe { display: flex; align-items: center; justify-content: space-between; margin-top: 4px; }
        .step button { width: 32px; height: 32px; border-radius: 50%; border: none; cursor: pointer; font-size: 18px; line-height: 1; background: color-mix(in srgb, var(--arzt-primary) 14%, transparent); color: var(--arzt-primary); font-family: inherit; }
        .step .w { font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
        [hidden] { display: none !important; }
      </style>
      <ha-card>
        <div class="kopf">
          <div class="symbol"><ha-icon icon="mdi:doctor"></ha-icon></div>
          <div style="flex:1; min-width:0">
            <div class="titel" id="titel">Oxygen.Q Warteschlange</div>
            <div class="unter" id="unter"></div>
          </div>
          <button class="zahn" id="zahn" title="Einstellungen" ${zeigeEinst ? "" : "hidden"}><ha-icon icon="mdi:cog-outline"></ha-icon></button>
        </div>
        <div class="zahlen" id="zahlen" hidden>
          <div class="zahl"><div class="label">Vor dir</div><div class="wert gross" id="vor"></div></div>
          <div class="zahl"><div class="label">Zuletzt</div><div class="wert" id="zuletzt"></div><div class="klein" id="zuletztZeit"></div></div>
          <div class="zahl"><div class="label">Dran ca.</div><div class="wert" id="dran"></div><div class="klein" id="dranMin"></div></div>
        </div>
        <div class="chips" id="chips"></div>
        <div class="leer" id="leer" hidden>Keine aktive Wartenummer. QR-Code auf dem Wartezettel scannen oder den Link an die Home-Assistant-App teilen.</div>
        <button class="knopf" id="scan"><ha-icon icon="mdi:qrcode-scan"></ha-icon><span>QR-Code scannen</span></button>
        <div class="zeile">
          <button class="neben" id="clip"><ha-icon icon="mdi:link-variant"></ha-icon><span>Link einfügen</span></button>
          <button class="neben warn" id="ende" hidden><ha-icon icon="mdi:close-circle-outline"></ha-icon><span>Beenden</span></button>
        </div>
        <div class="einst" id="einst" hidden>
          <div class="schalter" id="schalter"></div>
          <div class="stepper" id="stepper"></div>
        </div>
        <div class="meldung" id="meldung"></div>
      </ha-card>`;
    const $ = (id) => this.shadowRoot.getElementById(id);
    $("scan").addEventListener("click", () => this._scan());
    $("ende").addEventListener("click", () => this._beenden());
    $("clip").addEventListener("click", () => this._ausZwischenablage());
    $("zahn").addEventListener("click", () => {
      this._offen = !this._offen;
      this._render();
    });
    $("schalter").innerHTML = SCHALTER.map(
      ([k, t, i]) => `<button class="sch" data-k="${k}" hidden><ha-icon icon="${i}"></ha-icon><span>${t}</span></button>`
    ).join("");
    $("stepper").innerHTML = ZAHLEN.map(
      ([k, t]) => `<div class="step" data-k="${k}" hidden><div class="label">${t}</div><div class="reihe"><button data-d="-5">−</button><span class="w"></span><button data-d="5">+</button></div></div>`
    ).join("");
    $("schalter").addEventListener("click", (ev) => {
      const b = ev.target.closest(".sch");
      if (b) this._schalten(b.dataset.k);
    });
    $("stepper").addEventListener("click", (ev) => {
      const b = ev.target.closest("button");
      const st = ev.target.closest(".step");
      if (b && st) this._stellen(st.dataset.k, Number(b.dataset.d));
    });
  }

  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) this._aufbauen();
    const $ = (id) => this.shadowRoot.getElementById(id);
    const id = this._sensorId;
    const s = id ? this._hass.states[id] : undefined;
    if (!s) {
      $("unter").textContent = "Für diesen Benutzer ist keine Wartenummer eingerichtet.";
      for (const k of ["zahlen", "leer", "ende", "einst", "zahn", "scan", "clip"]) $(k).hidden = true;
      $("chips").innerHTML = "";
      return;
    }
    for (const k of ["scan", "clip"]) $(k).hidden = false;
    const a = s.attributes;
    const verw = this._verwandte();
    const name = (a.person && this._hass.states[a.person] && this._hass.states[a.person].attributes.friendly_name) || "Oxygen.Q";
    const aktiv = !!(a.link && RE_TICKET.test(a.link));
    const daten = aktiv && !["unknown", "unavailable"].includes(s.state);

    // Kopf: Name + Praxis/Abstand
    $("titel").textContent = name;
    const bs = verw.in_der_praxis && this._hass.states[verw.in_der_praxis];
    const praxis = (bs && bs.attributes.praxis) || a.praxis || "";
    const teile = [];
    if (aktiv && a.ticket) teile.push(`Nummer ${a.ticket}`);
    if (praxis) teile.push(praxis);
    $("unter").textContent = teile.join(" · ") + (aktiv && !daten ? " · wird geladen …" : "");

    $("ende").hidden = !aktiv;
    $("leer").hidden = aktiv;
    $("zahlen").hidden = !daten;
    $("scan").querySelector("span").textContent = aktiv ? "Neue Nummer scannen" : "QR-Code scannen";

    // Chips: Ort + Hinweis
    const chips = [];
    if (bs && bs.state === "on") {
      chips.push([PASTELL.praxis, "mdi:map-marker-check-outline", "In der Praxis"]);
    } else if (bs && bs.attributes.abstand_m != null) {
      chips.push([PASTELL.info, "mdi:map-marker-distance", `${km(bs.attributes.abstand_m)} entfernt`]);
    }

    if (daten) {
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
      const los = Number(a.losgehen_min || 0);
      if (a.state === "called") {
        chips.push([PASTELL.praxis, "mdi:bell-check-outline", a.room ? `Aufgerufen · ${a.room}` : "Aufgerufen"]);
      } else if (a.eta_minutes != null && los > 0 && a.eta_minutes <= los) {
        chips.push([PASTELL.bald, "mdi:walk", "Zeit loszugehen"]);
      } else {
        const mpp = a.minutes_per_patient != null ? `${String(a.minutes_per_patient).replace(".", ",")} Min. pro Patient` : "Schätzung folgt";
        chips.push([PASTELL.info, "mdi:information-outline", mpp]);
      }
    }
    const html = chips.map(([bg, i, t]) => `<div class="chip" style="background:${bg}"><ha-icon icon="${i}"></ha-icon><span>${t}</span></div>`).join("");
    if ($("chips").innerHTML !== html) $("chips").innerHTML = html;

    // Einstellungen
    const hatEinst = this._config.einstellungen !== false && [...SCHALTER, ...ZAHLEN].some(([k]) => verw[k]);
    $("zahn").hidden = !hatEinst;
    $("zahn").classList.toggle("an", !!this._offen);
    $("einst").hidden = !(hatEinst && this._offen);
    if (hatEinst && this._offen) {
      for (const b of $("schalter").querySelectorAll(".sch")) {
        const st = verw[b.dataset.k] && this._hass.states[verw[b.dataset.k]];
        b.hidden = !st;
        b.classList.toggle("an", !!st && st.state === "on");
      }
      for (const d of $("stepper").querySelectorAll(".step")) {
        const st = verw[d.dataset.k] && this._hass.states[verw[d.dataset.k]];
        d.hidden = !st;
        if (st) {
          const v = Math.round(Number(st.state) || 0);
          d.querySelector(".w").textContent = v > 0 ? `${v} Min.` : "aus";
        }
      }
    }
  }

  async _schalten(k) {
    const eid = this._verwandte()[k];
    const st = eid && this._hass.states[eid];
    if (!st) return;
    try {
      await this._hass.callService("switch", st.state === "on" ? "turn_off" : "turn_on", { entity_id: eid });
    } catch (e) {
      this._meldung("Fehler: " + (e && e.message ? e.message : e));
    }
  }

  async _stellen(k, d) {
    const eid = this._verwandte()[k];
    const st = eid && this._hass.states[eid];
    if (!st) return;
    const max = Number(st.attributes.max ?? 240), min = Number(st.attributes.min ?? 0);
    const v = Math.max(min, Math.min(max, Math.round(Number(st.state) || 0) + d));
    try {
      await this._hass.callService("number", "set_value", { entity_id: eid, value: v });
    } catch (e) {
      this._meldung("Fehler: " + (e && e.message ? e.message : e));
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
      this._meldung("Das war kein Oxygen.Q-QR-Code.");
      return false;
    }
    try {
      await this._hass.callService("oxygenq", "uebernehmen", { url: m[0], entity_id: [this._sensorId] });
      this._meldung("Wartenummer übernommen ✔");
      return true;
    } catch (e) {
      this._meldung("Fehler: " + (e && e.message ? e.message : e));
      return false;
    }
  }

  async _beenden() {
    try {
      await this._hass.callService("oxygenq", "beenden", { entity_id: [this._sensorId] });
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

// ---------------------------------------------------------------------------
// Karte (eine oder mehrere Personen)
// ---------------------------------------------------------------------------
class OxygenqCard extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._liste = null;
  }

  static getStubConfig() {
    return { alle: true };
  }

  getCardSize() {
    return 5 * Math.max(1, (this._liste || []).length);
  }

  getGridOptions() {
    return { columns: 12, min_rows: 4 };
  }

  _sensoren() {
    const h = this._hass;
    const uid = h.user && h.user.id;
    if (this._config.entity) return [this._config.entity];
    const alle = oxygenqSensoren(h);
    const eigen = alle.filter((id) => h.states[id].attributes.user_id === uid);
    if (this._config.alle) return [...eigen, ...alle.filter((id) => !eigen.includes(id))];
    return eigen.slice(0, 1);
  }

  set hass(hass) {
    this._hass = hass;
    const liste = this._sensoren();
    if (!this._liste || liste.join() !== this._liste.join()) {
      this._liste = liste;
      this._aufbauen();
    }
    for (const p of this._personen) p.hass = hass;
    if (!this._autoChecked && liste.length) {
      this._autoChecked = true;
      const params = new URLSearchParams(window.location.search);
      if (params.get("scan") === "1") {
        params.delete("scan");
        const qs = params.toString();
        history.replaceState(history.state, "", window.location.pathname + (qs ? "?" + qs : "") + window.location.hash);
        const uid = hass.user && hass.user.id;
        const ziel = this._personen.find((p) => (hass.states[p._sensorId] || { attributes: {} }).attributes.user_id === uid) || (this._personen.length === 1 ? this._personen[0] : null);
        if (ziel) setTimeout(() => ziel._scan(), 400);
      }
    }
  }

  _aufbauen() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>:host{display:block}.stapel{display:flex;flex-direction:column;gap:12px}</style><div class="stapel"></div>`;
    const stapel = this.shadowRoot.querySelector(".stapel");
    this._personen = (this._liste.length ? this._liste : [null]).map((id) => {
      const p = document.createElement("oxygenq-person");
      p.setConfig({ entity: id, einstellungen: this._config.einstellungen });
      stapel.appendChild(p);
      return p;
    });
  }
}

if (!customElements.get("oxygenq-person")) customElements.define("oxygenq-person", OxygenqPerson);
if (!customElements.get("oxygenq-card")) customElements.define("oxygenq-card", OxygenqCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "oxygenq-card")) {
  window.customCards.push({ type: "oxygenq-card", name: "Oxygen.Q Warteschlange", description: "Wartenummer scannen, Stand und Einstellungen für eine oder alle Personen" });
}
