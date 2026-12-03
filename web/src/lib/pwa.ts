import { signal } from "@preact/signals";

type InstallEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

export const pwaUpdate = signal(false);
export const installEvent = signal<InstallEvent | null>(null);
export const installed = signal(
  typeof window !== "undefined" &&
    window.matchMedia("(display-mode: standalone)").matches,
);

let updateServiceWorker: ((reload?: boolean) => Promise<void>) | null = null;

export function isPwaAvailable(): boolean {
  const secure =
    typeof window !== "undefined" &&
    (window.isSecureContext ||
      location.hostname === "localhost" ||
      location.hostname === "127.0.0.1");
  return secure && "serviceWorker" in navigator;
}

export async function registerPwa(enabled: boolean): Promise<void> {
  if (!isPwaAvailable()) return;
  if (!enabled) {
    const registrations = await navigator.serviceWorker.getRegistrations();
    registrations.forEach((registration) => {
      void registration.unregister();
    });
    return;
  }
  const { registerSW } = await import("virtual:pwa-register");
  updateServiceWorker = registerSW({
    immediate: true,
    onNeedRefresh() {
      pwaUpdate.value = true;
    },
    onOfflineReady() {
      // The shell is precached; nothing to interrupt the person with.
    },
  });
}

export function applyPwaUpdate(): void {
  pwaUpdate.value = false;
  void updateServiceWorker?.(true);
}

export function promptInstall(): Promise<"accepted" | "dismissed" | "unavailable"> {
  const event = installEvent.value;
  if (!event) return Promise.resolve("unavailable");
  return event.prompt().then(() => {
    installEvent.value = null;
    return event.userChoice.then((choice) => choice.outcome);
  });
}

if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    installEvent.value = event as InstallEvent;
  });
  window.addEventListener("appinstalled", () => {
    installed.value = true;
    installEvent.value = null;
  });
}
