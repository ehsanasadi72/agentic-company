import { useEffect } from 'react';

export function useLinkedSection(prefix: string, ready: boolean, scope?: string) {
  useEffect(() => {
    if (!ready) return;
    let frame = 0;
    function focusSection() {
      const id = window.location.hash.slice(1);
      if (!id.startsWith(prefix)) return;
      window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        const section = document.getElementById(id);
        if (!section) return;
        const details = section.closest('details');
        if (details) details.open = true;
        section.focus({preventScroll: true});
        section.scrollIntoView({block:'start'});
      });
    }
    focusSection();
    window.addEventListener('hashchange', focusSection);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener('hashchange', focusSection);
    };
  }, [prefix, ready, scope]);
}
