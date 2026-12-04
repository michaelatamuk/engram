import { useEffect } from "preact/hooks";

import { BottomNav, MobileMenu, SideNav } from "./components/app/nav";
import { PwaUpdate, TopBar } from "./components/app/header";
import { CaptureModal } from "./components/capture/modal";
import { DropZone } from "./components/capture/drop-zone";
import { Help } from "./components/app/help";
import { Palette } from "./components/app/palette";
import { Toasts } from "./components/app/toasts";
import { useAppShell } from "./hooks/use-app-shell";
import { routeTitle } from "./router";
import { focusMode, route } from "./store";
import { CaptureLanding } from "./views/capture";
import { DigestView } from "./views/digest";
import { GraphLazy } from "./views/graph-lazy";
import { HighlightsView } from "./views/highlights";
import { NoteView } from "./views/note";
import { NotesView } from "./views/notes";
import { ReaderView } from "./views/reader";
import { ReadingView } from "./views/reading";
import { ReviewView } from "./views/review";
import { SearchView } from "./views/search";
import { SettingsView } from "./views/settings";
import { TagsView } from "./views/tags";
import { TimelineView } from "./views/timeline";

export function App() {
  const { mobileMenu } = useAppShell();
  const current = route.value;

  useEffect(() => {
    document.title = routeTitle(current);
    if (current.name !== "note" && current.name !== "reader") {
      focusMode.value = false;
    }
  }, [current]);

  const wide = [
    "search",
    "notes",
    "reading",
    "review",
    "highlights",
    "tags",
    "timeline",
    "graph",
    "digest",
    "settings",
  ].includes(current.name);
  const mainClass =
    current.name === "reader"
      ? undefined
      : current.name === "note"
        ? "note-workspace"
        : wide
          ? "workspace"
          : "single";

  return (
    <div class={focusMode.value ? "app focus-mode" : "app"}>
      <a class="skip" href="#main">
        Skip to content
      </a>

      <SideNav current={current} />

      <TopBar />

      <PwaUpdate />

      <main id="main" class={mainClass}>
        {current.name === "search" ? <SearchView query={current.q} /> : null}
        {current.name === "note" ? <NoteView path={current.path} /> : null}
        {current.name === "digest" ? <DigestView /> : null}
        {current.name === "settings" ? <SettingsView /> : null}
        {current.name === "tags" ? <TagsView /> : null}
        {current.name === "timeline" ? <TimelineView tag={current.tag} /> : null}
        {current.name === "graph" ? <GraphLazy path={current.path} /> : null}
        {current.name === "notes" ? (
          <NotesView where={current.where} sort={current.sort} />
        ) : null}
        {current.name === "reading" ? <ReadingView /> : null}
        {current.name === "reader" ? <ReaderView path={current.path} /> : null}
        {current.name === "highlights" ? <HighlightsView /> : null}
        {current.name === "review" ? <ReviewView /> : null}
        {current.name === "capture" ? <CaptureLanding /> : null}
      </main>

      <BottomNav current={current} mobileMenu={mobileMenu} />

      <MobileMenu mobileMenu={mobileMenu} />

      <Palette />
      <Help />
      <CaptureModal />
      <DropZone />
      <Toasts />
    </div>
  );
}
