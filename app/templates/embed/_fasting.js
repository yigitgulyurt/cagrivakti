function fastingTarget(info, next) {
    if (!info.day) return null;
    if (next === 0) return {index:0, label:'Sahurun bitmesine', sign:'night'};
    if (next > 0 && next <= 4) return {index:4, label:'İftara kalan süre', sign:next === 4 ? 'soon' : 'day'};
    return {meal:true, sign:info.tomorrow ? 'meal' : 'eid'};
}
function updateMahya(el, focus) {
    const sign = focus?.sign || 'welcome';
    if (el.dataset.sign === sign) return;
    el.dataset.sign = sign;
    el.style.setProperty('--mahya', "url('/static/ui/mahya-v3.svg?v=2#" + sign + "')");
}
