/**
 * Centralized Display Ad & Sponsored Card Configuration (Apple-inspired unobtrusive style)
 * Supports placeholder mode for design/staging and live AdSense slots per language
 * to track RPM independently across ES, EN, and FR audiences.
 */
(function () {
  const AD_CONFIG = {
    placeholderMode: true, // Set to false in production with real AdSense publisher ID
    publisherId: "ca-pub-0000000000000000",
    slots: {
      en: {
        top_leaderboard: "1001001001",
        in_article_1: "1001001002",
        in_article_2: "1001001003",
        sticky_sidebar: "1001001004",
        end_of_article: "1001001005"
      },
      es: {
        top_leaderboard: "2002002001",
        in_article_1: "2002002002",
        in_article_2: "2002002003",
        sticky_sidebar: "2002002004",
        end_of_article: "2002002005"
      },
      fr: {
        top_leaderboard: "3003003001",
        in_article_1: "3003003002",
        in_article_2: "3003003003",
        sticky_sidebar: "3003003004",
        end_of_article: "3003003005"
      }
    }
  };

  function renderAds() {
    const lang = (document.documentElement.lang || "en").toLowerCase().slice(0, 2);
    const langSlots = AD_CONFIG.slots[lang] || AD_CONFIG.slots.en;
    const containers = document.querySelectorAll("[data-ad-location]");

    containers.forEach((container) => {
      const location = container.getAttribute("data-ad-location");
      const slotId = langSlots[location] || "0000000000";
      const label = container.getAttribute("data-ad-label") || "Sponsored";

      if (AD_CONFIG.placeholderMode) {
        container.innerHTML = `
          <span class="ad-slot-label">${label}</span>
          <div class="ad-placeholder-box">Recommended Partner Placement · ${location.replace(/_/g, " ").toUpperCase()}</div>
          <div class="ad-placeholder-meta">Region: ${lang.toUpperCase()} · Slot ID: ${slotId}</div>
          <a class="ad-cta-link" href="#sponsored-${location}" rel="sponsored noopener">Learn more ›</a>
        `;
      } else {
        container.innerHTML = `
          <span class="ad-slot-label">${label}</span>
          <ins class="adsbygoogle"
               style="display:block;width:100%;"
               data-ad-client="${AD_CONFIG.publisherId}"
               data-ad-slot="${slotId}"
               data-ad-format="auto"
               data-full-width-responsive="true"></ins>
        `;
        try {
          (window.adsbygoogle = window.adsbygoogle || []).push({});
        } catch (err) {
          console.warn("AdSense push skipped:", err);
        }
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", renderAds);
  } else {
    renderAds();
  }
})();
