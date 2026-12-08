(() => {
"use strict";
const supportTg = window.Telegram && window.Telegram.WebApp;
let supportApiBase = "";
let supportToken = "";
let supportMe = null;
let supportSelected = null;
let supportTimer = null;
let supportBusy = false;

const supportStyle = document.createElement("style");
supportStyle.textContent = "#oneSupportShade{display:none;position:fixed;inset:0;z-index:1200;background:rgba(2,5,14,.92);backdrop-filter:blur(14px);padding:12px;overflow:auto;align-items:center;justify-content:center}#oneSupportShade.open{display:flex}#oneSupportPanel{width:min(720px,100%);height:min(820px,94dvh);min-height:480px;background:linear-gradient(180deg,#111a2d,#080d19);border:1px solid #34547d;border-radius:20px;color:#eef2ff;display:flex;flex-direction:column;overflow:hidden;font-family:Vazirmatn,Tahoma,sans-serif}.os-head{display:flex;align-items:center;justify-content:space-between;padding:14px 16px;border-bottom:1px solid #2a3d5a}.os-head strong{font-size:16px;color:#c8ddff}.os-close{background:#1a2b47;color:#fff;border:1px solid #456080;border-radius:10px;padding:8px 12px;font:inherit}.os-status{padding:8px 14px;color:#9fb5d8;font-size:12px;min-height:30px}.os-status.error{color:#ffaaaa}.os-layout{display:flex;flex:1;min-height:0;gap:0}.os-list{width:34%;min-width:120px;overflow:auto;border-left:1px solid #2a3d5a;padding:8px}.os-thread{width:100%;text-align:right;background:#121e32;border:1px solid #2a3d5a;color:#eef2ff;border-radius:11px;padding:10px;margin-bottom:7px;font:inherit;cursor:pointer}.os-thread.active{border-color:#6bb2ff;background:#1a2d49}.os-thread small{display:block;color:#9aa9c3;font-size:10px;margin-top:4px}.os-chat{flex:1;min-width:0;display:flex;flex-direction:column}.os-messages{flex:1;overflow:auto;padding:12px;display:flex;flex-direction:column;gap:9px}.os-bubble{max-width:88%;padding:10px 12px;border-radius:13px;background:#17243a;border:1px solid #2a3d5a;align-self:flex-start;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.8}.os-bubble.mine{align-self:flex-end;background:#173451;border-color:#37638d}.os-bubble small{display:block;color:#9aabc5;font-size:10px;margin-top:4px}.os-compose{display:flex;gap:8px;padding:10px;border-top:1px solid #2a3d5a}.os-compose textarea{flex:1;min-width:0;resize:none;min-height:44px;max-height:110px;background:#080f1e;border:1px solid #344763;border-radius:11px;color:#f4f7ff;padding:10px;font:13px Vazirmatn,Tahoma}.os-send{border:0;border-radius:11px;background:linear-gradient(180deg,#dceaff,#7caeea);color:#06101e;padding:0 16px;font:700 13px Vazirmatn,Tahoma}.os-send:disabled{opacity:.5}.os-actions{display:flex;gap:7px;padding:0 10px 10px}.os-action{background:#1a2b47;color:#eef5ff;border:1px solid #456080;border-radius:9px;padding:7px 10px;font:12px Vazirmatn,Tahoma}.os-empty{margin:auto;text-align:center;color:#9aa9c3;font-size:13px;padding:20px;line-height:2}@media(max-width:520px){#oneSupportShade{padding:5px}#oneSupportPanel{height:96dvh;min-height:420px;border-radius:14px}.os-list{width:36%;min-width:105px}.os-head{padding:11px}.os-bubble{max-width:94%}}";
document.head.appendChild(supportStyle);

const supportShade = document.createElement("div");
supportShade.id = "oneSupportShade";
supportShade.innerHTML = '<section id="oneSupportPanel" dir="rtl"><header class="os-head"><strong>💬 پشتیبانی OneNet</strong><button class="os-close" id="osClose">بستن ✕</button></header><div class="os-status" id="osStatus">در حال اتصال…</div><div class="os-layout"><aside class="os-list" id="osList" hidden></aside><main class="os-chat"><div class="os-messages" id="osMessages"><div class="os-empty">در حال دریافت گفتگو…</div></div><div class="os-compose"><textarea id="osInput" maxlength="4000" placeholder="پیام خود را بنویسید…"></textarea><button class="os-send" id="osSend">ارسال</button></div><div class="os-actions" id="osActions"></div></main></div></section>';
document.body.appendChild(supportShade);

const supportEl = id => document.getElementById(id);
const supportEsc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const supportStatus = (message, error=false) => {
  const el = supportEl("osStatus");
  el.textContent = message || "";
  el.className = "os-status" + (error ? " error" : "");
};
const supportUrl = path => supportApiBase + path;

async function supportConfig() {
  if (supportApiBase) return;
  const response = await fetch("./config.json", {cache:"no-store"});
  if (!response.ok) throw new Error("تنظیمات اتصال به API دریافت نشد.");
  const config = await response.json();
  if (!config || typeof config.supportApiBase !== "string" || !/^https:\/\/[a-zA-Z0-9.-]+$/.test(config.supportApiBase)) {
    throw new Error("آدرس اختصاصی API پشتیبانی هنوز در config.json تنظیم نشده است.");
  }
  supportApiBase = config.supportApiBase.replace(/\/+$/, "");
}
async function supportLogin() {
  await supportConfig();
  const initData = supportTg && supportTg.initData ? supportTg.initData : "";
  if (!initData) throw new Error("برای استفاده از پشتیبانی، فروشگاه را از داخل ربات باز کنید.");
  const response = await fetch(supportUrl("/auth/telegram"), {method:"POST",headers:{"X-Telegram-Init-Data":initData},mode:"cors",credentials:"omit",cache:"no-store"});
  const data = await response.json().catch(() => ({}));
  if (!response.ok || !data.access_token) throw new Error(data.detail || "ورود تلگرام به API ناموفق بود.");
  supportToken = data.access_token;
  supportMe = data.user;
}
async function supportApi(path, options={}) {
  if (!supportToken || !supportMe) await supportLogin();
  const send = () => fetch(supportUrl(path), {
    method:options.method || "GET",
    headers:Object.assign({"Authorization":"Bearer " + supportToken}, options.body ? {"Content-Type":"application/json"} : {}),
    body:options.body ? JSON.stringify(options.body) : undefined,
    mode:"cors",credentials:"omit",cache:"no-store"
  });
  let response = await send();
  if (response.status === 401) {
    supportToken = "";
    supportMe = null;
    await supportLogin();
    response = await send();
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || ("خطای API: " + response.status));
  return data;
}
function supportStatusLabel(status) {
  return status === "open" ? "جدید" : status === "waiting" ? "در انتظار پاسخ مشتری" : "بسته";
}
function supportRenderMessages(items) {
  const el = supportEl("osMessages");
  if (!items || !items.length) {
    el.innerHTML = '<div class="os-empty">هنوز پیامی در این گفتگو ثبت نشده است.</div>';
    return;
  }
  el.innerHTML = items.map(m => {
    const mine = Number(m.sender_id) === Number(supportMe.id);
    return '<div class="os-bubble ' + (mine ? "mine" : "") + '">' + supportEsc(m.message) + '<small>' + supportEsc(m.created_at || "") + '</small></div>';
  }).join("");
  el.scrollTop = el.scrollHeight;
}
function supportRenderThreads(items) {
  const list = supportEl("osList");
  list.hidden = false;
  list.innerHTML = items.length ? items.map(t =>
    '<button class="os-thread ' + (Number(t.id)===Number(supportSelected)?"active":"") + '" data-thread="' + Number(t.id) + '"><b>گفتگو #' + Number(t.id) + '</b><small>' + supportEsc(t.full_name || t.username || ("کاربر "+t.user_id)) + '</small><small>' + supportStatusLabel(t.status) + ' · ' + Number(t.message_count || 0) + ' پیام</small></button>'
  ).join("") : '<div class="os-empty">گفتگویی ثبت نشده است.</div>';
  list.querySelectorAll("[data-thread]").forEach(button => button.addEventListener("click", async () => {
    supportSelected = Number(button.dataset.thread);
    await supportRefresh();
  }));
}
async function supportRefresh() {
  if (!supportMe) return;
  try {
    if (supportMe.role === "owner" || supportMe.role === "admin") {
      const result = await supportApi("/support/threads?limit=100&offset=0");
      const items = result.items || [];
      supportRenderThreads(items);
      if (!items.length) {
        supportSelected = null;
        supportRenderMessages([]);
        supportEl("osActions").innerHTML = "";
        supportEl("osInput").disabled = true;
        supportEl("osSend").disabled = true;
        supportStatus("صندوق پشتیبانی خالی است.");
        return;
      }
      if (!items.some(t => Number(t.id) === Number(supportSelected))) supportSelected = Number(items[0].id);
      supportRenderThreads(items);
      const data = await supportApi("/support/threads/" + supportSelected + "/messages?limit=100&offset=0");
      supportRenderMessages(data.items || []);
      const thread = items.find(t => Number(t.id) === Number(supportSelected));
      const isClosed = !!thread && thread.status === "closed";
      supportEl("osInput").disabled = isClosed;
      supportEl("osSend").disabled = isClosed;
      supportEl("osActions").innerHTML = thread
        ? (isClosed ? '<button class="os-action" id="osReopenThread">بازگشایی گفتگو</button>' : '<button class="os-action" id="osCloseThread">بستن گفتگو</button>')
        : "";
      const closeButton = supportEl("osCloseThread");
      const reopenButton = supportEl("osReopenThread");
      if (closeButton) closeButton.onclick = () => supportSetStatus("closed");
      if (reopenButton) reopenButton.onclick = () => supportSetStatus("open");
      supportStatus("گفتگوی #" + supportSelected + " · " + (thread ? supportStatusLabel(thread.status) : ""));
    } else {
      const result = await supportApi("/me/support/threads?limit=50&offset=0");
      const active = (result.items || []).find(t => t.status === "open" || t.status === "waiting");
      supportEl("osList").hidden = true;
      if (!active) {
        supportSelected = null;
        supportRenderMessages([]);
        supportEl("osActions").innerHTML = "";
        supportStatus("برای شروع، پیام خود را بنویسید.");
        return;
      }
      supportSelected = Number(active.id);
      const data = await supportApi("/me/support/threads/" + supportSelected + "/messages?limit=100&offset=0");
      supportRenderMessages(data.items || []);
      supportEl("osActions").innerHTML = '<span class="os-status">گفتگو #' + supportSelected + ' · ' + supportStatusLabel(active.status) + '</span>';
      supportStatus("پیام‌های شما فقط برای مدیران OneNet قابل مشاهده است.");
    }
  } catch (error) {
    supportStatus(error.message, true);
  }
}
async function supportSetStatus(status) {
  try {
    await supportApi("/support/threads/" + supportSelected + "/status", {method:"POST",body:{status}});
    await supportRefresh();
  } catch (error) {
    supportStatus(error.message, true);
  }
}
async function supportSend() {
  const input = supportEl("osInput");
  const message = input.value.trim();
  if (!message || supportBusy) return;
  supportBusy = true;
  supportEl("osSend").disabled = true;
  try {
    if (supportMe.role === "owner" || supportMe.role === "admin") {
      if (!supportSelected) throw new Error("ابتدا یک گفتگو را انتخاب کنید.");
      await supportApi("/support/threads/" + supportSelected + "/reply", {method:"POST",body:{message}});
    } else if (supportSelected) {
      await supportApi("/me/support/threads/" + supportSelected + "/messages", {method:"POST",body:{message}});
    } else {
      const created = await supportApi("/me/support/threads", {method:"POST",body:{message}});
      supportSelected = Number(created.thread_id);
    }
    input.value = "";
    await supportRefresh();
  } catch (error) {
    supportStatus(error.message, true);
  } finally {
    supportBusy = false;
    supportEl("osSend").disabled = false;
  }
}
async function openSupportPanel() {
  supportShade.classList.add("open");
  if (supportTg && supportTg.expand) supportTg.expand();
  if (supportTimer) clearInterval(supportTimer);
  supportStatus("در حال اتصال به پشتیبانی…");
  try {
    await supportLogin();
    supportStatus((supportMe.role === "owner" || supportMe.role === "admin") ? "صندوق پشتیبانی مدیران" : "گفتگوی خصوصی با پشتیبانی OneNet");
    await supportRefresh();
    supportTimer = setInterval(() => {
      if (supportShade.classList.contains("open")) supportRefresh();
    }, 12000);
  } catch (error) {
    supportStatus(error.message, true);
  }
}
supportEl("osClose").addEventListener("click", () => {
  supportShade.classList.remove("open");
  if (supportTimer) clearInterval(supportTimer);
  supportTimer = null;
});
supportShade.addEventListener("click", event => {
  if (event.target === supportShade) supportEl("osClose").click();
});
supportEl("osSend").addEventListener("click", supportSend);
supportEl("osInput").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    supportSend();
  }
});
window.openSupport = openSupportPanel;
})();