"""Kaynak denetimi: config/sources.yaml içindeki her kaynağa küçük bir test isteği atar.

Çalıştırma:  uv run python -m eqds.audit.sources
Çıktı:       docs/sources_audit.json  ve  docs/sources.md
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx

from eqds import config

LOGIN_MARKERS = ("urs.earthdata.nasa.gov", "/login", "accounts.ecmwf.int")


def classify(status: int | None, final_url: str, auth: str, error: str | None) -> str:
    """Tek bir test isteğinin sonucunu sınıflandırır."""
    if error is not None or status is None:
        return "failed"
    redirected_to_login = any(marker in final_url for marker in LOGIN_MARKERS)
    if status in (401, 403) or redirected_to_login:
        return "auth_required" if auth == "account" else "blocked"
    if status in (200, 206):
        return "ok"
    if status == 204:
        return "ok_empty"
    return "failed"


def fill_dates(url: str) -> str:
    """Yalnızca yakın tarihli veri sunan servisler için {today} ve {day_minus_3} yer tutucularını doldurur."""
    today = datetime.now(timezone.utc).date()
    return url.replace("{today}", str(today)).replace("{day_minus_3}", str(today - timedelta(days=3)))


def probe(name: str, spec: dict) -> dict:
    spec = {**spec, "probe": fill_dates(spec["probe"])}
    headers = {"User-Agent": config.USER_AGENT}
    if spec.get("range"):
        headers["Range"] = "bytes=0-2047"
    result = {
        "name": name,
        "group": spec["group"],
        "use": spec["use"],
        "auth": spec["auth"],
        "latency_hours": spec.get("latency_hours"),
        "static": spec.get("static", False),
        "probe": spec["probe"],
    }
    status = None
    final_url = spec["probe"]
    error = None
    started = time.monotonic()
    try:
        with httpx.Client(follow_redirects=True, timeout=45, headers=headers) as client:
            with client.stream("GET", spec["probe"]) as response:
                status = response.status_code
                final_url = str(response.url)
                received = 0
                sample = b""
                for chunk in response.iter_bytes():
                    received += len(chunk)
                    if len(sample) < 300:
                        sample += chunk[: 300 - len(sample)]
                    if received > 200_000:  # büyük dosyanın tamamını indirme
                        break
                result["content_type"] = response.headers.get("content-type", "")
                result["bytes_read"] = received
                result["sample"] = sample[:160].decode("utf-8", errors="replace")
    except Exception as exc:  # ağ hataları kaynağa göre çok çeşitli; hepsi "failed" sayılır
        error = f"{type(exc).__name__}: {exc}"[:200]
    result["elapsed_s"] = round(time.monotonic() - started, 2)
    result["http_status"] = status
    result["final_url"] = final_url
    result["error"] = error
    result["result"] = classify(status, final_url, spec["auth"], error)
    # expect: yanıtta bulunması gereken metin; yoksa servis yanıt verse de veri gelmemiş demektir
    if result["result"] == "ok" and spec.get("expect") and spec["expect"] not in result.get("sample", ""):
        result["result"] = "ok_empty"
    return result


def run() -> list[dict]:
    sources = config.load("sources")["sources"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda item: probe(*item), sources.items()))


def render_markdown(results: list[dict], checked_at: str) -> str:
    labels = {
        "ok": "erişildi",
        "ok_empty": "erişildi (boş yanıt)",
        "auth_required": "hesap gerekli",
        "blocked": "engellendi",
        "failed": "başarısız",
    }
    lines = [
        "# Kaynak denetimi",
        "",
        f"Denetim zamanı: {checked_at} · Üreten: `uv run python -m eqds.audit.sources`",
        "",
        "Bu dosya otomatik üretilir. Elle yazılan kararlar `docs/source_decisions.md` içindedir.",
        "",
        "| Kaynak | Grup | Kullanım | Sonuç | HTTP | Süre (sn) | Gecikme (sa) | Hesap |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        latency = "statik" if r["static"] else r["latency_hours"]
        lines.append(
            f"| `{r['name']}` | {r['group']} | {r['use']} | {labels[r['result']]} | "
            f"{r['http_status'] or '-'} | {r['elapsed_s']} | {latency} | {r['auth']} |"
        )
    problems = [r for r in results if r["result"] in ("failed", "blocked")]
    if problems:
        lines += ["", "## Sorunlu kaynaklar", ""]
        for r in problems:
            detail = r["error"] or f"HTTP {r['http_status']} → {r['final_url']}"
            lines.append(f"- `{r['name']}`: {detail}")
    return "\n".join(lines) + "\n"


def main() -> None:
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    results = run()
    config.DOCS_DIR.mkdir(exist_ok=True)
    (config.DOCS_DIR / "sources_audit.json").write_text(
        json.dumps({"checked_at": checked_at, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (config.DOCS_DIR / "sources.md").write_text(render_markdown(results, checked_at), encoding="utf-8")
    for r in results:
        print(f"{r['result']:14s} {str(r['http_status']):4s} {r['elapsed_s']:6.1f}s  {r['name']}")


if __name__ == "__main__":
    main()
