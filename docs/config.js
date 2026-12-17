// Rentilla settings: Supabase project URL + PUBLIC (publishable) key.
// Use ONLY the publishable key here. NEVER put the secret / service_role key or your database password here.
window.RENTILLA_CONFIG = {
  supabaseUrl: "https://pnxdpazzldnijvltdgto.supabase.co",
  supabaseAnonKey: "sb_publishable_IpWrHSdKWVZj_d5_Jumfcw_9YyBy9_H"
};

// Google Ads conversion tracking (account 760-744-4956). These IDs are public and safe to publish.
// To switch tracking off, set tag to "".
window.RENTILLA_CONFIG.googleAds = {
  tag: "GTM-PMSW3K8P",
  booking: "AW-11137456644/HQA5CN-fpM4dEIS04L4p",  // order or special request placed on /order/
  whatsapp: "AW-11137456644/jmfCCOKfpM4dEIS04L4p", // tap on any WhatsApp link
  call: "AW-11137456644/RJZyCOWfpM4dEIS04L4p"      // tap on any phone (tel:) link
};
(function () {
  var G = window.RENTILLA_CONFIG.googleAds || {};
  // Public pages only: staff pages and customer account pages stay tag-free.
  if (!G.tag || /^\/(admin|driver|profile|autopay|track)(\/|$)/.test(location.pathname)) return;
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  window.gtag("js", new Date());
  var s = document.createElement("script");
  s.async = true;
  s.src = "https://www.googletagmanager.com/gtm.js?id=" + G.tag;
  document.head.appendChild(s);
  function conv(sendTo, extra) {
    if (!sendTo) return;
    var p = { send_to: sendTo };
    if (extra) for (var k in extra) if (extra[k] !== undefined && extra[k] !== null && extra[k] !== "") p[k] = extra[k];
    window.gtag("event", "conversion", p);
  }
  document.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var h = a.getAttribute("href") || "";
    if (/^https?:\/\/(wa\.me|api\.whatsapp\.com|web\.whatsapp\.com)\//i.test(h)) conv(G.whatsapp);
    else if (/^tel:/i.test(h)) conv(G.call);
  }, true);
  // The order page calls this once an order or a special request has been saved.
  window.rentillaTrackBooking = function (monthlyRent, orderCode) {
    conv(G.booking, { value: Number(monthlyRent) || 0, currency: "INR", transaction_id: orderCode });
  };
})();
