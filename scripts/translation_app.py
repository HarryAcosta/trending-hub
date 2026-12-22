#!/usr/bin/env python3
"""
PulseTech Local Python Translation App (Web UI + REST API)
Runs on http://127.0.0.1:8001 using Python 3 standard library only.

Endpoints:
  GET  /              -> Interactive browser UI for translating text/Markdown
  GET  /health        -> Health check JSON
  POST /api/translate -> JSON API { "text": "...", "source_lang": "en", "target_lang": "es", "is_markdown": false }
"""

import json
import os
import re
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, Tuple

PORT = int(os.environ.get("TRANSLATION_APP_PORT", "8001"))

# Built-in domain-aware phrase & vocabulary translation tables (EN <-> ES <-> FR)
PHRASES: Dict[Tuple[str, str], Dict[str, str]] = {
    ("en", "es"): {
        "Best AI Smartphones of 2026": "Los Mejores Smartphones con IA de 2026",
        "On-Device Models Tested": "Modelos Locales Probados",
        "Smart Rings vs Smartwatches": "Anillos Inteligentes vs Relojes Inteligentes",
        "Which Health Wearable Wins?": "¿Qué Wearable de Salud Gana?",
        "Foldable Laptops in 2026": "Portátiles Plegables en 2026",
        "Gimmick or Productivity Breakthrough?": "¿Moda o Revolución de Productividad?",
        "Matter 2.0 Smart Home Guide": "Guía de Hogar Inteligente Matter 2.0",
        "Seamless Multi-Brand Automation": "Automatización Multimarca Sin Fricción",
        "Solid-State Batteries Explained": "Baterías de Estado Sólido Explicadas",
        "What They Mean for Everyday Gadgets": "Qué Significan para tus Gadgets Diarios",
        "Best Mini PCs for Home Labs and Local AI in 2026": "Mejores Mini PCs para Home Labs e IA Local en 2026",
        "How Solar Power Banks Are Changing Off-Grid Remote Work": "Cómo las Baterías Solares Están Cambiando el Trabajo Remoto",
        "Key Trends Driving": "Tendencias Clave que Impulsan",
        "Performance and Efficiency Benchmarks": "Pruebas de Rendimiento y Eficiencia",
        "Ecosystem and Compatibility": "Ecosistema y Compatibilidad",
        "What to Look For Before Buying": "Qué Revisar Antes de Comprar",
        "Final Verdict": "Veredicto Final",
        "Conclusion": "Conclusión",
        "Bottom Line": "En Resumen",
        "Summary": "Resumen",
        "Quick Setup Checklist": "Lista Rápida de Configuración",
        "Why On-Device AI Matters Now": "Por Qué la IA Local Importa Ahora",
        "Privacy and Offline Speed": "Privacidad y Velocidad Sin Conexión",
        "Battery Impact in Real Use": "Impacto en la Batería en Uso Real",
        "Top Picks by Use Case": "Mejores Opciones por Caso de Uso",
        "Sleep and Recovery Accuracy": "Precisión en Sueño y Recuperación",
        "Battery Life and Subscriptions": "Autonomía y Suscripciones",
        "Ergonomics and Multitasking": "Ergonomía y Multitarea",
        "Who Should Buy One?": "¿Quién Debería Comprar Uno?",
        "How Solid-State Cells Work": "Cómo Funcionan las Celdas de Estado Sólido",
        "Safety and Longevity": "Seguridad y Longevidad",
        "smartphones": "smartphones",
        "battery life": "autonomía de batería",
        "smart home": "hogar inteligente",
        "artificial intelligence": "inteligencia artificial",
        "In this guide": "En esta guía",
        "everyday users": "usuarios diarios",
    },
    ("en", "fr"): {
        "Best AI Smartphones of 2026": "Meilleurs Smartphones IA de 2026",
        "On-Device Models Tested": "Modèles Locaux Testés",
        "Smart Rings vs Smartwatches": "Bagues Connectées vs Montres Connectées",
        "Which Health Wearable Wins?": "Quel Wearable Santé L'Emporte ?",
        "Foldable Laptops in 2026": "PC Portables Pliables en 2026",
        "Gimmick or Productivity Breakthrough?": "Gadget ou Révolution de Productivité ?",
        "Matter 2.0 Smart Home Guide": "Guide Maison Connectée Matter 2.0",
        "Seamless Multi-Brand Automation": "Automatisation Multi-Marques Fluide",
        "Solid-State Batteries Explained": "Batteries Solides Expliquées",
        "What They Mean for Everyday Gadgets": "Ce Qu'elles Changent pour vos Gadgets",
        "Best Mini PCs for Home Labs and Local AI in 2026": "Meilleurs Mini PC pour Home Labs et IA Locale en 2026",
        "How Solar Power Banks Are Changing Off-Grid Remote Work": "Comment les Batteries Solaires Transforment le Télétravail Nomade",
        "Key Trends Driving": "Tendances Clés de",
        "Performance and Efficiency Benchmarks": "Tests de Performance et d'Efficacité",
        "Ecosystem and Compatibility": "Écosystème et Compatibilité",
        "What to Look For Before Buying": "Points Clés Avant d'Acheter",
        "Final Verdict": "Verdict Final",
        "Conclusion": "Conclusion",
        "Bottom Line": "À Retenir",
        "Summary": "Résumé",
        "Quick Setup Checklist": "Liste de Configuration Rapide",
        "Why On-Device AI Matters Now": "Pourquoi l'IA Locale Compte Aujourd'hui",
        "Privacy and Offline Speed": "Confidentialité et Vitesse Hors Ligne",
        "Battery Impact in Real Use": "Impact sur la Batterie en Usage Réel",
        "Top Picks by Use Case": "Meilleurs Choix par Usage",
        "Sleep and Recovery Accuracy": "Précision du Sommeil et de la Récupération",
        "Battery Life and Subscriptions": "Autonomie et Abonnements",
        "Ergonomics and Multitasking": "Ergonomie et Multitâche",
        "Who Should Buy One?": "À Qui S'adresse-t-il ?",
        "How Solid-State Cells Work": "Comment Fonctionnent les Cellules Solides",
        "Safety and Longevity": "Sécurité et Longévité",
        "battery life": "autonomie",
        "smart home": "maison connectée",
        "artificial intelligence": "intelligence artificielle",
        "In this guide": "Dans ce guide",
        "everyday users": "utilisateurs quotidiens",
    },
    ("es", "en"): {
        "Guía Completa de Wi-Fi 7": "Complete Wi-Fi 7 Guide",
        "¿Merece la Pena Actualizar Tu Router?": "Is It Worth Upgrading Your Router?",
        "Qué Cambia Realmente con Wi-Fi 7": "What Actually Changes with Wi-Fi 7",
        "Menor Latencia en Gaming y Videollamadas": "Lower Latency for Gaming and Video Calls",
        "Cobertura en Casas Grandes": "Coverage in Large Homes",
        "Cuándo Conviene Actualizar": "When You Should Upgrade",
        "Conclusión": "Conclusion",
        "hogar conectado": "connected home",
        "velocidades reales": "real-world speeds",
    },
    ("es", "fr"): {
        "Guía Completa de Wi-Fi 7": "Guide Complet du Wi-Fi 7",
        "¿Merece la Pena Actualizar Tu Router?": "Faut-il Mettre à Jour Votre Routeur ?",
        "Qué Cambia Realmente con Wi-Fi 7": "Ce Qui Change Vraiment avec le Wi-Fi 7",
        "Menor Latencia en Gaming y Videollamadas": "Latence Réduite en Gaming et Visioconférence",
        "Cobertura en Casas Grandes": "Couverture dans les Grandes Maisons",
        "Cuándo Conviene Actualizar": "Quand Faut-il Mettre à Jour",
        "Conclusión": "Conclusion",
        "hogar conectado": "maison connectée",
        "velocidades reales": "débits réels",
    },
}


