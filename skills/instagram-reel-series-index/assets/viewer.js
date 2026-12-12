(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const list = new Map();
  const jump = $('jump');
  document.querySelectorAll('li[data-part]').forEach(item => {
    const n = Number(item.dataset.part);
    const title = item.querySelector('b').textContent;
    list.set(n, {title, anchor: item.querySelector('a')});
    jump.add(new Option('Part ' + n + ' · ' + title, String(n)));
  });
  const first = list.keys().next().value;
  const nav = (id,n,label) => {
    const button = $(id);
    button.hidden = !list.has(n);
    if (!button.hidden) {
      button.href = '#part-' + n;
      button.textContent = label + n;
    } else {
      button.removeAttribute('href');
    }
  };
  const update = () => {
    const raw = location.hash;
    const match = /^#part-([1-9][0-9]{0,3})$/.exec(raw);
    const requested = match ? Number(match[1]) : first;
    const absent = !list.has(requested) || (raw && !match);
    $('notice').hidden = !absent;
    $('feature').hidden = Boolean(absent);
    const n = absent ? first : requested;
    const info = list.get(n);
    $('number').textContent = String(n).padStart(2,'0');
    $('number').toggleAttribute('data-long',n>=100);
    $('label').textContent = info.title;
    $('watch').href = info.anchor.href;
    $('watch').textContent = 'Watch part ' + n + ' on Instagram ↗';
    jump.value = absent ? '' : String(n);
    $('share').hidden = Boolean(absent) || !['http:','https:'].includes(location.protocol) || !navigator.clipboard;
    $('result').textContent = '';
    nav('prev',n-1,'← Part ');
    nav('next',n+1,'Next · Part ');
    nav('first',first,'Start at part ');
    $('first').hidden = !absent && n === first;
    list.forEach((entry,index) => {
      if (index === n && !absent) entry.anchor.setAttribute('aria-current','true');
      else entry.anchor.removeAttribute('aria-current');
    });
  };
  jump.addEventListener('change',() => {
    if (jump.value) location.hash = 'part-' + jump.value;
  });
  $('share').addEventListener('click',async () => {
    const url = new URL(location.href);
    url.search = '';
    url.hash = 'part-' + jump.value;
    try {
      await navigator.clipboard.writeText(url.href);
      $('result').textContent = 'Episode link copied';
    } catch {
      $('result').textContent = url.href;
    }
  });
  window.addEventListener('hashchange',() => {
    update();
    const target = $('notice').hidden ? $('feature') : $('notice');
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'nearest'});
  });
  update();
  $('controls').hidden = false;
  jump.hidden = false;
})();
