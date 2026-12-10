() => {
  function path(el) {
    if (el === document.body) return "body";
    const siblings = [...el.parentElement.children];
    return path(el.parentElement) + " > :nth-child(" + (siblings.indexOf(el) + 1) + ")";
  }
  const rules = [];
  let inaccessible = 0;
  function collect(list) {
    for (const rule of list) {
      if (rule.selectorText && rule.style) rules.push(rule);
      else if (rule.cssRules && (!rule.conditionText || rule.constructor.name !== "CSSMediaRule" ||
               matchMedia(rule.conditionText).matches)) collect(rule.cssRules);
    }
  }
  for (const sheet of document.styleSheets) {
    try { collect(sheet.cssRules); } catch { inaccessible++; }
  }
  const declarations = (el, prop) => [...rules].reverse().filter(r => {
    try { return (r.style.getPropertyValue(prop) || (prop === "background-color" && r.style.background))
                  && el.matches(r.selectorText); } catch { return false; }
  }).slice(0, 4).map(r => [r.selectorText, r.style.getPropertyValue(prop) || r.style.background]);
  // Remove transient measurement styles from declaration hints.
  const rows = [];
  for (const el of [document.body, ...document.body.querySelectorAll("*")]) {
    if (el.namespaceURI !== "http://www.w3.org/1999/xhtml") continue;
    const tag = el.localName, st = getComputedStyle(el), box = el.getBoundingClientRect();
    if (!el.checkVisibility({checkOpacity:true, checkVisibilityCSS:true}) || st.visibility !== "visible" ||
        !box.width || !box.height || box.bottom <= 0 || box.right <= 0 ||
        box.top >= innerHeight || box.left >= innerWidth) continue;
    const direct = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    const aria = el.getAttribute("role") || "", label = el.getAttribute("aria-label") || "";
    const control = ["button","a"].includes(tag) || ["button","link"].includes(aria);
    const image = ["canvas","img","video","iframe","object"].includes(tag);
    const chain = [];
    for (let n = el; n; n=n.parentElement) {
      const c = getComputedStyle(n);
      chain.push({path: n === document.documentElement ? "html" : path(n),
        color:c.backgroundColor,image:c.backgroundImage,
        effect:c.opacity !== "1" || c.filter !== "none" || c.mixBlendMode !== "normal"});
    }
    const center = document.elementFromPoint(Math.min(innerWidth-1, Math.max(0, box.x+box.width/2)),
                                             Math.min(innerHeight-1, Math.max(0, box.y+box.height/2)));
    const parent=el.parentElement;
    rows.push({path:path(el),parent:parent===document.documentElement?"html":path(parent),
      tag, aria, label, classes:[...el.classList],
      parent_classes:[...parent.classList], parent_tag:parent.localName,
      graphic_context:!!parent.closest('[role="img"][aria-label]'),
      direct, control, image, svg:!!el.querySelector(':scope > svg'),
      covered: !!center && !el.contains(center) && !center.contains(el),
      box:[box.x,box.y,box.width,box.height].map(x=>+x.toFixed(2)),
      fg:st.color,bg:st.backgroundColor,font:parseFloat(st.fontSize),bold:Number(st.fontWeight)>=700,
      chain, fg_rules: direct || control ? declarations(el,"color") : [],
      bg_rules: st.backgroundColor!=="rgba(0, 0, 0, 0)" ? declarations(el,"background-color") : []});
  }
  return {rows, inaccessible_stylesheets:inaccessible};
}
