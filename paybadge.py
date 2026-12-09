"""Razorpay's official "Payments Powered by Razorpay" badge, wherever paying comes up on the site.

The two images are Razorpay's own badge files from badges.razorpay.com (badge-light.png and badge-dark.png,
226 x 91 px), copied byte for byte into docs/img/razorpay/ so no page loads anything from another site.
They are shown at 113 x 45, half their pixel size, so they stay sharp on phones. Don't redraw or recolour them.

Rent autopay runs through Razorpay (src/autopay.sql, supabase/functions/razorpay-*). Since 1 January 2026
Razorpay's payment service is run by Razorpay Payments Private Limited, an RBI-authorised payment aggregator.

Where it appears: every footer (build.py, blog.py, adlp.py), the home page plan box, the order page, the order
tracker's autopay box (src/track.js), the autopay page, and the ad landing pages' "What you pay".
"""

ALT = "Payments powered by Razorpay"
ENTITY = "Razorpay Payments Private Limited, an RBI-authorised payment aggregator"
NOTE = "Secure rent autopay by UPI, card or net banking through Razorpay, an RBI-authorised payment aggregator."


def img(pre, tone="light", w=113, lazy=True):
    """the badge; tone "light" (white) or "dark" (slate)"""
    h = round(w * 91 / 226)
    return (f'<img class="rzp" src="{pre}img/razorpay/badge-{tone}.png" alt="{ALT}" width="{w}" height="{h}"'
            + (' loading="lazy"' if lazy else "") + ' decoding="async">')


def footer_row(pre):
    """the line above the copyright in every footer; the badge opens the autopay page"""
    return (f'<div class="rzpf"><a href="{pre}autopay/" title="How rent autopay works">{img(pre)}</a>'
            f'<span>{NOTE}</span></div>')


def line(pre, text, lazy=True):
    """the badge with a short line of text beside it, on a light background"""
    return f'<div class="rzpl">{img(pre, lazy=lazy)}<p class="rzpt">{text}</p></div>'


CSS = (".rzp{display:block;width:113px;max-width:100%;height:auto}"
       ".rzpf{display:flex;align-items:center;gap:10px 16px;flex-wrap:wrap;margin:0 0 18px;font-size:13.5px;line-height:1.45}"
       ".rzpf a{display:block;flex:none;border-radius:6px}.rzpf span{flex:1 1 240px}"
       ".rzpl{display:flex;align-items:center;gap:10px 14px;margin:14px 0 0}.rzpl .rzp{flex:none}"
       ".rzpl .rzpt{margin:0;font-size:13.5px;line-height:1.45;color:var(--mut,#5d6b61)}.fm .rzpl{margin:0}")
