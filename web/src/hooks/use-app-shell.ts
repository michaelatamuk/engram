import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import { flushQueue, online } from "../lib/offline";
import { registerPwa } from "../lib/pwa";
import {
  applyAppearance,
  captureOpen,
  focusMode,
  helpOpen,
  navigate,
  paletteOpen,
  route,
  searchResults,
  selected,
  startRouter,
} from "../store";

export function useAppShell() {
  const mobileMenu = useSignal(false);
  useEffect(() => startRouter(), []);

  useEffect(() => {
    api
      .settings()
      .then((data) => {
        const themeItem = data.settings.find(
          (item) => item.key === "appearance.theme",
        );
        const sizeItem = data.settings.find(
          (item) => item.key === "appearance.text_size",
        );
        const pwaItem = data.settings.find(
          (item) => item.key === "privacy.offline_app",
        );
        applyAppearance(
          String(themeItem?.value ?? "system"),
          String(sizeItem?.value ?? "medium"),
        );
        void registerPwa(Boolean(pwaItem?.value));
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (online.value) void flushQueue();
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        target?.tagName === "INPUT" || target?.tagName === "TEXTAREA";

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        paletteOpen.value = !paletteOpen.value;
        return;
      }

      if (
        ((event.metaKey || event.ctrlKey) &&
          event.shiftKey &&
          event.key.toLowerCase() === "n") ||
        (event.altKey && event.key.toLowerCase() === "n")
      ) {
        event.preventDefault();
        captureOpen.value = true;
        return;
      }

      if (event.key === "Escape") {
        paletteOpen.value = false;
        helpOpen.value = false;
        captureOpen.value = false;
        mobileMenu.value = false;
        focusMode.value = false;
        return;
      }

      if (typing) return;

      if (event.key === "/") {
        event.preventDefault();
        navigate({ name: "search", q: "" });
        window.setTimeout(
          () =>
            document.querySelector<HTMLInputElement>(".searchbar input")?.focus(),
          0,
        );
        return;
      }

      if (event.key === "?") {
        helpOpen.value = !helpOpen.value;
        return;
      }

      if (route.value.name !== "search") return;

      if (event.key === "j") {
        selected.value = Math.min(
          selected.value + 1,
          Math.max(searchResults.value.length - 1, 0),
        );
      } else if (event.key === "k") {
        selected.value = Math.max(selected.value - 1, 0);
      } else if (event.key === "Enter") {
        const hit = searchResults.value[selected.value];
        if (hit) navigate({ name: "note", path: hit.path });
      }
    };

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return { mobileMenu };
}
