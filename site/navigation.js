// Without scripting the links wrap beneath the masthead on narrow screens.
const masthead = document.querySelector('.site-header');
const menu = masthead.querySelector('.menu-toggle');
const navigation = document.getElementById('navigation');
const narrow = matchMedia('(max-width: 52rem)');

function setMenu(open) {
  menu.hidden = !narrow.matches;
  menu.setAttribute('aria-expanded', String(open));
  menu.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
  navigation.hidden = narrow.matches && !open;
}

setMenu(false);
narrow.addEventListener('change', () => setMenu(false));
menu.addEventListener('click', () => setMenu(navigation.hidden));
document.addEventListener('click', (event) => {
  if (!menu.hidden && !menu.contains(event.target)) setMenu(false);
});
masthead.addEventListener('focusout', (event) => {
  if (event.relatedTarget && !masthead.contains(event.relatedTarget)) setMenu(false);
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !menu.hidden && !navigation.hidden) {
    setMenu(false);
    menu.focus();
  }
});
