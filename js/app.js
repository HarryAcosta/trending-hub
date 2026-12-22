/**
 * PulseTech Modular Frontend Script
 * - Light/Dark theme toggle
 * - Localized client-side search
 * - Category filter pills
 * - Auto-generated interactive Table of Contents (H2 & H3)
 * - Social sharing buttons
 * - Newsletter feedback & GDPR/CCPA Cookie Consent banner
 */
(function () {
  const lang = (document.documentElement.lang || "en").toLowerCase().slice(0, 2);
  const rootPrefix = document.documentElement.getAttribute("data-root-prefix") || "../";

  // 1. Theme Toggle
  function initTheme() {
    const saved = localStorage.getItem("pulsetech_theme");
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const initial = saved || (prefersDark ? "dark" : "light");
    document.documentElement.setAttribute("data-theme", initial);

    const btn = document.getElementById("theme-toggle");
    if (!btn) return;
    const updateIcon = (theme) => {
      btn.textContent = theme === "dark" ? "☀️" : "🌙";
    };
    updateIcon(initial);

    btn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("pulsetech_theme", next);
      updateIcon(next);
    });
  }

  // 2. Client-Side Search
  function initSearch() {
    const input = document.getElementById("site-search");
    const dropdown = document.getElementById("search-results");
    if (!input || !dropdown) return;

    let articlesCache = null;

    async function loadArticles() {
      if (articlesCache) return articlesCache;
      try {
        const res = await fetch(`${rootPrefix}data/articles_${lang}.json`);
        if (res.ok) {
          articlesCache = await res.json();
          return articlesCache;
        }
      } catch (e) {
        console.warn("Search index unavailable:", e);
      }
      return [];
    }

    input.addEventListener("input", async () => {
      const q = input.value.trim().toLowerCase();
      if (q.length < 2) {
        dropdown.classList.remove("open");
        dropdown.innerHTML = "";
        return;
      }
      const articles = await loadArticles();
      const matches = articles.filter((a) =>
        a.title.toLowerCase().includes(q) ||
        a.excerpt.toLowerCase().includes(q) ||
        (a.tags || []).some((t) => t.toLowerCase().includes(q))
      ).slice(0, 6);

      if (matches.length === 0) {
        const emptyMsg = input.getAttribute("data-no-results") || "No results";
        dropdown.innerHTML = `<div class="search-result-item"><span class="search-result-meta">${emptyMsg}</span></div>`;
      } else {
        dropdown.innerHTML = matches.map((a) => `
          <a class="search-result-item" href="${rootPrefix}${lang}/articles/${a.slug}.html">
            <span class="search-result-title">${a.title}</span>
            <span class="search-result-meta">${a.category_label} · ${a.date}</span>
          </a>
        `).join("");
      }
      dropdown.classList.add("open");
    });

    document.addEventListener("click", (e) => {
      if (!input.contains(e.target) && !dropdown.contains(e.target)) {
        dropdown.classList.remove("open");
      }
    });
  }

  // 3. Home Category Filters
  function initCategoryFilters() {
    const pills = document.querySelectorAll(".filter-pill");
    const cards = document.querySelectorAll(".article-card[data-category]");
    if (!pills.length || !cards.length) return;

    pills.forEach((pill) => {
      pill.addEventListener("click", () => {
        const cat = pill.getAttribute("data-filter");
        pills.forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");

        cards.forEach((card) => {
          const cardCat = card.getAttribute("data-category");
          card.style.display = (cat === "all" || cardCat === cat) ? "" : "none";
        });
      });
    });
  }

  // 4. Interactive Table of Contents from H2 & H3
  function initTOC() {
    const tocList = document.getElementById("toc-list");
    const articleBody = document.querySelector(".article-body");
    if (!tocList || !articleBody) return;

    const headings = articleBody.querySelectorAll("h2, h3");
    if (!headings.length) {
      const box = document.getElementById("toc-box");
      if (box) box.style.display = "none";
      return;
    }

    tocList.innerHTML = "";
    headings.forEach((h, idx) => {
      if (!h.id) {
        h.id = `section-${idx + 1}`;
      }
      const li = document.createElement("li");
      li.className = h.tagName === "H3" ? "toc-item-h3" : "toc-item-h2";
      const a = document.createElement("a");
      a.href = `#${h.id}`;
      a.textContent = h.textContent;
      li.appendChild(a);
      tocList.appendChild(li);
    });
  }

  // 5. Social Sharing
  function initShareButtons() {
    const copyBtn = document.getElementById("share-copy-btn");
    if (copyBtn) {
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(window.location.href);
          const original = copyBtn.textContent;
          copyBtn.textContent = copyBtn.getAttribute("data-copied") || "Copied!";
          setTimeout(() => { copyBtn.textContent = original; }, 2000);
        } catch (_) {}
      });
    }
  }

  // 6. Newsletter Form
  function initNewsletter() {
    const form = document.getElementById("newsletter-form");
    const feedback = document.getElementById("newsletter-feedback");
    if (!form || !feedback) return;
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      feedback.style.display = "block";
      form.reset();
    });
  }

  // 7. Cookie Consent Banner
  function initCookieBanner() {
    const banner = document.getElementById("cookie-banner");
    if (!banner) return;
    if (!localStorage.getItem("pulsetech_cookie_consent")) {
      banner.classList.add("visible");
    }
    const accept = document.getElementById("cookie-accept");
    const essential = document.getElementById("cookie-essential");
    const saveChoice = (choice) => {
      localStorage.setItem("pulsetech_cookie_consent", choice);
      banner.classList.remove("visible");
      window.dispatchEvent(new CustomEvent("pulsetech:consent-updated", { detail: { choice } }));
    };
    if (accept) accept.addEventListener("click", () => saveChoice("all"));
    if (essential) essential.addEventListener("click", () => saveChoice("essential"));
  }

  // 8. Scroll-Reveal Fade-Up Micro-Interactions
  function initScrollReveal() {
    const items = document.querySelectorAll("[data-reveal]");
    if (!items.length) return;
    if (!("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("revealed"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("revealed");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    items.forEach((el) => io.observe(el));
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initSearch();
    initCategoryFilters();
    initTOC();
    initShareButtons();
    initNewsletter();
    initCookieBanner();
    initScrollReveal();
  });
})();
