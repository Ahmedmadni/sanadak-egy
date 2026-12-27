#!/usr/bin/env python3
"""Real storefront checkout with synthetic HTTP fixtures and cart storage faults.
No live tenants, orders, authentication or production data are used.
"""
import json, os, sys, time, urllib.request, urllib.error
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
BASE=os.environ.get("SANADAK_BASE_URL","http://127.0.0.1:4174").rstrip("/")
BROWSER=os.environ.get("CHROMIUM_EXECUTABLE")
assert urlparse(BASE).hostname in ("127.0.0.1", "localhost"), "local test server required"
TENANT="00000000-0000-4000-8000-000000000101"
ITEM="00000000-0000-4000-8000-000000000102"
STORE={"id":TENANT,"slug":"synthetic-cart-audit","name":"Synthetic audit store","category":"shops","area":"Test","phone":None,"description":"Synthetic storefront fixture","image_url":None,"cover_url":None,"verified_at":None}
PRODUCT={"id":ITEM,"name":"Synthetic audit item","price":20,"currency":"EGP","image_url":None,"stock":5,"variants":[],"description":"Synthetic product","duration_minutes":None}

for i in range(60):
    try:
        with urllib.request.urlopen(BASE+"/api/health",timeout=3) as r:
            if r.status==200: break
    except Exception: time.sleep(1)
else: raise RuntimeError("localhost server not ready")
with urllib.request.urlopen(BASE+"/store/synthetic-cart-audit", timeout=90) as response:
    assert response.status == 200, "store server render failed"

def scenario(browser, mode):
    ctx=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    page=ctx.new_page()
    errors=[]; console=[]; orders=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("console",lambda m:console.append(m.text) if m.type=="error" else None)
    def fixture(route):
        url=route.request.url
        if not url.startswith(BASE+"/"):
            route.abort(); return
        if "/test-supabase/" not in url:
            route.continue_(); return
        if "/rest/v1/storefront_tenants" in url: route.fulfill(json=[STORE]); return
        if "/rest/v1/storefront_catalog_items" in url: route.fulfill(json=[PRODUCT]); return
        if "/rest/v1/rpc/create_order" in url:
            orders.append(route.request.post_data_json)
            route.fulfill(json=[{"order_id":"00000000-0000-4000-8000-000000000103","serial_no":1234,"subtotal":20,"total":20,"currency":"EGP"}]); return
        if "/rest/v1/" in url: route.fulfill(json=[]); return
        route.fulfill(status=200,json={})
    page.route("**/*",fixture)
    if mode=="quota":
        page.add_init_script("""(() => {
          const old=Storage.prototype.setItem;
          Storage.prototype.setItem=function(k,v){
            if(this===window.localStorage && String(k).startsWith('sanadak-store-cart:') && v!=='[]')
              throw new DOMException('Synthetic cart quota reached','QuotaExceededError');
            return old.call(this,k,v);
          };
        })()""")
    elif mode=="unavailable":
        page.add_init_script("""(() => {
          const get=Storage.prototype.getItem, remove=Storage.prototype.removeItem, set=Storage.prototype.setItem;
          const bad=k=>String(k).startsWith('sanadak-store-cart:');
          Storage.prototype.getItem=function(k){if(this===window.localStorage && bad(k)) throw new DOMException('Synthetic cart storage unavailable','SecurityError');return get.call(this,k)};
          Storage.prototype.removeItem=function(k){if(this===window.localStorage && bad(k)) throw new DOMException('Synthetic cart storage unavailable','SecurityError');return remove.call(this,k)};
          Storage.prototype.setItem=function(k,v){if(this===window.localStorage && bad(k)) throw new DOMException('Synthetic cart storage unavailable','SecurityError');return set.call(this,k,v)};
        })()""")
    try:
        page.goto(BASE+"/store/synthetic-cart-audit",wait_until="domcontentloaded",timeout=60000)
        page.get_by_text(PRODUCT["name"],exact=True).wait_for(timeout=60000)
        page.get_by_role("button",name="أضف",exact=True).click(timeout=20000)
        page.get_by_role("button",name="أضف إلى السلة",exact=False).click(timeout=20000)
        if mode=="control":
            page.wait_for_function("(key) => JSON.parse(localStorage.getItem(key) || '[]').length === 1", arg="sanadak-store-cart:"+TENANT, timeout=20000)
            saved = page.evaluate("(key) => JSON.parse(localStorage.getItem(key))", "sanadak-store-cart:"+TENANT)
            assert saved==[{"id":ITEM,"qty":1,"variant":None}],saved
            page.reload(wait_until="domcontentloaded",timeout=60000)
            page.get_by_text(PRODUCT["name"],exact=True).wait_for(timeout=60000)
        page.get_by_role("button",name="عرض السلة",exact=False).click(timeout=20000)
        warning=page.get_by_text("تعذر حفظ السلة في المتصفح.",exact=False)
        if mode=="control":
            expect(warning).to_have_count(0)
        else:
            expect(warning).to_be_visible(timeout=5000)
        page.get_by_placeholder("الاسم",exact=True).fill("Synthetic Buyer")
        page.get_by_placeholder("رقم الهاتف",exact=True).fill("01000000000")
        page.get_by_role("button",name="تأكيد الطلب",exact=True).click(timeout=20000)
        expect(page.get_by_text("تم إرسال الطلب إلى",exact=False)).to_be_visible(timeout=20000)
        expect(page.get_by_text("#1234",exact=True)).to_be_visible(timeout=5000)
        assert len(orders)==1,orders
        assert not errors,errors
        assert orders[0]["_items"]==[{"item_id":ITEM,"qty":1,"variants":{}}],orders
        print(json.dumps({"mode":mode,"result":"PASS","orders":len(orders),"page_errors":errors},ensure_ascii=False),flush=True)
        return True
    except Exception as e:
        print(json.dumps({"mode":mode,"result":"FAIL","error":str(e)[:650],"page_errors":errors,"console":console[-4:],"body":page.locator("body").inner_text()[:800],"orders":len(orders)},ensure_ascii=False),flush=True)
        return False
    finally: ctx.close()

with sync_playwright() as p:
    kw={"args":["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]}
    if BROWSER: kw["executable_path"]=BROWSER
    browser=p.chromium.launch(**kw)
    results=[scenario(browser,mode) for mode in ["control","quota","unavailable"]]
    browser.close()
    sys.exit(0 if all(results) else 1)
