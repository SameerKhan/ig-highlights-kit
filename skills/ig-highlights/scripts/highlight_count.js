// Paste into the page (javascript_tool) while a highlight is open at
// instagram.com/stories/highlights/<id>/. Returns the number of stories in the
// highlight by counting the progress-bar segments at the top of the viewer.
// The result is an array like [1, 22, 1]: the large number is the count (the
// 1s are other thin bars). Read it before and after an edit.
(() => {
  const s = document.querySelector('section');
  if (!s) return 'no story viewer open';
  const bars = [...s.querySelectorAll('div')].filter(d => {
    const r = d.getBoundingClientRect();
    return r.top < 40 && r.height > 0 && r.height <= 4 && r.width > 3;
  });
  const byParent = new Map();
  bars.forEach(b => byParent.set(b.parentElement, (byParent.get(b.parentElement) || 0) + 1));
  return [...byParent.values()];
})()
