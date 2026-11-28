import { useCallback, useEffect, useRef, useState } from 'react';
import { parseRoute } from './routes';
import {invalidateReadContext} from './pendingReads';

function workspaceScope(pathname:string){const route=parseRoute(pathname);return route.screen==='workspace'?route.workspaceId:null;}
let spaNavigationHappened=false;
export function hasSpaNavigation(){return spaNavigationHappened;}

export function useRoute() {
  const [pathname, setPathname] = useState(window.location.pathname);
  const scope=useRef(workspaceScope(window.location.pathname));
  const changeContext=(pathname:string)=>{const next=workspaceScope(pathname);if(scope.current!==next){invalidateReadContext();scope.current=next;}};
  useEffect(() => {
    const update = () => {changeContext(window.location.pathname);spaNavigationHappened=true;setPathname(window.location.pathname);};
    window.addEventListener('popstate', update);
    return () => window.removeEventListener('popstate', update);
  }, []);
  const navigate = useCallback((path: string) => {
    changeContext(new URL(path,window.location.origin).pathname);
    spaNavigationHappened=true;
    if (window.location.pathname !== path) window.history.pushState(null, '', path);
    setPathname(window.location.pathname);
    window.scrollTo({ top: 0 });
  }, []);
  useEffect(() => {
    function followInternalLink(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a[href]') : null;
      if (!link || link.hasAttribute('download') || (link.target && link.target !== '_self')) return;
      const url = new URL(link.href);
      if (url.origin !== window.location.origin || url.pathname === window.location.pathname ||
          !scope.current || workspaceScope(url.pathname) !== scope.current) return;
      event.preventDefault();
      navigate(url.pathname + url.search + url.hash);
    }
    document.addEventListener('click', followInternalLink);
    return () => document.removeEventListener('click', followInternalLink);
  }, [navigate]);
  return { route: parseRoute(pathname), navigate };
}
