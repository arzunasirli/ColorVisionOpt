"""Predeclared source, semantic and representative selection rules."""

from itertools import combinations

VIEWPORT = {"width": 1280, "height": 960}
ORDERS = {
    "minimum_deviation": (2, 1, 3),
    "maximum_separation": (1, 2, 3),
    "minimum_modeled_power": (3, 1, 2),
}
SAMPLE_FRACTIONS = ((.5, .5), (.25, .75), (.75, .25), (.75, .75), (.25, .25))
CRITICAL_FLOOR = 5.0
SCALE = 10.0


def role(selector, prop="background-color", policy="background", extra=()):
    return {"selector": selector, "property": prop, "policy_proxy": policy, "extra_properties": extra}


def context(name, selector, ink, surface, threshold, *, foreground_alpha=1, background_overlay=0):
    return {"id": name, "selector": selector, "foreground": ink, "background": surface,
            "minimum_ratio": threshold, "foreground_alpha": foreground_alpha,
            "black_overlay_alpha": background_overlay}


SHOP_ROLES = {
    "canvas": role("body"),
    "product_surface": role(".card"),
    "hero_surface": role("header.bg-dark, footer.bg-dark"),
    "hero_ink": role("header .text-white, footer p", "color"),
    "product_ink": role(".card-body", "color"),
    "action_ink": role(".card .btn-outline-dark", "color", extra=("border-top-color", "border-right-color",
                                                               "border-bottom-color", "border-left-color")),
    "sale_surface": role(".card .badge"),
    "sale_ink": role(".card .badge", "color"),
    "review_mark": role(".card .text-warning", "color", "warning"),
    "old_price": role(".card .text-muted", "color"),
}

SHOP_CONTEXTS = [
    context("hero-title", "header h1", "hero_ink", "hero_surface", 3),
    context("hero-subtitle", "header .lead", "#ffffff", "hero_surface", 4.5, foreground_alpha=.5),
    context("footer", "footer p", "hero_ink", "hero_surface", 4.5),
    context("product-title-price", ".card-body, .card-body h5", "product_ink", "product_surface", 4.5),
    context("struck-price", ".card .text-muted", "old_price", "product_surface", 4.5),
    context("product-action", ".card .btn-outline-dark", "action_ink", "product_surface", 4.5),
    context("rating-stars", ".card .text-warning", "review_mark", "product_surface", 3),
    context("sale-label", ".card .badge", "sale_ink", "sale_surface", 4.5),
]
STATUSES = ("primary", "warning", "success", "danger")
ADMIN_ROLES = {
    "canvas": role("body"),
    "title": role("main h1", "color"),
    "breadcrumb": role(".breadcrumb-item.active", "color"),
    "search_button": role("#btnNavbarSearch", policy="info"),
    "search_ink": role("#btnNavbarSearch", "color"),
}
ADMIN_CONTEXTS = [
    context("title", "main h1", "title", "canvas", 3),
    context("breadcrumb", ".breadcrumb-item.active", "breadcrumb", "canvas", 4.5),
    context("search-icon", "#btnNavbarSearch", "search_ink", "search_button", 3),
    context("search-boundary-against-input", "#btnNavbarSearch", "search_button", "#ffffff", 3),
]
for state in STATUSES:
    selector = f".card.bg-{state}"
    ADMIN_ROLES[state] = role(selector, policy="info" if state == "primary" else state)
    ADMIN_ROLES[f"{state}_ink"] = role(f"{selector}, {selector} .text-white", "color")
    ADMIN_CONTEXTS.extend([
        context(f"{state}-label", f"{selector} .card-body", f"{state}_ink", state, 4.5),
        context(f"{state}-link", f"{selector} .card-footer a", f"{state}_ink", state, 4.5,
                background_overlay=.03),
    ])


INTERFACES = {
    "shop": {
        "name": "Shop Homepage",
        "roles": SHOP_ROLES, "contexts": SHOP_CONTEXTS,
        "edges": [
            ("sale_surface", "product_surface", False),
            ("review_mark", "product_surface", False),
            ("action_ink", "product_surface", False),
            ("sale_surface", "review_mark", True),
            ("action_ink", "old_price", True),
        ],
    },
    "admin": {
        "name": "SB Admin",
        "roles": ADMIN_ROLES, "contexts": ADMIN_CONTEXTS,
        "edges": [(*pair, True) for pair in combinations(STATUSES, 2)] +
                 [(state, "canvas", False) for state in STATUSES] +
                 [("search_button", "canvas", False)],
    },
}
