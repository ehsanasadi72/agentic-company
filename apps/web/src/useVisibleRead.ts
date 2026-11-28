import {useEffect, useState} from 'react';
import {ApiError} from './api';

const POLL_MS = 15_000;
const MAX_POLLS = 12;

/** Keep readbacks bounded and pause background work while the document is hidden. */
export function useVisibleRead<T>(
  read: ((signal: AbortSignal) => Promise<T>) | null,
  refreshKey: string | number,
  shouldPoll: (result: T) => boolean,
) {
  const [result, setResult] = useState<{source: typeof read; data: T | null; error: boolean} | null>(null);
  useEffect(() => {
    if (!read) return;
    let request: AbortController | null = null;
    let timer: number | undefined;
    let remaining = MAX_POLLS;

    async function refresh() {
      if (!read || request || document.hidden) return;
      const controller = new AbortController();
      request = controller;
      try {
        const data = await read(controller.signal);
        if (controller.signal.aborted) return;
        setResult({source: read, data, error: false});
        if (!document.hidden && shouldPoll(data) && remaining > 0) {
          remaining -= 1;
          timer = window.setTimeout(() => void refresh(), POLL_MS);
        }
      } catch (cause) {
        if (controller.signal.aborted) return;
        // Fail closed if access or the scope has changed.
        const keep = cause instanceof ApiError && cause.status >= 500;
        setResult(previous => ({source: read, data: keep && previous?.source === read ? previous.data : null, error: true}));
      } finally {
        if (request === controller) request = null;
      }
    }

    function onVisibilityChange() {
      window.clearTimeout(timer);
      if (document.hidden) {
        request?.abort();
        request = null;
      } else {
        remaining = MAX_POLLS;
        void refresh();
      }
    }

    document.addEventListener('visibilitychange', onVisibilityChange);
    void refresh();
    return () => {
      request?.abort();
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [read, refreshKey, shouldPoll]);

  const current = result?.source === read ? result : null;
  return {data: current?.data ?? null, error: current?.error ?? false, loading: !!read && !current};
}
