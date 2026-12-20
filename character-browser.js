(() => {
  'use strict';

  function normalize(value) {
    return value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  }

  function setupCharacterFilter(directory) {
    const filter = directory.querySelector('.nt-character-filter');
    const input = filter.querySelector('input');
    const status = filter.querySelector('[role="status"]');
    const tiles = [...directory.querySelectorAll('ul > li')].map(item => ({
      item,
      name: normalize(item.textContent)
    }));

    function update() {
      const terms = normalize(input.value).trim().split(/\s+/).filter(Boolean);
      let matches = 0;
      for (const { item, name } of tiles) {
        const match = terms.every(term => name.includes(term));
        item.hidden = !match;
        if (match) matches++;
      }

      status.textContent = terms.length
        ? (matches ? `${matches} of ${tiles.length} characters` : 'No matching characters')
        : '';
    }

    filter.hidden = false;
    input.addEventListener('input', update);
    window.addEventListener('pageshow', update);
    update();
  }

  document.querySelectorAll('.nt-character-directory').forEach(setupCharacterFilter);
})();

(() => {
  const directory = document.querySelector('.nt-character-directory');
  if (!directory || document.body.hasAttribute('data-nt-character-page')) return;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'btn-secondary';
  directory.append(button);
  function toggle(open) {
    document.body.classList.toggle('nt-directory-only', !open);
    button.setAttribute('aria-expanded', String(open));
    button.textContent = open ? 'Hide all clips' : 'Show all clips & packs';
  }
  function reveal() {
    const target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (target && !directory.contains(target)) {
      toggle(true);
      target.scrollIntoView();
    }
  }
  button.onclick = () => toggle(button.getAttribute('aria-expanded') !== 'true');
  toggle(false);
  reveal();
  window.addEventListener('hashchange', reveal);
})();