def translate_locally(text: str, source_lang: str, target_lang: str, is_markdown: bool = False) -> Tuple[str, str]:
    if not text.strip() or source_lang == target_lang:
        return text, "Original"

    mapping = PHRASES.get((source_lang, target_lang), {})
    result = text
    replaced_any = False

    # Apply longest phrases first
    for src, dst in sorted(mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        pattern = re.compile(re.escape(src), re.IGNORECASE)
        if pattern.search(result):
            result = pattern.sub(dst, result)
            replaced_any = True

    if replaced_any:
        return result, "LocalApp"

    # Clear fallback prefix if phrase wasn't in local dictionary
    tag = f"[{target_lang.upper()}]"
    if not is_markdown:
        return f"{tag} {result}", "LocalApp"

    out_lines = []
    for line in result.splitlines():
        s = line.strip()
        if not s:
            out_lines.append("")
        elif s.startswith(("### ", "## ", "# ", "- ", "> ")):
            prefix, rest = s.split(" ", 1)
            out_lines.append(f"{prefix} {tag} {rest}")
        else:
            out_lines.append(f"{tag} {line}")
    return "\n".join(out_lines), "LocalApp"


HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>PulseTech Python Translation App</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #0b1120; color: #f1f5f9; margin: 0; padding: 2rem; }
    .card { max-width: 820px; margin: 0 auto; background: #111827; border: 1px solid #1f2937; border-radius: 12px; padding: 1.75rem; }
    h1 { margin-top: 0; font-size: 1.5rem; }
    .row { display: flex; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    select, textarea, button { font-family: inherit; font-size: 0.95rem; border-radius: 8px; border: 1px solid #334155; background: #1e293b; color: #f1f5f9; padding: 0.6rem 0.8rem; }
    textarea { width: 100%; min-height: 140px; box-sizing: border-box; }
    button { background: #2563eb; border-color: #2563eb; font-weight: 600; cursor: pointer; }
    button:hover { background: #1d4ed8; }
    .meta { font-size: 0.85rem; color: #94a3b8; margin-top: 0.5rem; }
  </style>
</head>
<body>
  <div class="card">
    <h1>PulseTech Python Translation App</h1>
    <p class="meta">Local Python translation service running on port __PORT__ · API endpoint: <code>POST /api/translate</code></p>
    <div class="row">
      <label>From:
        <select id="src"><option value="en">English (EN)</option><option value="es">Español (ES)</option><option value="fr">Français (FR)</option></select>
      </label>
      <label>To:
        <select id="dst"><option value="es">Español (ES)</option><option value="fr">Français (FR)</option><option value="en">English (EN)</option></select>
      </label>
      <button id="go" type="button">Translate</button>
    </div>
    <textarea id="input" placeholder="Enter text or Markdown to translate...">Best AI Smartphones of 2026: On-Device Models Tested</textarea>
    <h3>Output</h3>
    <textarea id="output" readonly></textarea>
    <div id="status" class="meta"></div>
  </div>
  <script>
    document.getElementById("go").addEventListener("click", async () => {
      const res = await fetch("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: document.getElementById("input").value,
          source_lang: document.getElementById("src").value,
          target_lang: document.getElementById("dst").value,
          is_markdown: true
        })
      });
      const data = await res.json();
      document.getElementById("output").value = data.translated_text || "";
      document.getElementById("status").textContent = "Mode: " + (data.mode || "LocalApp");
    });
  </script>
</body>
</html>
"""


class TranslationHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: Dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(200, {"status": "ok", "service": "pulsetech-translation-app", "port": PORT})
            return
        if self.path in ("/", "/index.html"):
            body = HTML_UI.replace("__PORT__", str(PORT)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/api/translate":
            self._send_json(404, {"error": "Not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON"})
            return

        text = req.get("text", "")
        src = req.get("source_lang", "en").lower()
        dst = req.get("target_lang", "es").lower()
        is_md = bool(req.get("is_markdown", False))
        translated, mode = translate_locally(text, src, dst, is_md)
        self._send_json(200, {"translated_text": translated, "mode": mode, "source_lang": src, "target_lang": dst})

    def log_message(self, format: str, *args) -> None:
        return  # Keep daemon logs clean


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), TranslationHandler)
    print(f"PulseTech Python Translation App listening on http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
