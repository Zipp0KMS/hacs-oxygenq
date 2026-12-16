// Oxygen.Q Warteschlange – eigene Seite "Wartezimmer" in der Seitenleiste
// Zeigt die Karte für alle eingerichteten Personen (eigene Person zuerst).

const kartenModul = new URL("./oxygenq-card.js" + new URL(import.meta.url).search, import.meta.url).href;

class OxygenqPanel extends HTMLElement {
  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._render();
  }

  set panel(panel) {
    this._panel = panel;
  }

  async _laden() {
    if (!customElements.get("oxygenq-card")) {
      try {
        await import(kartenModul);
      } catch (e) {
        /* Karte wird auch global geladen */
      }
    }
    await customElements.whenDefined("oxygenq-card");
  }

  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; min-height: 100vh; background: var(--primary-background-color); }
          .leiste {
            display: flex; align-items: center; gap: 4px;
            height: var(--header-height, 56px); padding: 0 12px; box-sizing: border-box;
            background: var(--app-header-background-color, var(--primary-background-color));
            color: var(--app-header-text-color, var(--primary-text-color));
            border-bottom: var(--app-header-border-bottom, none);
            font-size: 20px; font-weight: 400;
          }
          .inhalt { max-width: 560px; margin: 0 auto; padding: 16px; box-sizing: border-box; }
          .hinweis { margin-top: 16px; font-size: 13px; color: var(--secondary-text-color); text-align: center; }
        </style>
        <div class="leiste"><ha-menu-button></ha-menu-button><span>Wartezimmer</span></div>
        <div class="inhalt"><div id="platz"></div>
          <div class="hinweis">Personen hinzufügen: Einstellungen → Geräte &amp; Dienste → Oxygen.Q Warteschlange</div>
        </div>`;
      this._laden().then(() => {
        this._karte = document.createElement("oxygenq-card");
        this._karte.setConfig({ alle: true });
        this.shadowRoot.getElementById("platz").appendChild(this._karte);
        this._karte.hass = this._hass;
      });
    }
    const mb = this.shadowRoot.querySelector("ha-menu-button");
    if (mb) {
      mb.hass = this._hass;
      mb.narrow = this._narrow;
    }
    if (this._karte) this._karte.hass = this._hass;
  }
}

if (!customElements.get("oxygenq-panel")) customElements.define("oxygenq-panel", OxygenqPanel);
