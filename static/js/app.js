/**
 * Saans Saathi - Client-side Application Script
 * Safe DOM rendering (Zero innerHTML with server inputs), i18n, and API integration.
 */

(function () {
  "use strict";

  // Application State
  const state = {
    language: "en",
    selectedCity: {
      name: "Delhi",
      latitude: 28.6139,
      longitude: 77.2090,
    },
    latestAqiData: null,
    latestAdvisory: null,
  };

  // DOM Elements Cache
  const elements = {
    html: document.documentElement,
    langToggleBtn: document.getElementById("lang-toggle-btn"),
    langDisplayText: document.getElementById("lang-display-text"),
    ariaStatus: document.getElementById("aria-status"),
    errorAlert: document.getElementById("error-alert"),
    form: document.getElementById("advisory-form"),
    cityInput: document.getElementById("city-input"),
    locateBtn: document.getElementById("locate-btn"),
    cityAutocompleteList: document.getElementById("city-autocomplete-list"),
    quickTagBtns: document.querySelectorAll(".tag-btn"),
    submitBtn: document.getElementById("submit-btn"),
    submitBtnText: document.getElementById("submit-btn-text"),
    loadingSpinner: document.getElementById("loading-spinner"),
    
    // Live AQI Elements
    aqiBanner: document.getElementById("aqi-banner"),
    aqiLocation: document.getElementById("aqi-banner-heading"),
    aqiSourcePill: document.getElementById("aqi-source-pill"),
    aqiTimestamp: document.getElementById("aqi-timestamp"),
    aqiScoreVal: document.getElementById("aqi-score-val"),
    aqiCategoryBadge: document.getElementById("aqi-category-badge"),
    aqiScoreBox: document.getElementById("aqi-score-box"),
    pm25Val: document.getElementById("pm25-val"),
    pm10Val: document.getElementById("pm10-val"),
    healthAdviceText: document.getElementById("health-advice-text"),
    hourlyForecastTrack: document.getElementById("hourly-forecast-track"),

    // Advisory Plan Elements
    advisoryContainer: document.getElementById("advisory-container"),
    sourceBadge: document.getElementById("source-badge"),
    sourceBadgeText: document.getElementById("source-badge-text"),
    advisoryTimeTag: document.getElementById("advisory-time-tag"),
    routineBestTime: document.getElementById("routine-best-time"),
    routineSummary: document.getElementById("routine-summary"),
    routineWindowsGrid: document.getElementById("routine-windows-grid"),
    indoorHacksContainer: document.getElementById("indoor-hacks-container"),
    swapsContainer: document.getElementById("swaps-container"),
  };

  // Helper: Announce updates to assistive technology (Screen readers)
  function announceToScreenReader(message) {
    if (elements.ariaStatus) {
      elements.ariaStatus.textContent = message;
    }
  }

  // Helper: Display or clear error banners
  function showError(messageKey) {
    const text = (translations[state.language] && translations[state.language][messageKey]) || messageKey;
    elements.errorAlert.textContent = text;
    elements.errorAlert.classList.add("active");
    elements.errorAlert.scrollIntoView({ behavior: "smooth", block: "nearest" });
    announceToScreenReader(text);
  }

  function clearError() {
    elements.errorAlert.textContent = "";
    elements.errorAlert.classList.remove("active");
  }

  // --- I18N AND LANGUAGE MANAGEMENT ---
  function applyLanguage(lang) {
    state.language = lang;
    elements.html.setAttribute("lang", lang);
    const dict = translations[lang] || translations.en;

    // Update textContent for elements with data-i18n
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) {
        el.textContent = dict[key];
      }
    });

    // Update input placeholders
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (dict[key]) {
        el.setAttribute("placeholder", dict[key]);
      }
    });

    // Update language toggle button label
    if (lang === "en") {
      elements.langDisplayText.textContent = "हिन्दी (HI)";
      elements.langToggleBtn.setAttribute("aria-label", "Switch language to Hindi");
    } else {
      elements.langDisplayText.textContent = "English (EN)";
      elements.langToggleBtn.setAttribute("aria-label", "भाषा बदलकर अंग्रेज़ी करें");
    }

    // If an advisory is already loaded and language changed, re-render it
    if (state.latestAdvisory) {
      // If we need re-fetching in the other language, we can trigger re-submission
      if (state.latestAdvisory.language !== lang) {
        submitAdvisoryForm();
      }
    }
  }

  function toggleLanguage() {
    const nextLang = state.language === "en" ? "hi" : "en";
    applyLanguage(nextLang);
    announceToScreenReader(nextLang === "hi" ? "भाषा बदलकर हिन्दी की गई" : "Language switched to English");
  }

  // --- AUTOCOMPLETE & CITY SEARCH ---
  let debounceTimer = null;

  async function handleCitySearchInput(e) {
    const query = e.target.value.trim();
    clearTimeout(debounceTimer);

    if (query.length < 2) {
      elements.cityAutocompleteList.innerHTML = "";
      elements.cityAutocompleteList.style.display = "none";
      return;
    }

    debounceTimer = setTimeout(async () => {
      try {
        const response = await fetch(`/api/cities?query=${encodeURIComponent(query)}`);
        if (!response.ok) return;
        const results = await response.json();
        renderCitySuggestions(results);
      } catch (err) {
        console.error("Geocoding lookup error:", err);
      }
    }, 300);
  }

  function renderCitySuggestions(cities) {
    const list = elements.cityAutocompleteList;
    list.innerHTML = "";

    if (!cities || cities.length === 0) {
      const emptyItem = document.createElement("li");
      emptyItem.className = "autocomplete-item";
      emptyItem.textContent = translations[state.language].noCitiesFound || "No cities found";
      list.appendChild(emptyItem);
      list.style.display = "block";
      return;
    }

    cities.forEach((city) => {
      const li = document.createElement("li");
      li.className = "autocomplete-item";
      li.setAttribute("role", "option");
      li.tabIndex = 0;

      // Safe text construction
      let label = city.name;
      if (city.admin1) label += `, ${city.admin1}`;
      if (city.country) label += ` (${city.country})`;
      li.textContent = label;

      li.addEventListener("click", () => selectCity(city));
      li.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectCity(city);
        }
      });

      list.appendChild(li);
    });

    list.style.display = "block";
  }

  function selectCity(city) {
    state.selectedCity = {
      name: city.name,
      latitude: city.latitude,
      longitude: city.longitude,
    };
    elements.cityInput.value = city.name;
    elements.cityAutocompleteList.innerHTML = "";
    elements.cityAutocompleteList.style.display = "none";
    clearError();
  }

  // Close autocomplete on click outside
  document.addEventListener("click", (e) => {
    if (!elements.cityInput.contains(e.target) && !elements.cityAutocompleteList.contains(e.target)) {
      elements.cityAutocompleteList.style.display = "none";
    }
  });

  // Quick Tags Click
  elements.quickTagBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const cityName = btn.getAttribute("data-city");
      const lat = parseFloat(btn.getAttribute("data-lat"));
      const lon = parseFloat(btn.getAttribute("data-lon"));
      selectCity({ name: cityName, latitude: lat, longitude: lon });
    });
  });

  // Browser Geolocation
  function handleDetectLocation() {
    clearError();
    if (!navigator.geolocation) {
      showError("geolocationNotSupported");
      return;
    }

    elements.locateBtn.disabled = true;
    elements.locateBtn.textContent = "⌛ ...";

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        elements.locateBtn.disabled = false;
        elements.locateBtn.textContent = "📍 Location";
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        selectCity({ name: "Current Location", latitude: lat, longitude: lon });
        announceToScreenReader("Current GPS coordinates detected.");
      },
      (err) => {
        elements.locateBtn.disabled = false;
        elements.locateBtn.textContent = "📍 Location";
        showError("errorGeocodingFailed");
      },
      { timeout: 10000 }
    );
  }

  // --- SAFE DOM RENDERING FOR AQI BANNER ---
  function renderLiveAqi(aqiData) {
    state.latestAqiData = aqiData;
    elements.aqiLocation.textContent = aqiData.city;
    elements.aqiScoreVal.textContent = aqiData.us_aqi;

    // Badge styling & category
    const catLabel = state.language === "hi" ? aqiData.category_hi : aqiData.category;
    elements.aqiCategoryBadge.textContent = catLabel;
    elements.aqiCategoryBadge.style.backgroundColor = aqiData.color_hex;
    elements.aqiScoreBox.style.borderLeftColor = aqiData.color_hex;

    // Pollutants & Health
    elements.pm25Val.textContent = `${aqiData.pm2_5.toFixed(1)} µg/m³`;
    elements.pm10Val.textContent = aqiData.pm10 !== null ? `${aqiData.pm10.toFixed(1)} µg/m³` : "N/A";
    elements.healthAdviceText.textContent = state.language === "hi" ? aqiData.health_implications_hi : aqiData.health_implications;

    // Cached vs Live Pill
    const dict = translations[state.language];
    elements.aqiSourcePill.textContent = aqiData.cached ? dict.cachedNotice : dict.liveNotice;
    elements.aqiTimestamp.textContent = new Date(aqiData.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

    // Hourly Forecast Track
    const track = elements.hourlyForecastTrack;
    track.innerHTML = "";
    if (aqiData.hourly_forecast && aqiData.hourly_forecast.length > 0) {
      aqiData.hourly_forecast.slice(0, 16).forEach((pt) => {
        const chip = document.createElement("div");
        chip.className = "hour-chip";

        const timeSpan = document.createElement("div");
        timeSpan.className = "hour-time";
        timeSpan.textContent = pt.time.slice(-5);

        const aqiSpan = document.createElement("div");
        aqiSpan.className = "hour-aqi";
        aqiSpan.textContent = pt.us_aqi;
        if (pt.us_aqi > 200) aqiSpan.style.color = "#7c3aed";
        else if (pt.us_aqi > 150) aqiSpan.style.color = "#dc2626";
        else if (pt.us_aqi > 100) aqiSpan.style.color = "#ea580c";
        else if (pt.us_aqi > 50) aqiSpan.style.color = "#d97706";
        else aqiSpan.style.color = "#059669";

        const pmSpan = document.createElement("div");
        pmSpan.className = "hour-pm";
        pmSpan.textContent = `${Math.round(pt.pm2_5)} µg`;

        chip.appendChild(timeSpan);
        chip.appendChild(aqiSpan);
        chip.appendChild(pmSpan);
        track.appendChild(chip);
      });
    }

    elements.aqiBanner.classList.add("active");
  }

  // --- SAFE DOM RENDERING FOR ADVISORY ACTION PLAN ---
  function renderAdvisoryPlan(advisory) {
    state.latestAdvisory = advisory;
    const dict = translations[state.language];

    // Source Badge
    if (advisory.source === "gemini") {
      elements.sourceBadgeText.textContent = dict.sourceGemini;
      elements.sourceBadge.style.color = "#0369a1";
    } else {
      elements.sourceBadgeText.textContent = dict.sourceRule;
      elements.sourceBadge.style.color = "#991b1b";
    }
    elements.advisoryTimeTag.textContent = new Date(advisory.generated_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

    // Section (a): Routine
    elements.routineBestTime.textContent = advisory.daily_routine.best_time_to_go_out;
    elements.routineSummary.textContent = advisory.daily_routine.summary;

    const windowsGrid = elements.routineWindowsGrid;
    windowsGrid.innerHTML = "";
    advisory.daily_routine.windows.forEach((win) => {
      const card = document.createElement("div");
      card.className = "routine-window-card";

      const slotTitle = document.createElement("h4");
      slotTitle.className = "window-slot-title";
      slotTitle.textContent = win.time_slot;

      const action = document.createElement("p");
      action.className = "window-action";
      action.textContent = win.action;

      const reason = document.createElement("p");
      reason.className = "window-reason";
      reason.textContent = win.reason;

      card.appendChild(slotTitle);
      card.appendChild(action);
      card.appendChild(reason);
      windowsGrid.appendChild(card);
    });

    // Section (b): Indoor Hacks
    const hacksContainer = elements.indoorHacksContainer;
    hacksContainer.innerHTML = "";
    advisory.indoor_hacks.forEach((hack) => {
      const card = document.createElement("div");
      card.className = "detail-card";

      const title = document.createElement("h4");
      title.className = "card-title";
      title.textContent = hack.title;

      const desc = document.createElement("p");
      desc.className = "card-description";
      desc.textContent = hack.description;

      const impactBox = document.createElement("div");
      impactBox.className = "impact-badge-box";

      const metric = document.createElement("div");
      metric.className = "impact-metric";
      metric.textContent = `${dict.impactMetricLabel} ${hack.impact_explanation}`;

      impactBox.appendChild(metric);
      card.appendChild(title);
      card.appendChild(desc);
      card.appendChild(impactBox);
      hacksContainer.appendChild(card);
    });

    // Section (c): Sustainable Swaps
    const swapsContainer = elements.swapsContainer;
    swapsContainer.innerHTML = "";
    advisory.sustainable_swaps.forEach((swap) => {
      const card = document.createElement("div");
      card.className = "detail-card";

      const title = document.createElement("h4");
      title.className = "card-title";
      title.textContent = swap.title;

      const metaRow = document.createElement("div");
      metaRow.className = "swap-meta-row";

      const fromP = document.createElement("div");
      fromP.className = "swap-from";
      fromP.textContent = `${dict.currentPracticeLabel} ${swap.current_practice}`;

      const toP = document.createElement("div");
      toP.className = "swap-to";
      toP.textContent = `${dict.recommendedSwapLabel} ${swap.recommended_swap}`;

      metaRow.appendChild(fromP);
      metaRow.appendChild(toP);

      const impactBox = document.createElement("div");
      impactBox.className = "impact-badge-box";

      const metric = document.createElement("div");
      metric.className = "impact-metric";
      metric.textContent = `${dict.impactMetricLabel} ${swap.impact_metric}`;

      const reason = document.createElement("div");
      reason.className = "impact-reason";
      reason.textContent = `${dict.impactWhyLabel} ${swap.impact_explanation}`;

      impactBox.appendChild(metric);
      impactBox.appendChild(reason);

      card.appendChild(title);
      card.appendChild(metaRow);
      card.appendChild(impactBox);
      swapsContainer.appendChild(card);
    });

    elements.advisoryContainer.classList.add("active");
    elements.advisoryContainer.scrollIntoView({ behavior: "smooth", block: "start" });
    announceToScreenReader("Personalised Clean Air Advisory generated and displayed.");
  }

  // --- SUBMIT ADVISORY FORM ---
  async function submitAdvisoryForm(e) {
    if (e) e.preventDefault();
    clearError();

    const cityName = elements.cityInput.value.trim();
    if (!cityName) {
      showError("errorCityRequired");
      elements.cityInput.focus();
      return;
    }

    // Read form values
    const formData = new FormData(elements.form);
    const children = formData.get("children") === "true";
    const elderly = formData.get("elderly") === "true";
    const asthma = formData.get("asthma_heart_conditions") === "true";
    const commuteMode = formData.get("commute_mode") || "public_transport";
    const hasAirPurifier = formData.get("has_air_purifier") === "true";

    // Build payload
    const payload = {
      city: state.selectedCity.name || cityName,
      latitude: state.selectedCity.latitude,
      longitude: state.selectedCity.longitude,
      family: {
        children: children,
        elderly: elderly,
        asthma_heart_conditions: asthma,
      },
      commute_mode: commuteMode,
      has_air_purifier: hasAirPurifier,
      language: state.language,
    };

    // UI Loading state
    elements.submitBtn.disabled = true;
    elements.loadingSpinner.classList.add("active");
    announceToScreenReader(translations[state.language].submittingBtn);

    try {
      // 1. Fetch live AQI first or in parallel
      const aqiRes = await fetch(
        `/api/aqi?city=${encodeURIComponent(payload.city)}&lat=${payload.latitude}&lon=${payload.longitude}`
      );
      if (aqiRes.ok) {
        const aqiData = await aqiRes.json();
        renderLiveAqi(aqiData);
      }

      // 2. Fetch full personalised advisory
      const advRes = await fetch("/api/advisory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!advRes.ok) {
        throw new Error(`Server returned status ${advRes.status}`);
      }

      const advisoryData = await advRes.json();
      renderAdvisoryPlan(advisoryData);

    } catch (err) {
      console.error("Advisory generation failed:", err);
      showError("errorNetwork");
    } finally {
      elements.submitBtn.disabled = false;
      elements.loadingSpinner.classList.remove("active");
    }
  }

  // --- INITIALIZATION ---
  function init() {
    // Event listeners
    elements.langToggleBtn.addEventListener("click", toggleLanguage);
    elements.cityInput.addEventListener("input", handleCitySearchInput);
    elements.locateBtn.addEventListener("click", handleDetectLocation);
    elements.form.addEventListener("submit", submitAdvisoryForm);

    // Default to Delhi
    selectCity({ name: "Delhi", latitude: 28.6139, longitude: 77.2090 });

    // Apply default language
    applyLanguage("en");
  }

  document.addEventListener("DOMContentLoaded", init);
})();
