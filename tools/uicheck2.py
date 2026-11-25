"""Dashboard + nav UI check in Chromium (dev only).

Target the app with MEALGRID_BASE_URL (defaults to the local dev server), so it
works unchanged against a preview host or a split deployment.
"""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = os.environ.get("MEALGRID_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
bad = 0


async def main():
    global bad
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for width in (1280, 1024, 390, 320):
            page = await browser.new_page(viewport={"width": width, "height": 900})
            errors = []
            page.on("pageerror", lambda e: errors.append("pageerror: " + e.message))
            page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
            await page.goto(BASE + "/login", wait_until="networkidle")
            await page.fill("input[name=email]", "cenius@cenius.ai")
            await page.fill("input[type=password]", "cenius")
            await page.click("button[type=submit]")
            await page.wait_for_load_state("networkidle")

            for path in ("/dashboard", "/", "/shopping-list", "/pantry"):
                errors.clear()
                resp = await page.goto(BASE + path, wait_until="networkidle")
                await page.wait_for_timeout(250)
                m = await page.evaluate(
                    """() => {
                      const nav = document.querySelector('.site-nav');
                      const links = [...document.querySelectorAll('.site-nav a')];
                      const rects = links.map(a => { const r = a.getBoundingClientRect(); return {t: a.textContent.trim(), x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)}; });
                      const rows = new Set(rects.map(r => r.y)).size;
                      const stats = document.querySelectorAll('.stat').length;
                      const meters = document.querySelectorAll('meter.meter').length;
                      const main = (document.querySelector('main') || document.body).innerText;
                      return {
                        hscroll: document.documentElement.scrollWidth > window.innerWidth + 1,
                        navRows: rows, links: rects,
                        stats: stats, meters: meters,
                        mainChars: main.trim().length,
                        clutter: (main.match(/\\b(nan|NaN|None|null|undefined)\\b/) || [''])[0],
                        navOverflow: nav ? nav.scrollWidth > nav.clientWidth + 1 : false
                      };
                    }"""
                )
                fail = (
                    (resp.status if resp else 0) >= 400
                    or errors
                    or m["hscroll"]
                    or m["navOverflow"]
                    or m["mainChars"] < 80
                    or m["clutter"]
                )
                if fail:
                    bad = 1
                print(("FAIL " if fail else "ok   "), width, path, m["stats"], m["meters"], "navRows", m["navRows"],
                      "hscroll", m["hscroll"], "chars", m["mainChars"], errors[:2])
                if width == 1280 and path == "/dashboard":
                    print("      nav links:", m["links"])
            await page.close()
        await browser.close()
    print("UI CHECK", "FAIL" if bad else "OK")
    sys.exit(bad)


asyncio.run(main())
