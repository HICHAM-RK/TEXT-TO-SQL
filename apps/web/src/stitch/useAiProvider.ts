import {useEffect, useState} from 'react';
import {readAiProviders, type AiProviderStatus} from '../api';

export function useAiProvider() {
  const [active, setActive] = useState<AiProviderStatus | null | undefined>();
  useEffect(() => {
    const controller = new AbortController();
    readAiProviders(controller.signal)
      .then(providers => {
        if (!controller.signal.aborted) setActive(providers.find(item => item.default) ?? null);
      })
      .catch(() => {
        if (!controller.signal.aborted) setActive(null);
      });
    return () => controller.abort();
  }, []);
  return active;
}
