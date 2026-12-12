(() => {
  'use strict';
  const $ = key => document.getElementById(key);
  const duration = Number(document.querySelector('main').dataset.duration);
  const rows = [...document.querySelectorAll('button[data-sec]')];
  const files = new Map();
  let selected;
  function seek(key) {
    const video = $('v' + key);
    if (!files.has(key) || video.readyState < 1 || !selected) return;
    video.pause();
    video.currentTime = Math.min(Number(selected.dataset.sec), Math.max(0, video.duration - 0.001));
  }
  function clear(key) {
    const video = $('v' + key);
    video.pause();
    video.removeAttribute('src');
    video.load();
    if (files.has(key)) URL.revokeObjectURL(files.get(key));
    files.delete(key);
  }
  for (const key of ['a', 'b']) {
    const video = $('v' + key);
    const note = $('o' + key);
    $(key).addEventListener('change', event => {
      const file = event.target.files[0];
      if (!file) return;
      clear(key);
      note.textContent = 'Checking video…';
      const url = URL.createObjectURL(file);
      files.set(key, url);
      video.src = url;
      event.target.value = '';
    });
    video.addEventListener('loadedmetadata', () => {
      if (video.currentSrc !== files.get(key)) return;
      if (!Number.isFinite(video.duration) || Math.abs(video.duration - duration) > 0.1) {
        note.textContent = 'Length mismatch. Choose the ' + duration + 's cut.';
        clear(key);
        return;
      }
      note.textContent = 'Loaded · ' + video.duration.toFixed(2) + 's';
      seek(key);
    });
    video.addEventListener('error', () => {
      if (!files.has(key)) return;
      note.textContent = 'Cannot play this file. Try a browser-compatible video.';
      clear(key);
    });
  }
  function select(row) {
    if (selected) selected.setAttribute('aria-pressed', 'false');
    selected = row;
    selected.setAttribute('aria-pressed', 'true');
    $('time').textContent = row.dataset.sec + 's';
    const values = [...row.querySelectorAll('b')].map(b => b.textContent);
    $('selection').textContent = row.dataset.sec + 's  ·  A ' + values[0] + '  ·  B ' + values[1] + '  ·  Gap ' + row.lastElementChild.firstChild.textContent;
    $('prev').disabled = row === rows[0];
    $('next').disabled = row === rows[rows.length - 1];
    $('cursor').setAttribute('visibility', 'visible');
    $('cursor').setAttribute('transform', 'translate(' + row.dataset.x + ' 0)');
    seek('a');
    seek('b');
  }
  document.querySelector('.steps').hidden = false;
  $('prev').addEventListener('click', () => select(rows[rows.indexOf(selected) - 1]));
  $('next').addEventListener('click', () => select(rows[rows.indexOf(selected) + 1]));
  rows.forEach(row => row.addEventListener('click', () => {
    select(row);
    document.querySelector('.videos').scrollIntoView({block: 'center'});
  }));
  select(rows.find(row => row.querySelector('small').textContent === 'Handoff') || rows[0]);
  window.addEventListener('pagehide', e => {
    if (!e.persisted) for (const url of files.values()) URL.revokeObjectURL(url);
  });
})();
