/**
 * PulseTech Centralized Traffic & Engagement Analytics (js/analytics.js)
 *
 * Plug-and-Play Configuration:
 *   Paste your tracking ID / token below to enable any provider.
 *   - Cookieless providers (Cloudflare, GoatCounter, Plausible) load immediately without invasive popups.
 *   - Cookie-based providers (Google Analytics 4) only initialize after explicit consent via the Cookie Banner.
 */
(function () {
  const ANALYTICS_CONFIG = {
    debug: true, // Logs structured events to console.debug in development

    // 1. Google Analytics 4 (cookie-based — requires user consent)
    ga4MeasurementId: "", // e.g. "G-XXXXXXXXXX"

    // 2. Cloudflare Web Analytics (cookieless, free tier)
    cloudflareToken: "", // e.g. "0123456789abcdef0123456789abcdef"

    // 3. GoatCounter (cookieless, privacy-friendly)
    goatcounterSite: "", // e.g. "https://pulsetech.goatcounter.com/count"

    // 4. Plausible Analytics (cookieless, privacy-friendly)
    plausibleDomain: "" // e.g. "pulsetech-demo.example.com"
  };

  const pageMeta = {
    language: (document.documentElement.lang || "en").toLowerCase().slice(0, 2),
    category: document.documentElement.getAttribute("data-page-category") || "home",
    articleSlug: document.documentElement.getAttribute("data-article-slug") || ""
  };

  let ga4Loaded = false;

  function loadScript(src, attrs) {
    const s = document.createElement("script");
    s.src = src;
    s.async = true;
    Object.keys(attrs || {}).forEach((k) => s.setAttribute(k, attrs[k]));
    document.head.appendChild(s);
  }

  function initCookielessProviders() {
    if (ANALYTICS_CONFIG.cloudflareToken) {
      loadScript("https://static.cloudflareinsights.com/beacon.min.js", {
        "data-cf-beacon": JSON.stringify({ token: ANALYTICS_CONFIG.cloudflareToken })
      });
    }
    if (ANALYTICS_CONFIG.goatcounterSite) {
      loadScript("https://gc.zgo.at/count.js", {
        "data-goatcounter": ANALYTICS_CONFIG.goatcounterSite
      });
    }
    if (ANALYTICS_CONFIG.plausibleDomain) {
      loadScript("https://plausible.io/js/script.js", {
        "data-domain": ANALYTICS_CONFIG.plausibleDomain
      });
    }
  }

  function initGA4WithConsent() {
    if (ga4Loaded || !ANALYTICS_CONFIG.ga4MeasurementId) return;
    if (localStorage.getItem("pulsetech_cookie_consent") !== "all") return;

    ga4Loaded = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag("js", new Date());
    window.gtag("config", ANALYTICS_CONFIG.ga4MeasurementId, {
      anonymize_ip: true,
      language: pageMeta.language,
      content_group: pageMeta.category
    });
    loadScript(`https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(ANALYTICS_CONFIG.ga4MeasurementId)}`);
  }

  function trackEvent(eventName, params) {
    const payload = Object.assign(
      {
        language: pageMeta.language,
        category: pageMeta.category,
        article_slug: pageMeta.articleSlug
      },
      params || {}
    );

    if (ANALYTICS_CONFIG.debug) {
      console.debug(`[PulseTech Analytics] ${eventName}`, payload);
    }

    if (typeof window.gtag === "function" && ga4Loaded) {
      window.gtag("event", eventName, payload);
    }
    if (typeof window.plausible === "function") {
      window.plausible(eventName, { props: payload });
    }
    if (window.goatcounter && typeof window.goatcounter.count === "function") {
      window.goatcounter.count({
        path: `event/${eventName}/${pageMeta.language}`,
        title: JSON.stringify(payload),
        event: true
      });
    }
  }

  function initEventListeners() {
    // 1. Page view tagged by language and category
    trackEvent("page_view", { path: window.location.pathname });

    // 2. Language switcher clicks
    document.querySelectorAll(".lang-switcher a").forEach((link) => {
      link.addEventListener("click", () => {
        trackEvent("language_switch", {
          from_lang: pageMeta.language,
          to_lang: (link.textContent || "").trim().toLowerCase()
        });
      });
    });

    // 3. Ad / affiliate slot outbound clicks
    document.addEventListener("click", (e) => {
      const adEl = e.target.closest("[data-ad-location]");
      if (adEl) {
        trackEvent("ad_slot_click", {
          slot_location: adEl.getAttribute("data-ad-location"),
          article_slug: pageMeta.articleSlug || "home"
        });
      }
    });

    // 4. Scroll depth milestones (25%, 50%, 75%, 100%)
    const milestones = [25, 50, 75, 100];
    const reached = new Set();
    window.addEventListener(
      "scroll",
      () => {
        const docHeight = document.documentElement.scrollHeight - window.innerHeight;
        if (docHeight <= 0) return;
        const pct = Math.min(100, Math.round((window.scrollY / docHeight) * 100));
        milestones.forEach((m) => {
          if (pct >= m && !reached.has(m)) {
            reached.add(m);
            trackEvent("scroll_depth", { depth_percent: m });
          }
        });
      },
      { passive: true }
    );

    // 5. Listen for Cookie Banner consent updates
    window.addEventListener("pulsetech:consent-updated", () => {
      initGA4WithConsent();
    });
  }

  // Expose helper for other scripts
  window.PulseTechAnalytics = { trackEvent, initGA4WithConsent };

  document.addEventListener("DOMContentLoaded", () => {
    initCookielessProviders();
    initGA4WithConsent();
    initEventListeners();
  });
})();
